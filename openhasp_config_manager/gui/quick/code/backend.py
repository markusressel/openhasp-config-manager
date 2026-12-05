"""
The backend of the Code view (`app.code`, the text editor): a stub until Phase 2 ports the editor. What the window needs
of it already is here, behaving like an editor without open files: `reveal(path, line)` (the shell opens the view
first), `open_file`, `dirty_files`, `open_files`, `external_changes(paths)`, `follow(plan)` (a file operation moved
files), and the `editor` section of the state file (`state()`, `stateChanged`).
"""

from pathlib import Path
from typing import TYPE_CHECKING, Any, Dict, List, Optional, Set, Tuple

from PyQt6.QtCore import pyqtSignal

from openhasp_config_manager.gui.domain.gui_state import describe_editor
from openhasp_config_manager.gui.quick.engine import qml_file
from openhasp_config_manager.gui.quick.part import PartBackend

if TYPE_CHECKING:
    from openhasp_config_manager.gui.domain.file_operations import FilePlan
    from openhasp_config_manager.gui.quick.app import App

VIEW = "jsonl_dock"
RENDERED = "rendered"
"""The mode of the view (`source`, `split`, `rendered`), as the state file says it: the widget window's default."""


class CodeBackend(PartBackend):
    name = "code"

    stateChanged = pyqtSignal()
    """What the state file says about the editor changed."""

    def __init__(self, app: "App"):
        super().__init__(app)
        self.revealed: Optional[Tuple[Path, int]] = None
        """The last place `reveal` or `open_file` asked for (the stub only notes it)."""
        app.toolWindows.provide(VIEW, qml_file("Ohcm.Code", "CodeView"))

    def reveal(self, path: Path, line: int) -> None:
        """Show `line` (from 1) of a file of the config directory, in a tab of its own."""
        self.revealed = (Path(path), line)

    def open_file(self, path: Path) -> None:
        """Open a file in a tab (or show its tab)."""
        self.revealed = (Path(path), 1)

    def dirty_files(self) -> List[Path]:
        """The open files with unsaved text (the window asks about them before it closes)."""
        return []

    def open_files(self) -> List[Path]:
        return []

    def external_changes(self, paths: Set[Path]) -> None:
        """Files changed outside of the editor: clean tabs load them again, tabs with changes show a banner."""

    def follow(self, plan: "FilePlan") -> None:
        """A file operation renamed or moved files: their tabs follow."""

    def state(self) -> Dict[str, Any]:
        """The `editor` section of the state file (`describe_editor`)."""
        return describe_editor(RENDERED, [], None, self.app.config.cfg_root)
