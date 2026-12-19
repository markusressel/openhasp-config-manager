import re
import shutil
from pathlib import Path
from typing import Any, Dict, FrozenSet, List, Set, Optional, Tuple

import orjson

from openhasp_config_manager.const import COMMON_FOLDER_NAME, DEVICES_FOLDER_NAME, SYSTEM_SCRIPTS
from openhasp_config_manager.console import warn
from openhasp_config_manager.openhasp_client.model.component import (
    Component,
    TextComponent,
    RawComponent,
    ImageComponent,
    JsonlComponent,
    CmdComponent,
    FontComponent,
)
from openhasp_config_manager.openhasp_client.model.configuration.config import Config
from openhasp_config_manager.openhasp_client.model.configuration.debug_config import DebugConfig
from openhasp_config_manager.openhasp_client.model.configuration.device_config import DeviceConfig, font_charset, max_file_name_length
from openhasp_config_manager.openhasp_client.model.configuration.gui_config import GuiConfig
from openhasp_config_manager.openhasp_client.model.configuration.hasp_config import HaspConfig
from openhasp_config_manager.openhasp_client.model.configuration.http_config import HttpConfig
from openhasp_config_manager.openhasp_client.model.configuration.mqtt_config import MqttConfig, MqttTopicConfig
from openhasp_config_manager.openhasp_client.model.configuration.screen_config import ScreenConfig
from openhasp_config_manager.openhasp_client.model.configuration.telnet_config import TelnetConfig
from openhasp_config_manager.openhasp_client.model.configuration.wifi_config import WifiConfig
from openhasp_config_manager.openhasp_client.model.device import Device
from openhasp_config_manager.openhasp_client.model.openhasp_config_manager_config import OpenhaspConfigManagerConfig
from openhasp_config_manager.processing.device_processor import DeviceProcessor
from openhasp_config_manager.processing.jsonl.jsonl import ObjectDimensionsProcessor, ObjectThemeProcessor
from openhasp_config_manager.processing.image_conversion import png_to_binary
from openhasp_config_manager.processing.references import (
    find_font_references,
    find_image_references,
    font_file_name,
    matching_names,
    use_binary_images,
)
from openhasp_config_manager.processing.template_rendering import UnknownVariableError, render_variables
from openhasp_config_manager.processing.variables import VariableManager
from openhasp_config_manager.validation.cmd import CmdFileValidator
from openhasp_config_manager.validation.device_validator import DeviceValidator
from openhasp_config_manager.validation.jsonl import JsonlObjectValidator

CONFIG_FILE_NAME = "config.json"
INCLUDE_FILES_VARIABLE = "include_files"
BINARY_IMAGES_VARIABLE = "binary_images"


def parse_cmd_commands(content) -> List[str]:
    """
    Parses the commands from the given cmd component content.
    :param content: the content of the cmd component
    :return: list of commands
    """
    result = []
    for line in content.splitlines():
        line = line.strip()
        if len(line) <= 0:
            continue
        if line.startswith("//"):
            continue
        result.append(line)
    return result


class ConfigManager:
    """
    This class is used to manage multiple device configurations that may be present
    within a given config directory.
    """

    def __init__(self, cfg_root: Path, output_root: Path, variable_manager: VariableManager):
        self.cfg_root = cfg_root
        self._output_root = output_root

        self._variable_manager = variable_manager

    @property
    def output_root(self) -> Path:
        return self._output_root

    def analyze(self) -> List[Device]:
        """
        Analyze the configuration file tree and the contents of relevant files.
        The result will be a list of Device object instances, representing the structure
        and configuration found.

        :return: list of devices, which can be used in the ConfigManager.process() method
        """
        self._variable_manager.read()
        return self._analyze(self.cfg_root, self._output_root)

    def _analyze(self, cfg_dir_root: Path, output_dir_root: Path) -> List[Device]:
        result: List[Device] = []

        common_components_path = Path(cfg_dir_root, COMMON_FOLDER_NAME)
        common_components = self._read_components(common_components_path, prefix="common")

        devices_path = Path(cfg_dir_root, DEVICES_FOLDER_NAME)
        if not devices_path.exists():
            raise RuntimeError(
                f"No '{DEVICES_FOLDER_NAME}' sub-folder found in '{cfg_dir_root}'. Please create it and move your "
                f"device configuration files there."
            )
        for device_path in devices_path.iterdir():
            if not device_path.is_dir():
                continue

            device_output_dir = Path(output_dir_root, device_path.name)
            try:
                config = self._read_config(device_path)
            except Exception as ex:
                raise Exception(f"Error reading config '{device_path}': {ex}")

            device_components = self._analyze_device(config, device_path)

            combined_components = common_components + device_components

            device = Device(
                path=device_path,
                name=device_path.name,
                jsonl=[c for c in combined_components if isinstance(c, JsonlComponent)],
                cmd=[c for c in combined_components if isinstance(c, CmdComponent)],
                images=[c for c in combined_components if isinstance(c, ImageComponent)],
                fonts=[c for c in combined_components if isinstance(c, FontComponent)],
                config=config,
                output_dir=device_output_dir,
            )

            result.append(device)

        return result

    def _analyze_device(self, config: Config, device_cfg_dir_root: Path) -> List[Component]:
        result = self._read_components(device_cfg_dir_root)
        return result

    @staticmethod
    def _compute_component_path_of_pages_config_value(device_cfg_dir_root: Path, config: Config) -> Optional[Path]:
        sub_path = config.hasp.pages_file
        if sub_path is None:
            return None
        path = Path(device_cfg_dir_root, sub_path)
        relative_path = path.relative_to(device_cfg_dir_root)
        if path.is_file():
            return relative_path
        else:
            warn(f"Could not find file '{relative_path}' referenced by hasp.pages config property, searched in: {path}")
            return None

    def _read_components(self, path: Path, prefix: str = "") -> List[Component]:
        """
        Recursively reads all components from the given path.
        :param path: the root path to read components from
        :param prefix: a prefix to add to the component name
        :return: list of components
        """
        result: List[Component] = []

        result.extend(self._read_jsonl_components(path, prefix))
        result.extend(self._read_cmd_components(path, prefix))
        result.extend(self._read_image_components(path, prefix))
        result.extend(self._read_font_components(path, prefix))

        return result

    def _read_jsonl_components(self, path, prefix) -> List[JsonlComponent]:
        result = []
        suffix = ".jsonl"
        for file in path.rglob(f"*{suffix}"):
            component = self._create_text_component_from_path(
                device_cfg_dir_root=path,
                path=Path(path, file.relative_to(path)).relative_to(path),
                prefix=prefix,
            )
            if component is not None:
                jsonl_component = JsonlComponent(
                    name=component.name,
                    type=component.type,
                    path=component.path,
                    content=component.content,
                )
                result.append(jsonl_component)
        return result

    def _read_cmd_components(self, path, prefix) -> List[CmdComponent]:
        result = []
        suffix = ".cmd"
        for file in path.rglob(f"*{suffix}"):
            component = self._create_text_component_from_path(
                device_cfg_dir_root=path,
                path=Path(path, file.relative_to(path)).relative_to(path),
                prefix=prefix,
            )
            if component is not None:
                cmd_component = CmdComponent(
                    name=component.name,
                    type=component.type,
                    path=component.path,
                    content=component.content,
                    commands=parse_cmd_commands(component.content),
                )
                result.append(cmd_component)
        return result

    def _read_image_components(self, path, prefix) -> List[ImageComponent]:
        result = []
        image_suffixes = [".png", ".bin"]
        for suffix in image_suffixes:
            for file in path.rglob(f"*{suffix}"):
                component = self._create_raw_component_from_path(
                    device_cfg_dir_root=path,
                    path=Path(path, file.relative_to(path)).relative_to(path),
                    prefix=prefix,
                )
                if component is not None:
                    image_component = ImageComponent(
                        name=component.name,
                        type=component.type,
                        path=component.path,
                        content=component.content,
                    )
                    result.append(image_component)
        return result

    def _read_font_components(self, path, prefix) -> List[FontComponent]:
        # openHASP only loads `.ttf` in lowercase. Binary fonts (`.bin`) are read with the images, see `_find_referenced_raw_components`
        result = []
        for file in path.rglob("*.ttf"):
            component = self._create_raw_component_from_path(
                device_cfg_dir_root=path,
                path=file.relative_to(path),
                prefix=prefix,
            )
            if component is not None:
                result.append(
                    FontComponent(name=component.name, type=component.type, path=component.path, content=component.content)
                )
        return result

    @staticmethod
    def _create_text_component_from_path(device_cfg_dir_root: Path, path: Path, prefix: str = "") -> Optional[TextComponent]:
        file = Path(device_cfg_dir_root, path)

        if not file.is_file():
            warn(f"Not a file, skipping: {file}")
            return None

        content = file.read_text()

        name_parts = []
        if len(prefix) > 0:
            name_parts.append(prefix)
        name_parts = name_parts + list(file.relative_to(device_cfg_dir_root).parts)

        name = "_".join(name_parts)
        suffix = file.suffix
        component = TextComponent(
            name=name,
            type=suffix[1:],
            path=file,
            content=content,
        )
        return component

    @staticmethod
    def _create_raw_component_from_path(device_cfg_dir_root: Path, path: Path, prefix: str) -> Optional[RawComponent]:
        file = Path(device_cfg_dir_root, path)

        if not file.is_file():
            warn(f"Not a file, skipping: {file}")
            return None

        content = file.read_bytes()

        name_parts = []
        if len(prefix) > 0:
            name_parts.append(prefix)
        name_parts = name_parts + list(file.relative_to(device_cfg_dir_root).parts)

        name = "_".join(name_parts)
        suffix = file.suffix
        component = RawComponent(
            name=name,
            type=suffix[1:],
            path=file,
            content=content,
        )
        return component

    def _read_config(self, device_path: Path) -> Optional[Config]:
        config_file = Path(device_path, CONFIG_FILE_NAME)
        if config_file.exists() and config_file.is_file():
            content = config_file.read_text()
            loaded = _ConfigSection(orjson.loads(content), config_file)

            gui_config = self._parse_gui_config(loaded["gui"])
            is_screen_rotated = gui_config.rotate % 2 == 1

            config = Config(
                openhasp_config_manager=self._parse_openhasp_config_manager_config(
                    data=loaded["openhasp_config_manager"],
                    swap_width_and_height=is_screen_rotated,
                ),
                wifi=self._parse_wifi_config(loaded["wifi"]),
                mqtt=self._parse_mqtt_config(loaded["mqtt"]),
                http=self._parse_http_config(loaded["http"]),
                gui=self._parse_gui_config(loaded["gui"]),
                hasp=self._parse_hasp_config(loaded["hasp"]),
                debug=self._parse_debug_config(loaded["debug"]),
                telnet=self._parse_telnet_config(loaded["telnet"]),
            )

            return config

    @staticmethod
    def _parse_openhasp_config_manager_config(data: dict, swap_width_and_height: bool) -> OpenhaspConfigManagerConfig:
        screen_width_key = "width"
        screen_height_key = "height"

        if swap_width_and_height:
            # swap width and height if screen is rotated
            t = screen_width_key
            screen_width_key = screen_height_key
            screen_height_key = t

        return OpenhaspConfigManagerConfig(
            device=DeviceConfig(
                ip=data["device"]["ip"],
                screen=ScreenConfig(
                    width=data["device"]["screen"][screen_width_key],
                    height=data["device"]["screen"][screen_height_key],
                ),
                max_file_name_length=max_file_name_length(data),
                font_charset=font_charset(data),
            )
        )

    @staticmethod
    def _parse_wifi_config(data: dict) -> WifiConfig:
        return WifiConfig(
            ssid=data["ssid"],
            password=data["pass"],
        )

    @staticmethod
    def _parse_mqtt_config(data: dict) -> MqttConfig:
        return MqttConfig(
            name=data["name"],
            topic=MqttTopicConfig(
                node=data["topic"]["node"],
                group=data["topic"]["group"],
                broadcast=data["topic"]["broadcast"],
                hass=data["topic"]["hass"],
            ),
            host=data["host"],
            port=data["port"],
            user=data["user"],
            password=data["pass"],
        )

    @staticmethod
    def _parse_http_config(data: dict) -> HttpConfig:
        return HttpConfig(
            port=data["port"],
            user=data["user"],
            password=data["pass"],
        )

    @staticmethod
    def _parse_gui_config(data: dict) -> GuiConfig:
        return GuiConfig(
            idle1=data["idle1"],
            idle2=data["idle2"],
            bckl=data["bckl"],
            bcklinv=data["bcklinv"],
            rotate=data["rotate"],
            cursor=data["cursor"],
            invert=data["invert"],
            calibration=data["calibration"],
        )

    @staticmethod
    def _parse_hasp_config(data: dict) -> HaspConfig:
        return HaspConfig(
            startpage=data["startpage"],
            startdim=data["startdim"],
            theme=data["theme"],
            color1=data["color1"],
            color2=data["color2"],
            font=data["font"],
            pages=data["pages"],
        )

    @staticmethod
    def _parse_debug_config(data: dict) -> DebugConfig:
        return DebugConfig(
            ansi=data["ansi"],
            baud=data["baud"],
            tele=data["tele"],
            host=data["host"],
            port=data["port"],
            proto=data["proto"],
            log=data["log"],
        )

    @staticmethod
    def _parse_telnet_config(data: dict) -> TelnetConfig:
        return TelnetConfig(
            enable=data["enable"],
            port=data["port"],
        )

    def process(self, device: Device):
        """
        Process the configuration and generate the corresponding output
        """
        self._generate_output(device)

    def file_name_collisions(self, device: Device) -> List[str]:
        """
        :return: an error for each name on the plate that two files of the device flatten to (see `_read_components`), e.g.
            `a_b/c.jsonl` and `a/b_c.jsonl` or `common/x.jsonl` and `common_x.jsonl` of the device folder: one of them would
            overwrite the other
        """
        paths: Dict[str, List[Path]] = {}
        for component in [*device.jsonl, *device.cmd, *device.images, *device.fonts]:
            paths.setdefault(component.name, []).append(Path(component.path))
        cfg_root = Path(self.cfg_root).resolve()
        return [
            f"The files {' and '.join(self._display_path(path, cfg_root) for path in sorted(found))} have the same name on the "
            f"plate, '{name}': rename one of them"
            for name, found in sorted(paths.items())
            if len(found) > 1
        ]

    @staticmethod
    def _display_path(path: Path, cfg_root: Path) -> str:
        try:
            return path.resolve().relative_to(cfg_root).as_posix()
        except ValueError:
            return path.as_posix()

    def _generate_output(self, device: Device):
        collisions = self.file_name_collisions(device)
        if collisions:
            raise ValueError("; ".join(collisions))
        self._clear_output(device)

        device_processor = self.create_device_processor(device)
        device_validator = self.create_device_validator(device)

        # only include files which are referenced in a cmd file
        relevant_components = self.find_relevant_components(device)

        binary_images = self._binary_image_names(device, relevant_components)

        # let the processor manage each component
        for component in relevant_components:
            try:
                output_content = device_processor.normalize(device, component)
            except Exception as ex:
                raise Exception(f"Error normalizing {component.path}: {ex}")

            output_name = component.name
            if component.name in binary_images:
                try:
                    output_content = png_to_binary(output_content)
                except Exception as ex:
                    raise Exception(f"Error converting {component.path} to a binary image: {ex}")
                output_name = f"{component.name[:-4]}.bin"
            elif isinstance(output_content, str):
                output_content = use_binary_images(output_content, binary_images)

            try:
                device_validator.validate(component, output_content)
            except Exception as ex:
                raise Exception(f"Validation for {component.path} failed: {ex}")

            self._write_output(device, output_name, output_content)

    def create_device_processor(self, device: Device):
        """
        Creates a DeviceProcessor for the given device.
        :param device: the device to create the processor for
        :return: a DeviceProcessor instance
        """
        # prepare DeviceProcessor
        # the theme first: its values are converted like those of the objects (percentages, numbers)
        jsonl_processors = [ObjectThemeProcessor(), ObjectDimensionsProcessor()]
        device_processor = DeviceProcessor(device, jsonl_processors, self._variable_manager)

        # feed device specific data to the processor
        # Note: this also includes common components
        components: List[Component] = device.jsonl + device.cmd + device.images + device.fonts
        for component in components:
            device_processor.add_component(component)
        device_processor.set_run_paths(self._run_jsonl_paths(device))

        return device_processor

    def _run_jsonl_paths(self, device: Device) -> Set[Path]:
        """:return: the jsonl files the plate runs: those a .cmd file runs, and the `hasp.pages` file"""
        cmd_components = list(self._find_startup_cmd_components(device.cmd))
        result = {Path(component.path) for component in self._find_referenced_jsonl_components(cmd_components, device.jsonl)}
        pages_path = self._compute_component_path_of_pages_config_value(device.path, device.config)
        if pages_path is not None:
            result.add(Path(device.path, pages_path))
        return result

    def create_device_validator(self, device: Device):
        """
        Creates a DeviceValidator for the given device.
        :param device: the device to create the validator for
        :return: a DeviceValidator instance
        """
        # prepare DeviceValidator
        jsonl_validator = JsonlObjectValidator()
        cmd_file_validator = CmdFileValidator()
        device_validator = DeviceValidator(device.config, jsonl_validator, cmd_file_validator)
        return device_validator

    def find_relevant_components(self, device: Device) -> List[Component]:
        """
        Find all components that are relevant for the given device: the CMD and JSONL files that are loaded from a CMD file
        (or are the `hasp.pages` file), the images and fonts that the rendered text of those files refers to, and the files
        matched by the `include_files` patterns of the variables of the device (for files that are only used by MQTT commands).

        :param device: the device to find components for
        :return: a list of relevant components
        """
        result: List[Component] = []
        cmd_components = device.cmd
        jsonl_components = device.jsonl

        referenced_cmd_components = self._find_referenced_cmd_components(cmd_components)

        # find jsonl files referenced in CMD files
        referenced_jsonl_components: Set[Component] = self._find_referenced_jsonl_components(cmd_components, jsonl_components)

        # compute component for jsonl file referenced in config.hasp.pages
        pages_jsonl_component_path = self._compute_component_path_of_pages_config_value(device.path, device.config)
        if pages_jsonl_component_path is not None:
            # the component of the device, so that it is preprocessed like the jsonl files that a cmd file runs
            pages_file = Path(device.path, pages_jsonl_component_path)
            referenced_jsonl_components.update(c for c in jsonl_components if Path(c.path) == pages_file)

        # find image and font files referenced in the texts that are deployed
        referenced_raw_components = self._find_referenced_raw_components(
            device, [*referenced_cmd_components, *referenced_jsonl_components]
        )

        result.extend(referenced_jsonl_components)
        result.extend(referenced_cmd_components)
        result.extend(referenced_raw_components)
        return result

    def _find_referenced_cmd_components(self, cmd_components: List[CmdComponent]) -> Set[CmdComponent]:
        result = set()

        system_components = list(filter(lambda x: x.name in SYSTEM_SCRIPTS, cmd_components))

        # TODO: this should also consider the hierarchy, if a cmd component is not a system component, and
        #  it is also not referenced anywhere, the component is not relevant

        for component in cmd_components:
            cmd_references = self._find_cmd_references_in_cmd_component(component)
            for match in cmd_references:
                matching_components = list(filter(lambda x: x.name == match, cmd_components))
                if len(matching_components) <= 0:
                    found_component_names = ",".join([c.name for c in cmd_components])
                    raise AssertionError(f"Referenced CMD component not found: {match}, only found: {found_component_names}")
                result.update(matching_components)

        # system components should always be included
        result.update(system_components)

        return result

    def _find_startup_cmd_components(self, cmd_components: List[CmdComponent]) -> Set[CmdComponent]:
        """
        :return: the system scripts, and the cmd files they run (directly or through other cmd files).
            Unlike `_find_referenced_cmd_components`, a cmd file that only an unused cmd file runs doesn't count.
        """
        result = set(filter(lambda x: x.name in SYSTEM_SCRIPTS, cmd_components))
        pending = list(result)
        while pending:
            for match in self._find_cmd_references_in_cmd_component(pending.pop()):
                for component in filter(lambda x: x.name == match, cmd_components):
                    if component not in result:
                        result.add(component)
                        pending.append(component)
        return result

    @staticmethod
    def _find_cmd_references_in_cmd_component(component: TextComponent) -> Set[str]:
        result = set()
        pattern = re.compile(r"L:/(.*\.cmd)")
        for line in component.content.splitlines():
            matches = re.findall(pattern, line)
            result.update(matches)
        return result

    def _find_referenced_jsonl_components(
        self, cmd_components: List[CmdComponent], jsonl_components: List[JsonlComponent]
    ) -> Set[JsonlComponent]:
        referenced_jsonl_components = set()
        for component in cmd_components:
            jsonl_references = self._find_jsonl_references_in_cmd_component(component)
            for match in jsonl_references:
                matching_components = list(filter(lambda x: x.name == match, jsonl_components))
                if len(matching_components) <= 0:
                    found_component_names = ",".join([c.name for c in jsonl_components])
                    raise AssertionError(f"Referenced JSONL component not found: {match}, only found: {found_component_names}")
                referenced_jsonl_components.update(matching_components)

        return referenced_jsonl_components

    @staticmethod
    def _find_jsonl_references_in_cmd_component(component: TextComponent) -> Set[str]:
        result = set()
        pattern = re.compile(r"L:/(.*\.jsonl)")
        for line in component.content.splitlines():
            matches = re.findall(pattern, line)
            result.update(matches)
        return result

    def _find_referenced_raw_components(self, device: Device, text_components: List[TextComponent]) -> List[RawComponent]:
        """
        Find the images and fonts that the given cmd and jsonl components refer to, and the files that the device includes
        explicitly. Templates are rendered first, so a file name that comes from a variable is found as well.

        An image that doesn't exist is an error. A font that doesn't exist is only a warning, since it could be on the plate already.
        """
        processor = self.create_device_processor(device)
        images: Dict[str, RawComponent] = {c.name: c for c in device.images}
        fonts: Dict[str, RawComponent] = {c.name: c for c in device.fonts}
        # a `.bin` file is an image or a font, what it is only shows in the property that refers to it
        raw_components: Dict[str, RawComponent] = {**images, **fonts}

        result: Dict[str, RawComponent] = {}
        for component in text_components:
            try:
                text = processor.normalize(device, component)
            except Exception:
                # the error is reported when the file is processed, the references of the source are the best guess here
                text = component.content
            for name in find_image_references(text):
                if name not in images:
                    found_component_names = ",".join(images)
                    raise AssertionError(
                        f"Image '{name}' referenced in {component.name} not found, only found: {found_component_names}"
                    )
                result[name] = images[name]
            for reference in find_font_references(text):
                name = font_file_name(reference, raw_components)
                if name is None:
                    warn(
                        f"Font '{reference}' referenced in {component.name} has no file in the config, "
                        f"expected '{reference}.bin' or '<name>.ttf' with the size at the end of the reference"
                    )
                    continue
                result[name] = raw_components[name]

        hasp_font = device.config.hasp.font
        if hasp_font:
            name = font_file_name(hasp_font, raw_components)
            if name is not None:
                result[name] = raw_components[name]

        for name in matching_names(self._included_file_patterns(device), raw_components):
            result[name] = raw_components[name]
        return list(result.values())

    def _included_file_patterns(self, device: Device) -> List[str]:
        """:return: the patterns of the `include_files` variable: names of files on the plate (`common_images_*.png`) to always copy"""
        return self._file_patterns(device, INCLUDE_FILES_VARIABLE)

    def _file_patterns(self, device: Device, variable: str) -> List[str]:
        patterns = self.variables_of_path(device.path).get(variable, [])
        if isinstance(patterns, str):
            patterns = [patterns]
        if not isinstance(patterns, list) or not all(isinstance(pattern, str) for pattern in patterns):
            raise ValueError(f"'{variable}' must be a list of file name patterns, found: {patterns}")
        return patterns

    def variables_of_path_with_parameters(
        self, path: Path, device_name: Optional[str] = None
    ) -> Tuple[Dict[str, Any], FrozenSet[str]]:
        """
        Like `variables_of_path`, for a folder whose variables may use names that are not variables there, e.g. the defaults of a
        part, which use the parameters of its instance (`{{ y + 22 }}`): the variables that use them stay as they are written.
        :return: the variables, and the names they use that are not variables of the path
        :raises TemplateRenderError: if a variable can't be computed for another reason (e.g. `a.nope` of an `a` that exists)
        :raises ValueError: like `variables_of_path`
        """
        unknown: FrozenSet[str] = frozenset()
        while True:
            try:
                return self.variables_of_path(path, device_name, unknown), unknown
            except UnknownVariableError as ex:
                if "." in ex.unknown or ex.unknown in unknown:
                    raise
                unknown = unknown | {ex.unknown}

    def variables_of_path(
        self, path: Path, device_name: Optional[str] = None, missing: FrozenSet[str] = frozenset()
    ) -> Dict[str, Any]:
        """
        :param path: a file or folder of the config directory
        :param device_name: the device to compute the variables of a path outside of the devices for: they get the variables of
            the device folder and `device`, like the files of the common folder do on that device
        :param missing: names the variables may use that are not known for the path: the variables that use them stay as they
            are written (see `render_variables`)
        :return: the variables of the YAML files for the path, computed (see `VariableManager.get_vars`): with `device` if the path is
            in the folder of a device or a device is given. Without a device, the variables that use `device` stay as they are
            written.
        :raises TemplateRenderError: if a variable can't be computed
        :raises ValueError: if the device is unknown, or the path is in the folder of another device
        """
        devices = Path(self.cfg_root, DEVICES_FOLDER_NAME).resolve()
        resolved = Path(path).resolve()
        if resolved.is_relative_to(devices) and resolved != devices:
            folder = resolved.relative_to(devices).parts[0]
            if device_name is not None and device_name != folder:
                raise ValueError(f"The path is in the folder of the device '{folder}', not of '{device_name}'")
            config = self._read_config(Path(devices, folder))
            context = None if config is None else {"device": config.openhasp_config_manager.device}
            return self._variable_manager.get_vars(Path(path), context, missing)
        if device_name is None:
            return self._variable_manager.get_vars(Path(path), missing=missing | {"device"})
        device_path = Path(self.cfg_root, DEVICES_FOLDER_NAME, device_name)
        config = self._read_config(device_path) if device_path.is_dir() else None
        if config is None:
            raise ValueError(f"Unknown device: {device_name}")
        variables = self._variable_manager.get_raw_vars_with_device(Path(path), device_path)
        return render_variables(variables, {"device": config.openhasp_config_manager.device}, missing)

    def _binary_image_names(self, device: Device, components: List[Component]) -> Set[str]:
        """
        :return: the names of the PNG images of the components that are deployed as binary images, see `BINARY_IMAGES_VARIABLE`
        """
        png_names = [c.name for c in components if isinstance(c, ImageComponent) and c.name.endswith(".png")]
        names = set(matching_names(self._file_patterns(device, BINARY_IMAGES_VARIABLE), png_names))
        taken = {c.name for c in components}
        for name in sorted(names):
            if f"{name[:-4]}.bin" in taken:
                raise AssertionError(f"Can't convert '{name}' to '{name[:-4]}.bin': a file with that name is deployed as well")
        return names

    def determine_device_jsonl_component_order_for_cmd(
        self,
        device: Device,
        cmd_component: CmdComponent,
    ) -> List[JsonlComponent]:
        """
        Determines the order of the jsonl components based on the order of their reference in cmd components.

        :param device: The device to analyze.
        :param cmd_component: The cmd component to analyze.
        :return: The ordered list of jsonl components.
        """
        device_cmd_components = device.cmd
        device_jsonl_components = device.jsonl

        return self._determine_device_jsonl_component_order_for_cmd(
            cmd_component=cmd_component,
            device_cmd_components=device_cmd_components,
            device_jsonl_components=device_jsonl_components,
        )

    def _determine_device_jsonl_component_order_for_cmd(
        self,
        cmd_component: CmdComponent,
        device_cmd_components: List[CmdComponent],
        device_jsonl_components: List[JsonlComponent],
    ) -> List[JsonlComponent]:
        """
        Determines an ordered list of all referenced jsonl components based on their reference in the given cmd component.

        :param cmd_component: The cmd component to analyze.
        :param device_cmd_components: The list of cmd components to check for references.
        :param device_jsonl_components: The list of jsonl components to order.
        :return: The ordered list of jsonl components.
        """
        jsonl_components = []

        for cmd in cmd_component.commands:
            if cmd.endswith(".jsonl"):
                jsonl_component_name = cmd.split("/")[-1]
                jsonl_component = next(filter(lambda x: x.name == jsonl_component_name, device_jsonl_components), None)
                if jsonl_component is None:
                    raise AssertionError(f"Component {jsonl_component_name} not found in device jsonl components")
                jsonl_components.append(jsonl_component)
            elif cmd.endswith(".cmd"):
                cmd_component_name = cmd.split("/")[-1]
                cmd_component = next(filter(lambda x: x.name == cmd_component_name, device_cmd_components), None)
                if cmd_component is None:
                    raise AssertionError(f"Component {cmd_component_name} not found in device cmd components")
                jsonl_components.extend(
                    self._determine_device_jsonl_component_order_for_cmd(
                        cmd_component, device_cmd_components, device_jsonl_components
                    )
                )

        return jsonl_components

    @staticmethod
    def _write_output(device: Device, name: str, output_content: str | bytes):
        device.output_dir.mkdir(parents=True, exist_ok=True)

        component_output_file = Path(device.output_dir, name)

        if isinstance(output_content, bytes):
            component_output_file.write_bytes(output_content)
        elif isinstance(output_content, str):
            component_output_file.write_text(output_content)
        else:
            raise AssertionError(f"Unsupported output type: {type(output_content)}")

    @staticmethod
    def _clear_output(device: Device):
        if device.output_dir.exists():
            shutil.rmtree(device.output_dir)


class _ConfigSection(dict):
    """A section of a `config.json` whose missing keys are errors that name the key with its section, and the file."""

    def __init__(self, data: dict, file: Path, path: str = ""):
        super().__init__(
            {
                key: _ConfigSection(value, file, f"{path}{key}.") if isinstance(value, dict) else value
                for key, value in data.items()
            }
        )
        self._file = file
        self._path = path

    def __missing__(self, key):
        raise ValueError(f"{self._file}: the key '{self._path}{key}' is missing")
