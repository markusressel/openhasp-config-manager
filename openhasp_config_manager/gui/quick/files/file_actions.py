"""
New files and folders, rename, move and delete in the Files view of the window in Qt Quick (port of
`gui/qt/window/file_actions.py`): `gui/domain/file_operations.py` makes a `FilePlan`, this asks about it through
`app.asker` and carries it out. The text editor (`app.code.follow`) and the pages (`app.tabs.reload_files`) follow it
afterwards, like after any other change of the files.

A question waits in an event loop, so the plan is made again after each answer: the files or the draft may have changed
meanwhile (a tab closed, a file saved), and what was possible may not be anymore. An operation also stops when the active
tab changed meanwhile: what it asked (the device whose boot.cmd runs a new file, the folders to move to) was about the
other one.
"""

import logging
from html import escape
from pathlib import Path
from typing import TYPE_CHECKING, Callable, List, Optional

from PyQt6.QtCore import QFile, QUrl
from PyQt6.QtGui import QDesktopServices

from openhasp_config_manager.gui.domain.file_operations import (
    ConfigFiles,
    FileOperationError,
    FilePlan,
    apply_plan,
    move_targets,
    plan_create,
    plan_delete,
    plan_move,
)
from openhasp_config_manager.gui.domain.files_view import (
    DELETE,
    MOVE,
    NEW_FILE,
    NEW_FOLDER,
    RENAME,
    REVEAL,
    blocked_reason,
    folder_name,
)
from openhasp_config_manager.gui.qtcore.operations import error_text
from openhasp_config_manager.gui.quick.window.dialogs import CANCEL, Button

if TYPE_CHECKING:
    from openhasp_config_manager.gui.quick.app import App
    from openhasp_config_manager.gui.quick.shared.tabs import Tab
    from openhasp_config_manager.openhasp_client.model.device import Device

log = logging.getLogger(__name__)

CONFIRM, CLOSE = "confirm", "close"
OPEN_PREFIX = "open:"

MAX_OPEN_BUTTONS = 3
"""More files to change are listed in a refusal, but get no button to open them."""


def move_to_trash(path: Path):
    """:raises OSError: if the file can't be moved to the trash (it is not deleted then)"""
    result = QFile.moveToTrash(str(path))
    moved = result[0] if isinstance(result, tuple) else result
    if not moved:
        raise OSError(f"{path} could not be moved to the trash.")


def show_in_file_manager(path: Path):
    """Show the folder (of a file) in the file manager."""
    QDesktopServices.openUrl(QUrl.fromLocalFile(str(path if path.is_dir() else path.parent)))


def refusal_markup(error: FileOperationError) -> str:
    """
    :return: why an operation is not possible, as rich text for the dialog: the summary, the explanation, each line to
        change (in a monospace font, its place below it) and the advice
    """
    lines = "".join(
        f"<p style='margin-left:12px'><code>{escape(reference.text, quote=False)}</code><br>"
        f"<span style='color:@text_muted'>{escape(reference.location, quote=False)}</span></p>"
        for reference in error.references
    )
    parts = [f"<p><b>{escape(error.summary, quote=False)}</b></p>"]
    parts.append(f"<p>{escape(error.explanation, quote=False)}</p>" if error.explanation else "")
    parts.append(lines)
    parts.append(f"<p>{escape(error.advice, quote=False)}</p>" if error.advice else "")
    return "".join(parts)


class FileActions:
    """See the module. `followed(plan)` is told after a plan was carried out (the Files view scans its folders again)."""

    def __init__(
        self,
        app: "App",
        followed: Callable[[FilePlan], None] = lambda plan: None,
        trash: Callable[[Path], None] = move_to_trash,
        show_folder: Callable[[Path], None] = show_in_file_manager,
    ):
        self._app = app
        self._followed = followed
        self._trash = trash
        self._show_folder = show_folder

    def request(self, action: str, path: Path):
        handlers = {
            NEW_FILE: self.new_file,
            NEW_FOLDER: self.new_folder,
            RENAME: self.rename,
            MOVE: self.move,
            DELETE: self.delete,
            REVEAL: self._show_folder,
        }
        handlers[action](path)

    @property
    def _files(self) -> ConfigFiles:
        return ConfigFiles(self._app.config.cfg_root)

    def _device(self) -> Optional["Device"]:
        """The device of the active tab, None without one (or while it loads)."""
        tab = self._app.tabs.active
        return None if tab is None else tab.device

    def new_file(self, folder: Path):
        tab = self._app.tabs.active
        default = "new.yaml" if folder.resolve() == self._files.root else "new.jsonl"
        name = self._ask_name("New file", "Name of the new file (.jsonl, .cmd or .yaml):", default)
        if name is None or not self._still(tab):
            return
        device = self._device()
        boot = None if device is None else Path(device.path, "boot.cmd")
        # whether boot.cmd runs it is only asked for a page file
        if boot is None or not name.endswith(".jsonl") or not boot.is_file():
            self._run(tab, f"New file {name}", lambda _run: plan_create(self._files, folder, name), None, open_new=True)
            return
        self._run(
            tab,
            f"New file {name}",
            lambda run: plan_create(self._files, folder, name, run_from=boot if run else None),
            confirm="Create",
            open_new=True,
            check=f"Run it from boot.cmd of {device.name}",
        )

    def new_folder(self, parent: Path):
        tab = self._app.tabs.active
        name = self._ask_name("New folder", "Name of the new folder:", "new_folder")
        if name is not None and self._still(tab):
            self._run(tab, f"New folder {name}", lambda _run: plan_create(self._files, parent, name), confirm=None)

    def rename(self, path: Path):
        tab = self._app.tabs.active
        # the name without its extension is selected: typing replaces it, the extension stays
        stem = len(path.name) if path.is_dir() else len(path.stem)
        name = self._ask_name("Rename", f"New name of {path.name}:", path.name, selected=stem)
        if name is not None and name != path.name and self._still(tab):
            self._run(
                tab, f"Rename {path.name}", lambda _run: plan_move(self._files, path, path.parent / name), confirm="Rename"
            )

    def move(self, path: Path):
        tab = self._app.tabs.active
        device = self._device()
        if device is None:
            return
        files = self._files
        targets = move_targets(files, path, Path(device.path))
        if not targets:
            self._app.asker.tell("Move", f"There is no other folder to move {path.name} to.")
            return
        names = [folder_name(files, target) for target in targets]
        name = self._app.asker.choose("Move", f"Move {path.name} to:", names)
        if name is not None and self._still(tab):
            target = targets[names.index(name)] / path.name
            self._run(tab, f"Move {path.name}", lambda _run: plan_move(self._files, path, target), confirm="Move")

    def delete(self, path: Path):
        tab = self._app.tabs.active
        self._run(tab, f"Delete {path.name}", lambda _run: plan_delete(self._files, path), confirm="Move to trash")

    # --- internals ---

    def _ask_name(self, title: str, label: str, default: str, selected: Optional[int] = None) -> Optional[str]:
        name = self._app.asker.ask_text(title, label, default, selected)
        return None if name is None else name.strip()

    def _still(self, tab: Optional["Tab"]) -> bool:
        """:return: whether the tab an operation started in is still the active one (a question waited meanwhile)"""
        return self._app.tabs.active is tab

    def _run(
        self,
        tab: Optional["Tab"],
        title: str,
        build: Callable[[bool], FilePlan],
        confirm: Optional[str],
        open_new: bool = False,
        check: str = "",
    ):
        """
        Make the plan, show it and ask (unless `confirm` is None), carry it out, and let the editor follow it.
        :param tab: the active tab when the operation started: it stops if another one is active after the question
        :param title: what is done, e.g. "Delete page.jsonl", for the dialogs
        :param build: makes the plan, with the option of the check box (True without one)
        :param confirm: the text of the button that carries it out
        :param check: an option of the plan, a check box of the question (checked at first): the plan is made again with
            the answer
        """
        plan = self._plan(title, build, True)
        if plan is None:
            return
        if confirm is not None:
            buttons = (Button(CONFIRM, confirm, "accept"), Button(CANCEL, "Cancel", "reject"))
            text = plan.description + "?" + "".join(f"\n\n{note}" for note in plan.notes)
            if check:
                answer, option = self._app.asker.ask_checked(plan.description, text, buttons, check, checked=True)
            else:
                answer, option = self._app.asker.ask(plan.description, text, buttons), True
            if answer != CONFIRM or not self._still(tab):
                return
            # the files or the draft may have changed while the question waited
            plan = self._plan(title, build, option)
            if plan is None:
                return
        try:
            apply_plan(plan, self._trash)
        except OSError as ex:
            self._app.asker.tell(plan.description, error_text(ex))
            return
        self._follow(plan, open_new)
        self._app.status.succeeded.emit(plan.description)

    def _plan(self, title: str, build: Callable[[bool], FilePlan], option: bool) -> Optional[FilePlan]:
        """:return: the plan, None if it is refused or blocked (the user was told why)"""
        try:
            plan = build(option)
        except FileOperationError as ex:
            self._refuse(title, ex)
            return None
        blocked = blocked_reason(plan, self._draft_files_with_changes(), self._app.code.dirty_files())
        if blocked is not None:
            self._app.asker.tell(plan.description, blocked)
            return None
        return plan

    def _draft_files_with_changes(self) -> List[Path]:
        """
        The files the drafts with unsaved changes show (of every device, and the parts on their own), not only the files
        that changed: such a draft can't follow a change of any of its files (the pages offer *Reload from disk* instead),
        and a file it keeps as it was would undo the change when it is saved.
        """
        tabs = self._app.tabs
        sessions = [*self._app.drafts.sessions.values(), *(tab.focus.session for tab in tabs.tabs if tab.is_part and tab.alone)]
        paths = []
        for session in sessions:
            if session.is_dirty:
                paths += [component.path for component in session.components]
                paths += [Path(key) for key in session.part_keys]
        return paths

    def _refuse(self, title: str, error: FileOperationError):
        """Say why an operation is not possible, with a button for each file to change first: it opens at its line."""
        files = self._files
        first_lines = {}
        for reference in error.references:
            first_lines.setdefault(reference.file, reference)
        names = [file.name for file in first_lines]
        buttons, opening = [], {}
        for index, (file, reference) in enumerate(list(first_lines.items())[:MAX_OPEN_BUTTONS]):
            # boot.cmd of two devices: name them by their path
            name = file.name if names.count(file.name) == 1 else files.config_path(file)
            opening[f"{OPEN_PREFIX}{index}"] = reference
            buttons.append(Button(f"{OPEN_PREFIX}{index}", f"Open {name}"))
        buttons.append(Button(CLOSE, "Close", "reject"))
        answer = self._app.asker.ask(f"{title}: not possible", refusal_markup(error), buttons, rich=True)
        reference = opening.get(answer)
        if reference is not None:
            self._app.shell.reveal(reference.file, reference.line)

    def _follow(self, plan: FilePlan, open_new: bool):
        """The text editor, the pages and the Files view follow the plan that was carried out."""
        config = self._app.config
        for path, content in plan.edits.items():
            config.wrote(path, content)
        for path, content in plan.creates:
            if content is not None:
                config.wrote(path, content)
        self._app.code.follow(plan)
        if open_new:
            for path, content in plan.creates:
                if content is not None:
                    self._app.shell.reveal(path, 1)
        self._followed(plan)
        self._app.tabs.reload_files(plan.touched)
