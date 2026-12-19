import contextlib
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from openhasp_config_manager.gui.domain.draft.files import BOOT_CMD, load_analyzed_device
from openhasp_config_manager.gui.domain.gui_state import relative
from openhasp_config_manager.gui.domain.file_tree import used_files
from openhasp_config_manager.gui.domain.draft.page_objects import get_page_objects
from openhasp_config_manager.gui.domain.draft.session import PlateSession
from openhasp_config_manager.gui.domain.file_errors import explain_file_error
from openhasp_config_manager.gui.domain.problems import Severity, device_font_files, find_problems, object_name
from openhasp_config_manager.gui.domain.variables.unused import find_unused_variables
from openhasp_config_manager.gui.domain.variables.usages import DeviceFiles, VariableUsages
from openhasp_config_manager.manager import ConfigManager
from openhasp_config_manager.processing.errors import error_source
from openhasp_config_manager.openhasp_client.model.device import Device
from openhasp_config_manager.processing.jsonl.includes import (
    IncludeExpansionError,
    IncludeStep,
    IncludedObjectError,
    describe_step,
)
from openhasp_config_manager.gui.domain.variables.definitions import VariableDefinitions
from openhasp_config_manager.openhasp_client.model.configuration.config import masked_password_message, masked_passwords


@dataclass(frozen=True)
class Issue:
    severity: Severity
    message: str
    device: Optional[str] = None
    # relative to the config directory
    file: Optional[str] = None
    line: Optional[int] = None
    object: Optional[str] = None
    # for a problem in a file that an `!include` includes: the directives that lead to it ("file:line", with the loop values of
    # the instance), outermost first
    included_at: Optional[Tuple[str, ...]] = None
    # how to fix it
    hints: Tuple[str, ...] = ()

    def to_dict(self) -> Dict[str, Any]:
        return {**asdict(self), "severity": self.severity.value}

    def __str__(self) -> str:
        location = ":".join(str(part) for part in (self.file, self.line) if part is not None)
        message = self.message + (f" (included at {' > '.join(self.included_at)})" if self.included_at else "")
        parts = [f"{location}:" if location else None, f"{self.severity.value}:", message]
        if self.device:
            parts.append(f"[{self.device}]")
        return "\n".join([" ".join(part for part in parts if part), *(f"  hint: {hint}" for hint in self.hints)])


def check_config(config_manager: ConfigManager, device_name: Optional[str] = None) -> Tuple[List[str], List[Issue]]:
    """
    Check the config directory without writing or sending anything: what a deployment would fail on (files that can't be
    processed, validation), and what is wrong with the pages (the problems the GUI shows, unknown template variables).
    Variables that no device uses are reported as hints, but only when all devices are checked (a device alone can't tell).
    Console output of the analysis goes to stderr.
    :param device_name: check only this device
    :return: the names of the checked devices, and what is wrong, errors first
    """
    config_dir = Path(config_manager.cfg_root).resolve()
    with contextlib.redirect_stdout(sys.stderr):
        try:
            devices = sorted(config_manager.analyze(), key=lambda device: device.name)
        except Exception as ex:
            return [], [Issue(Severity.ERROR, f"Can't analyze the config directory: {ex}")]
        # the others too: the variables they have help explaining errors
        all_devices = devices
        if device_name is not None:
            devices = [device for device in devices if device.name == device_name]
            if not devices:
                return [], [Issue(Severity.ERROR, f"No device matches the filter: {device_name}")]

        issues: List[Issue] = []
        for device in devices:
            issues += _check_device(config_manager, config_dir, all_devices, device)
        if device_name is None:
            issues += _check_unused_variables(config_dir, devices)
        issues += _check_variables_defined_twice(config_dir)
    return [device.name for device in devices], sorted(issues, key=lambda issue: issue.severity != Severity.ERROR)


def _check_unused_variables(config_dir: Path, devices: List[Device]) -> List[Issue]:
    """The variables of the YAML files that no file of any device uses (see `VariableUsages`)."""
    try:
        usages = VariableUsages(
            config_dir, [DeviceFiles(d.path, list(used_files(d.cmd, d.jsonl, config_dir))) for d in devices]
        )
        unused = find_unused_variables(usages)
    except Exception as ex:
        return [Issue(Severity.ERROR, f"Can't look for unused variables: {ex}")]
    return [
        Issue(issue.severity, issue.message, file=relative(path, config_dir), line=issue.line)
        for path, found in sorted(unused.items())
        for issue in found.issues
    ]


def _check_variables_defined_twice(config_dir: Path) -> List[Issue]:
    """
    The variables that two YAML files of the same folder define: the files are merged in the order of their names, so the
    last one wins. Reported at the definition that wins.
    """
    definitions = VariableDefinitions(config_dir)
    issues = []
    # the files of a folder in the order of their names
    by_folder: Dict[Path, List[Path]] = {}
    for variable_file in definitions.variable_files():
        by_folder.setdefault(variable_file.parent, []).append(variable_file)
    for files in by_folder.values():
        # the name of a variable -> the file that defines it so far
        defined_in: Dict[str, Path] = {}
        for variable_file in sorted(files):
            if not definitions.is_readable(variable_file):
                continue
            for leaf in definitions.leaves(variable_file):
                earlier = defined_in.get(leaf.name)
                if earlier is not None:
                    message = (
                        f"'{leaf.name}' is also defined in {earlier.name} of the same folder: "
                        f"{variable_file.name} wins, because its name comes later"
                    )
                    issues.append(Issue(Severity.WARNING, message, file=relative(variable_file, config_dir), line=leaf.line))
                defined_in[leaf.name] = variable_file
    return issues


def check_device_files(config_manager: ConfigManager, device_name: str) -> List[Issue]:
    """
    What a deployment of a device fails on, all of it (a deployment stops at the first error), with how to fix it.
    :raises ValueError: if the config directory has no such device
    """
    config_dir = Path(config_manager.cfg_root).resolve()
    with contextlib.redirect_stdout(sys.stderr):
        devices = config_manager.analyze()
        device = next((device for device in devices if device.name == device_name), None)
        if device is None:
            raise ValueError(f"{device_name} is not in the config directory anymore")
        return _check_files(config_manager, config_dir, devices, device)


_VALIDATION_FAILED = "Validation failed: "


def _check_device(config_manager: ConfigManager, config_dir: Path, devices: List[Device], device: Device) -> List[Issue]:
    config_file = relative(Path(device.path, "config.json"), config_dir)
    issues = [
        Issue(Severity.ERROR, masked_password_message(key), device=device.name, file=config_file)
        for key in masked_passwords(device.config)
    ]
    issues += _check_files(config_manager, config_dir, devices, device)
    if any(component.name == BOOT_CMD for component in device.cmd):
        try:
            pages = _check_pages(config_manager, config_dir, devices, device)
            # an error of an object that stops the validation is reported with its line by the pages
            reported = {issue.message for issue in pages}
            issues = [issue for issue in issues if issue.message.removeprefix(_VALIDATION_FAILED) not in reported] + pages
        except Exception as ex:
            # the errors of the files already tell why
            if not any(issue.severity == Severity.ERROR for issue in issues):
                issues.append(Issue(Severity.ERROR, f"Can't load the pages: {ex}", device=device.name))
    return issues


def _check_files(config_manager: ConfigManager, config_dir: Path, devices: List[Device], device: Device) -> List[Issue]:
    """The checks of a deployment, for every file: processing and validation."""
    try:
        processor = config_manager.create_device_processor(device)
        validator = config_manager.create_device_validator(device)
        components = config_manager.find_relevant_components(device)
    except Exception as ex:
        # e.g. a variable of the device folder that can't be computed (any file of the folder finds it)
        error = explain_file_error(ex, Path(device.path, BOOT_CMD), device, devices, config_dir, "Can't read the device")
        file = relative(error.path, config_dir) if error.line is not None else None
        return [Issue(Severity.ERROR, error.message, device=device.name, file=file, line=error.line, hints=error.hints)]

    issues = [Issue(Severity.ERROR, message, device=device.name) for message in config_manager.file_name_collisions(device)]
    explained: Dict[Tuple[str, Optional[int], str], Tuple[List[str], List[str]]] = {}
    for component in components:
        file = relative(component.path, config_dir)
        try:
            output = processor.normalize(device, component)
        except IncludeExpansionError as ex:
            for error in ex.errors:
                message = f"Can't process the file: {error.message}"
                issues.append(_included_issue(message, device, config_dir, error.file, error.line, error.includes))
            continue
        except IncludedObjectError as ex:
            message = f"Can't process the file: {ex.reason}"
            origin = ex.origin
            issues.append(_included_issue(message, device, config_dir, origin.file, origin.line, origin.includes))
            continue
        except Exception as ex:
            # an error of another file that the processing reads is one of that file
            source = Path(error_source(ex) or component.path).resolve()
            error = explain_file_error(ex, source, device, devices, config_dir)
            # one issue for each error, also if several files run into it: (file, line, message) -> the files, the hints
            needed_by, hints = explained.setdefault((relative(error.path, config_dir), error.line, error.message), ([], []))
            if error.path != source and relative(source, config_dir) not in needed_by:
                needed_by.append(relative(source, config_dir))
            hints += [hint for hint in error.hints if hint not in hints]
            continue
        try:
            validator.validate(component, output)
        except Exception as ex:
            issues.append(Issue(Severity.ERROR, f"{_VALIDATION_FAILED}{ex}", device=device.name, file=file))
    for (file, line, message), (needed_by, hints) in explained.items():
        message += f" (needed by {', '.join(sorted(needed_by))})" if needed_by else ""
        issues.append(Issue(Severity.ERROR, message, device=device.name, file=file, line=line, hints=tuple(hints)))
    # the errors of the directives of a file that others read too
    return list(dict.fromkeys(issues))


def _included_issue(
    message: str, device: Device, config_dir: Path, file: Path, line: int, includes: Tuple[IncludeStep, ...]
) -> Issue:
    """:return: an error at a place in a file that is processed, or in a part it includes (`includes`)"""
    included_at = tuple(describe_step(step, config_dir) for step in includes) or None
    return Issue(
        Severity.ERROR,
        message,
        device=device.name,
        file=relative(file, config_dir),
        line=line,
        included_at=included_at,
    )


def _check_pages(config_manager: ConfigManager, config_dir: Path, devices: List[Device], device: Device) -> List[Issue]:
    """The pages the way the GUI shows them: its problems, and template variables that don't exist."""
    loaded = load_analyzed_device(config_manager, devices, device)
    session = PlateSession(device=loaded.device)
    session.load(loaded.components, loaded.renderer)

    issues = []
    screen = device.config.openhasp_config_manager.device.screen
    pages = sorted({obj["page"] for objects in session.working_objects.values() for obj in objects if "page" in obj})
    for page in pages:
        problems = find_problems(
            get_page_objects(session.working_objects, index=page), screen.width, screen.height,
            font_files=device_font_files(device),
            font_charset=device.config.openhasp_config_manager.device.font_charset,
        )
        for problem in problems:
            issues.append(_object_issue(session, problem.obj, problem.severity, problem.message, device, config_dir))

    for objects in session.working_objects.values():
        for obj in objects:
            # a deployment writes unknown variables as they are: the plate would show "{{ name }}"
            for key, value in session.source_of(obj).items():
                error = session.check_template(obj, value) if isinstance(value, str) and "{{" in value else None
                if error:
                    message = f"{object_name(obj)}: {key}: {error}"
                    issues.append(_object_issue(session, obj, Severity.WARNING, message, device, config_dir))
    return issues


def _object_issue(
    session: PlateSession, obj: Dict, severity: Severity, message: str, device: Device, config_dir: Path
) -> Issue:
    origin = session.origin_of(obj)
    if origin is not None:
        # the text to change is in the part
        included_at = tuple(describe_step(step, config_dir) for step in origin.includes)
        return Issue(
            severity,
            message,
            device=device.name,
            file=relative(origin.file, config_dir),
            line=origin.line,
            object=object_name(obj),
            included_at=included_at,
        )
    return Issue(
        severity,
        message,
        device=device.name,
        file=relative(session.component_of(obj).path, config_dir),
        line=session.line_of(obj),
        object=object_name(obj),
    )
