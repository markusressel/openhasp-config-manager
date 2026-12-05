"""
Save, Revert, Deploy and Deploy-purge of the draft of the active tab, for the window in Qt Quick (port of
`gui/qt/window/draft_actions.py`). The entries of the File and Plate menus run them (`register_commands`), and the
Files part has buttons for them (`app.commands.trigger`).

Questions go through `app.asker`; it waits in an event loop, so after each answer what was asked about is checked again
(the tab may be closed, the device loaded again). A deployment that fails because of the files lists every problem of
the device in `deployProblems` (a `KeyedListModel`), which the Devices part shows.
"""

import asyncio
import logging
from pathlib import Path
from typing import TYPE_CHECKING, Any, Dict, List, Optional

from PyQt6.QtCore import QObject, pyqtProperty, pyqtSignal, pyqtSlot

from openhasp_config_manager.check import Issue, check_device_files
from openhasp_config_manager.deployment import OutputGenerationError, deploy_device, obsolete_files
from openhasp_config_manager.gui.domain.draft.files import FileChange, SaveConflictError, plan_save, write_save
from openhasp_config_manager.gui.domain.draft.session import PlateSession
from openhasp_config_manager.gui.qtcore.async_bridge import run_async
from openhasp_config_manager.gui.qtcore.operations import error_text, run_busy
from openhasp_config_manager.gui.quick.models import KeyedListModel
from openhasp_config_manager.gui.quick.window.dialogs import CANCEL, DISCARD, SAVE, Button
from openhasp_config_manager.gui.quick.window.menus import DEPLOY, DEPLOY_PURGE, REVERT, SAVE as SAVE_ID
from openhasp_config_manager.manager import ConfigManager
from openhasp_config_manager.openhasp_client.model.device import Device
from openhasp_config_manager.processing.variables import VariableManager

if TYPE_CHECKING:
    from openhasp_config_manager.gui.quick.app import App
    from openhasp_config_manager.gui.quick.window.commands import Commands

log = logging.getLogger(__name__)

SAVE_AND_DEPLOY, WITHOUT_CHANGES, DELETE = "save_and_deploy", "without_changes", "delete"


def issue_row(issue: Issue, config_dir: Path) -> Dict[str, Any]:
    """A problem of a deployment as QML shows it: every key always there."""
    location = ":".join(str(part) for part in (issue.file, issue.line) if part is not None)
    return {
        "severity": issue.severity.value,
        "message": issue.message,
        "location": location,
        "path": "" if issue.file is None else str(config_dir / issue.file),
        "line": issue.line or 0,
        "includedAt": " > ".join(issue.included_at or ()),
        "hints": list(issue.hints),
    }


class DraftActions(QObject):
    """See the module."""

    deployProblemsChanged = pyqtSignal()

    def __init__(self, app: "App", parent: Optional[QObject] = None):
        super().__init__(parent if parent is not None else app)
        self.app = app
        self._problems = KeyedListModel(self)
        self._problems_device = ""
        app.tabs.save_draft = self.save

    # --- the menus ---

    def register_commands(self, commands: "Commands"):
        commands.add(SAVE_ID, self.save, enabled=self.can_save)
        commands.add(REVERT, self.revert, enabled=self.can_revert)
        commands.add(DEPLOY, self.deploy, enabled=self.can_deploy)
        commands.add(DEPLOY_PURGE, lambda: self.deploy(purge=True), enabled=self.can_deploy)

    def can_save(self) -> bool:
        session = self.app.tabs.session
        if session is None:
            return False
        # Save writes every changed file (see `save`), also those of other tabs
        return session.is_dirty or (not session.is_part_alone and self.app.drafts.has_unsaved_files)

    def can_revert(self) -> bool:
        session = self.app.tabs.session
        return session is not None and session.is_dirty

    def can_deploy(self) -> bool:
        tab = self.app.tabs.active
        return tab is not None and tab.device is not None and not tab.editor.busy.busy

    # --- Save ---

    def save(self, session: Optional[PlateSession] = None) -> bool:
        """
        Write the changes of the draft into the source files: every changed file of the `ConfigDraft`, also those the
        active tab doesn't show (like IntelliJ's Save All, they are listed first). A part on its own has a draft of its own
        (with placeholder vars, and maybe a copy of a part the shared draft has too): only its tab saves it, its part alone.
        :param session: the draft whose files to save (by default the active tab's), e.g. a part on its own whose tab closes
        :return: whether the draft was saved
        """
        session = session or self.app.tabs.session
        if session is None:
            return False
        draft = session.config if session.is_part_alone else self.app.drafts.config_draft
        changes = self._plan(draft)
        if not changes:
            return False
        confirmed = self._confirm(session, changes)
        if confirmed is False:
            return False
        if confirmed is True:
            # the question waited in an event loop: write what the draft holds now, and only what was confirmed
            again = self._plan(draft)
            if again is None or {change.key for change in again} != {change.key for change in changes}:
                self.app.status.succeeded.emit("Nothing was saved: the draft changed while you were asked")
                return False
            changes = again
        try:
            write_save(changes)
        except OSError as ex:
            self.app.asker.tell("Save failed", error_text(ex))
            return False
        paths = {change.path.resolve() for change in changes}
        for change in changes:
            # own writes are no change on disk for the watcher; the text editor follows `config.written`
            self.app.config.wrote(change.path, change.content)
        # the tabs of other devices that show them
        self.app.tabs.mark_changed_in_background(paths)
        # the files are what the draft holds now: no need to load them again
        session.mark_saved({change.path: change.content for change in changes})
        self.app.status.succeeded.emit(f"Saved {len(changes)} file{'' if len(changes) == 1 else 's'}")
        self.app.commands.refresh()
        return True

    def _plan(self, draft) -> Optional[List[FileChange]]:
        try:
            return plan_save(draft)
        except (SaveConflictError, ValueError) as ex:
            self.app.asker.tell("Save failed", error_text(ex))
            return None

    def _confirm(self, session: PlateSession, changes: List[FileChange]) -> Optional[bool]:
        """
        Ask before writing files the user may not expect: files that the tab doesn't show, and shared files.
        :return: whether to save, None if there was nothing to ask
        """
        shown = self.app.tabs.shown_keys(session)
        hidden = [change for change in changes if change.key not in shown]
        common = [change for change in changes if change.is_common]
        if not hidden and not common:
            return None
        text = ""
        if hidden:
            text += "These files have changes too, which this tab doesn't show:\n\n" + "\n".join(
                session.display_paths(change.key for change in hidden)
            )
        if common:
            paths = [change.path for change in common]
            others = sorted(
                device.name
                for device in self.app.config.devices
                if device.name != session.device.name and any(component.path in paths for component in device.jsonl)
            )
            text += (
                ("\n\n" if text else "")
                + "These files are in the common folder and shared with other devices:\n\n"
                + "\n".join(session.display_paths(change.key for change in common))
                + (f"\n\nThe change also affects: {', '.join(others)}." if others else "")
            )
        answer = self.app.asker.ask(
            "Save shared files" if not hidden else "Save all changed files",
            text + "\n\nSave them anyway?",
            (Button(SAVE, "Save", "accept"), Button(CANCEL, "Cancel", "reject")),
        )
        return answer == SAVE

    # --- Revert ---

    def revert(self):
        tabs = self.app.tabs
        session = tabs.session
        if session is None or not session.is_dirty:
            return
        tab = tabs.active
        answer = self.app.asker.ask(
            "Revert",
            f"Discard all changes of the draft of {tab.name} and load its files again?",
            (Button(DISCARD, "Discard", "destroy"), Button(CANCEL, "Cancel", "reject")),
        )
        # the tab may have changed while the question waited
        if answer == DISCARD and tabs.active is tab and tabs.session is session:
            tabs.reload_draft()

    # --- Deploy ---

    def deploy(self, purge: bool = False):
        """
        Deploy the files of the device of the active tab as they are on disk, like the deploy command of the CLI.
        :param purge: also delete the files on the plate that the deployment doesn't upload (`--purge` of the CLI), after
            they were listed and the user confirmed it
        """
        tabs = self.app.tabs
        tab = tabs.active
        if tab is None or tab.device is None:
            return
        name = tab.name
        session = tabs.session
        if session is not None and session.is_dirty:
            answer = self.app.asker.ask(
                "Deploy",
                f"The draft of {name} has unsaved changes. Deploy uploads only the saved files.",
                (
                    Button(SAVE_AND_DEPLOY, "Save and deploy", "accept"),
                    Button(WITHOUT_CHANGES, "Deploy without the changes", "destroy"),
                    Button(CANCEL, "Cancel", "reject"),
                ),
            )
            if tabs.active is not tab or tab.device is None:
                # the tab closed or changed while the question waited
                return
            if answer == SAVE_AND_DEPLOY:
                if not self.save():
                    return
            elif answer != WITHOUT_CHANGES:
                return

        editor = tab.editor
        # the plate shows its files after the deploy, not the draft
        editor.plate.stop_live_preview()
        # of the device deployed to, also if another tab is active when it is done
        connection = self.app.plates.get(name)
        cfg = self.app.config.config_manager
        # its own ConfigManager: the editor may analyze the config directory at the same time (after Save)
        config_manager = ConfigManager(
            cfg_root=cfg.cfg_root,
            output_root=cfg.output_root,
            variable_manager=VariableManager(cfg_root=cfg.cfg_root),
        )
        status = self.app.status

        async def __device() -> Device:
            devices = await asyncio.to_thread(config_manager.analyze)
            device = next((device for device in devices if device.name == name), None)
            if device is None:
                raise ValueError(f"{name} is not in the config directory anymore")
            return device

        async def __deploy(delete: bool) -> bool:
            return await deploy_device(config_manager, await __device(), purge=delete)

        def __on_success(changed: bool):
            if changed:
                status.succeeded.emit(f"Deployed {name}: the plate loaded the new files")
                connection.plate_restored()
            else:
                status.succeeded.emit(f"{name} is already up to date")

        def __on_error(ex: Exception):
            if isinstance(ex, OutputGenerationError):
                self._explain_deploy_failure(config_manager, name)

        def __run(delete: bool):
            run_busy(
                __deploy(delete),
                busy=editor.busy,
                status=status,
                description=f"Deploying the saved files of {name}" + (" and removing the other files" if delete else ""),
                on_success=__on_success,
                on_error=__on_error,
            )

        if not purge:
            __run(False)
            return

        async def __obsolete() -> List[str]:
            return await obsolete_files(config_manager, await __device())

        def __on_listed(files: List[str]):
            if not files:
                status.succeeded.emit(f"{name} has no other files")
                __run(False)
            elif self.confirm_purge(name, files):
                __run(True)
            else:
                status.succeeded.emit(f"Nothing was deployed to {name}")

        run_busy(
            __obsolete(),
            busy=editor.busy,
            status=status,
            description=f"Looking for the files on {name} that the deployment doesn't upload",
            success_message=f"Listed the files of {name}",
            on_success=__on_listed,
            on_error=__on_error,
        )

    def confirm_purge(self, name: str, files: List[str]) -> bool:
        """:return: whether the user wants `files` deleted from the plate `name`"""
        answer = self.app.asker.ask(
            "Deploy and remove other files",
            f"{name} has {len(files)} file{'' if len(files) == 1 else 's'} that the deployment doesn't upload. "
            f"Delete {'it' if len(files) == 1 else 'them'} from the plate?\n\n" + "\n".join(sorted(files)),
            (Button(DELETE, "Delete and deploy", "destroy"), Button(CANCEL, "Cancel", "reject")),
        )
        return answer == DELETE

    # --- the problems of a deployment ---

    @pyqtProperty(QObject, constant=True)
    def deployProblems(self) -> KeyedListModel:
        """
        Every problem of the files of the device whose deployment failed last (a deployment stops at the first): rows
        `{severity, message, location, path, line, includedAt, hints}` (see `issue_row`), empty until one failed.
        """
        return self._problems

    @pyqtProperty(str, notify=deployProblemsChanged)
    def deployProblemsDevice(self) -> str:
        """The device of `deployProblems`, "" while there are none."""
        return self._problems_device

    @pyqtSlot()
    def clearDeployProblems(self):
        self.show_deploy_problems("", [])

    def show_deploy_problems(self, device: str, issues: List[Issue]):
        root = Path(self.app.config.config_manager.cfg_root).resolve()
        self._problems.show([(str(index), issue_row(issue, root)) for index, issue in enumerate(issues)])
        self._problems_device = device if issues else ""
        self.deployProblemsChanged.emit()

    def _explain_deploy_failure(self, config_manager: ConfigManager, name: str):
        """Lists every error the files of the device have (a deployment stops at the first), with how to fix them."""

        def __show(issues: List[Issue]):
            if issues:
                self.show_deploy_problems(name, issues)

        run_async(asyncio.to_thread(check_device_files, config_manager, name), on_success=__show)
