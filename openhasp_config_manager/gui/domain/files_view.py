"""
What the Files view of the window in Qt Quick shows (`gui/quick/files`), without Qt: the folders of the config directory
that hold the files of a device (`file_tree.scan_file_tree`) as a flat list of rows (the folders that are expanded show
their children), what each row looks like and says, the entries of its context menu, and the legend.

A port of what `gui/qt/widgets/source/file_tree.py` decides, so the backend and the QML only show it:

- A .jsonl file of the draft shows the pages it has objects on, in the accent if it has objects on the page shown (objects
  on page 0 count for every page), bold with a plus icon if new objects are added to it (the target).
- Files the plate never uses are hidden unless all are shown (`show_all`); shown, they are in italics, "not used".
- Files that are not part of the draft are dimmed, except variable files the plate's files use and parts the preview shows.
- The top-level folders say what they are for (global, shared, this device).

A row's key is the path of its file or folder, so a row stays the same row when the device is loaded again.
"""

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Set, Tuple

from openhasp_config_manager.gui.domain.file_operations import ConfigFiles, FilePlan
from openhasp_config_manager.gui.domain.file_tree import FileKind, FileNode, format_pages

# the entries of the context menu of a row (see `FileTree.menu`)
OPEN = "open"
EDIT_PART = "edit_part"
TARGET = "target"
NEW_FILE = "new_file"
NEW_FOLDER = "new_folder"
RENAME = "rename"
MOVE = "move"
DELETE = "delete"
COPY_PATH = "copy_path"
REVEAL = "reveal"
SEPARATOR = "separator"

ICONS = {
    FileKind.FOLDER: "folder-outline",
    FileKind.JSONL: "code-json",
    FileKind.CMD: "console-line",
    FileKind.VARIABLES: "variable",
    FileKind.CONFIG: "cog-outline",
}
TARGET_ICON = "plus-circle"

# how the name of a row is colored
TEXT, ACCENT, MUTED = "text", "accent", "muted"

# the top-level folders: (icon, the text of the second column, the explanation). The config directory itself only lists its global
# variable files, so it is named by that
ROLE_GLOBAL = (
    "earth",
    "global",
    "Variables in the root of the config directory (theme.yaml, global.vars.yaml, ...): they apply to every file.",
)
ROLE_COMMON = ("folder-multiple-outline", "shared", "The common folder: its files can be loaded by every device.")
ROLE_DEVICE = (
    "tablet",
    "this device",
    "The folder of the selected device: its files are only used by this device, and its variables override the ones above.",
)
GLOBAL_NAME = "Global variables"

VARIABLES_HINT = "Variables for the templates of the files in this folder and its subfolders."
CONFIG_HINT = (
    "The settings of the plate (WiFi, MQTT, the screen, ...). A deploy sends the ones that changed; "
    "most of them only apply after the plate restarted."
)
NOT_USED_HINT = "No startup script (boot.cmd, online.cmd, offline.cmd) runs it, so the plate never uses it."
NO_DEVICE_HINT = "Open a device to see its files."

SHOW_ALL_TIPS = (
    "Files the plate never uses are hidden (.jsonl and .cmd files no startup script runs, and variable files whose "
    "variables none of them uses): click to show them",
    "All files are shown: click to hide the files the plate never uses",
)
"""The tip of the button that shows all files: while they are hidden, while they are shown."""


def row_values(
    name: str,
    icon: str,
    second: str = "",
    tone: str = TEXT,
    icon_tone: str = TEXT,
    bold: bool = False,
    italic: bool = False,
    depth: int = 0,
    folder: bool = False,
    expanded: bool = False,
    tip: str = "",
) -> Dict[str, Any]:
    """A row as QML shows it, every key always there (also the rows of the legend)."""
    return {
        "name": name,
        "icon": icon,
        "second": second,
        "tone": tone,
        "iconTone": icon_tone,
        "bold": bold,
        "italic": italic,
        "depth": depth,
        "folder": folder,
        "expanded": expanded,
        "tip": tip,
    }


@dataclass
class Entry:
    """A file or folder of the tree, as it is while the files of a device are shown."""

    key: str
    path: Path
    name: str
    kind: FileKind
    depth: int
    parent: Optional[str]
    children: List[str] = field(default_factory=list)
    icon: str = ""
    second: str = ""
    tip: str = ""
    # whether the file matters for the plate (used, or variables); folders: whether any of their files does
    relevant: bool = False
    dimmed: bool = False
    italic: bool = False
    # the key of the component of the draft, for its .jsonl files
    component: Optional[str] = None

    @property
    def is_folder(self) -> bool:
        return self.kind == FileKind.FOLDER


@dataclass
class MenuEntry:
    """An entry of the context menu of a row; `reason` says why it is off (None: it is on)."""

    action: str
    text: str = ""
    icon: str = ""
    reason: Optional[str] = None
    checked: Optional[bool] = None
    keys: str = ""

    def values(self) -> Dict[str, Any]:
        return {
            "action": self.action,
            "text": self.text,
            "icon": self.icon,
            "enabled": self.reason is None,
            "reason": self.reason or "",
            "checkable": self.checked is not None,
            "checked": bool(self.checked),
            "keys": self.keys,
            "separator": self.action == SEPARATOR,
        }


class FileTree:
    """
    The tree of the files of a device: `set_files` when a device is shown, `set_state` when the pages of its files, the
    page or the target change. `rows()` are the rows that show. The folders the user collapsed stay collapsed when they
    show again (also those of another device); the others are expanded.
    """

    def __init__(self, show_all: bool = False):
        self.show_all = show_all
        self.collapsed: Set[str] = set()
        self.entries: Dict[str, Entry] = {}
        self._roots: List[str] = []
        self._keys: Dict[Path, str] = {}
        self._used: Dict[Path, str] = {}
        self._used_variables: Dict[Path, List[str]] = {}
        self._includers: Dict[Path, List[Path]] = {}
        self._by_component: Dict[str, str] = {}
        self.common_path: Optional[Path] = None
        self.pages: Dict[str, Set[int]] = {}
        self.page = 0
        self.target: Optional[str] = None

    @property
    def shown(self) -> bool:
        """Whether the files of a device are shown."""
        return self.common_path is not None

    def clear(self):
        self.entries = {}
        self._roots = []
        self._keys = {}
        self._by_component = {}
        self.common_path = None
        self.pages = {}
        self.target = None

    def set_files(
        self,
        roots: List[FileNode],
        components: Dict[Path, str],
        used: Dict[Path, str],
        used_variables: Dict[Path, List[str]],
        includers: Dict[Path, List[Path]],
        common_path: Path,
    ):
        """
        :param roots: the folders to show (see `scan_file_tree`)
        :param components: the path of each .jsonl file of the draft -> the key of its component
        :param used: the .cmd and .jsonl files the plate runs -> the startup script that runs them (see `used_files`)
        :param used_variables: the variable files the used files reference -> the referenced variables
            (see `used_variable_files`)
        :param includers: the parts -> the files that include them (see `including_files`)
        :param common_path: the common folder: its files are shared by all devices
        """
        self._keys = {path.resolve(): key for path, key in components.items()}
        self._used = {path.resolve(): script for path, script in used.items()}
        self._used_variables = {path.resolve(): names for path, names in used_variables.items()}
        self._includers = {part.resolve(): [path.resolve() for path in paths] for part, paths in includers.items()}
        self.common_path = common_path.resolve()
        self.entries = {}
        self._by_component = {}
        self._roots = [self._add(root, depth=0, parent=None).key for root in roots]

    def set_state(self, pages: Dict[str, Set[int]], page: int, target: Optional[str]):
        """
        :param pages: the key of each component of the draft -> the pages it has objects on
        :param page: the page shown in the editor
        :param target: the key of the component new objects are added to
        """
        self.pages = pages
        self.page = page
        self.target = target

    # --- the rows ---

    def rows(self) -> List[Tuple[str, Dict[str, Any]]]:
        """The rows that show, in order: (key, values)."""
        result = []

        def visit(key: str):
            entry = self.entries[key]
            if not self.show_all and not entry.relevant:
                return
            result.append((key, self._values(entry)))
            if entry.is_folder and key not in self.collapsed:
                for child in entry.children:
                    visit(child)

        for root in self._roots:
            visit(root)
        return result

    def _values(self, entry: Entry) -> Dict[str, Any]:
        if entry.component is None:
            return row_values(
                entry.name,
                entry.icon,
                second=entry.second,
                tone=MUTED if entry.dimmed else TEXT,
                icon_tone=MUTED if entry.dimmed else TEXT,
                italic=entry.italic,
                depth=entry.depth,
                folder=entry.is_folder,
                expanded=entry.is_folder and entry.key not in self.collapsed,
                tip=entry.tip,
            )
        pages = self.pages.get(entry.component, set())
        on_page = self.page in pages or 0 in pages
        is_target = entry.component == self.target
        return row_values(
            entry.name,
            TARGET_ICON if is_target else ICONS[FileKind.JSONL],
            second=format_pages(pages),
            tone=ACCENT if on_page else TEXT,
            icon_tone=ACCENT if is_target else TEXT,
            bold=is_target,
            depth=entry.depth,
            tip=self._component_tip(entry, pages, is_target),
        )

    def _component_tip(self, entry: Entry, pages: Set[int], is_target: bool) -> str:
        lines = [str(entry.path), f"Objects on {format_pages(pages)}" if pages else "No objects yet"]
        if self._is_shared(entry.path):
            lines.append("Shared: saving it changes the pages of every device that loads it.")
        if is_target:
            lines.append(f"New objects on page {self.page} are added to this file.")
        else:
            lines.append('To add new objects to this file, choose "Add new objects here" in its context menu.')
        return "\n".join(lines)

    # --- the entries ---

    def _add(self, node: FileNode, depth: int, parent: Optional[str]) -> Entry:
        entry = Entry(
            key=str(node.path),
            path=node.path,
            name=node.name,
            kind=node.kind,
            depth=depth,
            parent=parent,
            icon=ICONS[node.kind],
        )
        self.entries[entry.key] = entry
        if node.kind == FileKind.FOLDER:
            for child in node.children:
                child_entry = self._add(child, depth + 1, entry.key)
                entry.children.append(child_entry.key)
                entry.relevant |= child_entry.relevant
            if depth == 0:
                role = self._role_of(node)
                icon, second, explanation = role
                if role == ROLE_GLOBAL:
                    entry.name = GLOBAL_NAME
                entry.icon = icon
                entry.second = second
                entry.tip = f"{node.path}\n{explanation}"
            return entry

        if node.kind == FileKind.CONFIG:
            entry.relevant = True
            entry.second = "settings"
            entry.tip = f"{node.path}\n{CONFIG_HINT}"
            return entry

        path = node.path.resolve()
        script = self._used.get(path)
        variables = self._used_variables.get(path)
        entry.relevant = script is not None or variables is not None
        key = self._keys.get(path)
        if key is not None:
            entry.component = key
            self._by_component[key] = entry.key
            return entry

        includers = self._includers.get(path) if script is not None else None
        # not part of the draft: dimmed, unless it is a variable file the plate's files use, or a part the preview shows
        entry.dimmed = not (node.kind == FileKind.VARIABLES and variables is not None) and not (
            includers is not None and self._in_preview(path)
        )
        if node.kind == FileKind.VARIABLES and variables is not None:
            used_names = f"Used: {', '.join(variables)}" if variables else "Could not be read as YAML."
            entry.second = ", ".join(variables) if variables else "invalid YAML"
            entry.tip = f"{VARIABLES_HINT}\n{used_names}"
        elif node.kind == FileKind.VARIABLES:
            entry.second = "not used"
            entry.tip = f"{VARIABLES_HINT}\nNone of them is used by a file the plate runs."
            entry.italic = True
        elif script is None:
            entry.second = "not used"
            entry.tip = NOT_USED_HINT
            entry.italic = True
        elif includers is not None:
            entry.second = "part"
            names = ", ".join(self._display_path(including) for including in includers)
            shown = (
                'The preview shows its objects with the files that include them: change them with "Edit the part".'
                if self._in_preview(path)
                else "The preview doesn't show its objects: no file of the draft includes it."
            )
            entry.tip = f"A part, included (!include) by {names} ({script}).\n{shown}"
        elif node.kind == FileKind.JSONL:
            entry.second = script
            entry.tip = f"Loaded by {script} on the plate. The editor shows the pages that boot.cmd loads."
        else:
            entry.tip = f"Run by the plate ({script})."
        return entry

    def _role_of(self, node: FileNode) -> Tuple[str, str, str]:
        """:return: what a top-level folder is for (see `ROLE_GLOBAL`)"""
        path = node.path.resolve()
        if path == self.common_path:
            return ROLE_COMMON
        if path == self.common_path.parent:
            return ROLE_GLOBAL
        return ROLE_DEVICE

    def _in_preview(self, part: Path, seen: Optional[Set[Path]] = None) -> bool:
        """:return: whether a file of the draft includes the part, directly or through other parts"""
        seen = set() if seen is None else seen
        seen.add(part)
        return any(
            including in self._keys or (including not in seen and self._in_preview(including, seen))
            for including in self._includers.get(part, [])
        )

    def _display_path(self, path: Path) -> str:
        """:return: the path of a file relative to the config directory"""
        try:
            return path.relative_to(self.common_path.parent).as_posix()
        except ValueError:
            return str(path)

    def _is_shared(self, path: Path) -> bool:
        return self.common_path is not None and path.resolve().is_relative_to(self.common_path)

    # --- expanding ---

    def is_expanded(self, key: str) -> bool:
        return key not in self.collapsed

    def set_expanded(self, key: str, expanded: bool) -> bool:
        """:return: whether it changed (only folders expand)"""
        entry = self.entries.get(key)
        if entry is None or not entry.is_folder or expanded == self.is_expanded(key):
            return False
        if expanded:
            self.collapsed.discard(key)
        else:
            self.collapsed.add(key)
        return True

    def key_of_component(self, component: Optional[str]) -> Optional[str]:
        """:return: the key of the row of a component of the draft, None if it has none"""
        return None if component is None else self._by_component.get(component)

    def reveal(self, key: str):
        """Expand the folders around a row, so it shows (unless it is hidden as not used)."""
        parent = self.entries[key].parent
        while parent is not None:
            self.collapsed.discard(parent)
            parent = self.entries[parent].parent

    def component_of(self, key: Optional[str]) -> Optional[str]:
        entry = None if key is None else self.entries.get(key)
        return None if entry is None else entry.component

    def search(self, text: str, start: Optional[str], keys: Sequence[str]) -> Optional[str]:
        """
        Type-ahead: the first row of `keys` (those that show) at or after `start` whose name starts with `text` (any case),
        wrapping around.
        """
        if not keys or not text:
            return None
        begin = keys.index(start) if start in keys else 0
        text = text.casefold()
        for key in [*keys[begin:], *keys[:begin]]:
            if self.entries[key].name.casefold().startswith(text):
                return key
        return None

    # --- the context menu ---

    def is_part_file(self, path: Path) -> bool:
        """
        :return: whether a file can be edited as a part: a .jsonl file that is not a page file of the device (the preview
            shows it on its own if no page includes it)
        """
        return path.suffix == ".jsonl" and path.is_file() and path.resolve() not in self._keys

    def file_actions(self, path: Path) -> List[MenuEntry]:
        """The file operations of a file or folder; the ones that are not possible say why."""
        files = ConfigFiles(self.common_path.parent)
        path = path.resolve()
        result = []
        if path.is_dir():
            result.append(MenuEntry(NEW_FILE, "New file…", "file-plus-outline"))
            at_root = "The root of the config directory only holds variable files." if path == files.root else None
            result.append(MenuEntry(NEW_FOLDER, "New folder…", "folder-plus-outline", at_root))
        protected = "It is the root of the config directory." if path == files.root else files.is_protected(path)
        result.append(MenuEntry(RENAME, "Rename…", "rename-outline", protected, keys="F2"))
        result.append(MenuEntry(MOVE, "Move to…", "folder-move-outline", protected))
        deletion = protected if path == files.root else files.deletion_blocked(path)
        result.append(MenuEntry(DELETE, "Delete…", "delete-outline", deletion, keys="Del"))
        return result

    def menu(self, key: str) -> List[MenuEntry]:
        """The context menu of a row."""
        entry = self.entries[key]
        path = entry.path
        result = []
        if path.is_file():
            result.append(MenuEntry(OPEN, "Edit as text", "file-edit-outline", keys="Enter"))
        if self.is_part_file(path):
            result.append(MenuEntry(EDIT_PART, "Edit the part", "puzzle-edit-outline"))
        if entry.component is not None:
            result.append(MenuEntry(TARGET, "Add new objects here", TARGET_ICON, checked=entry.component == self.target))
        if result:
            result.append(MenuEntry(SEPARATOR))
        result.extend(self.file_actions(path))
        result.append(MenuEntry(SEPARATOR))
        result.append(MenuEntry(COPY_PATH, "Copy path", "content-copy"))
        result.append(MenuEntry(REVEAL, "Show in the file manager", "folder-open-outline"))
        return result


# --- the legend ---

LEGEND: List[Tuple[Dict[str, Any], str]] = [
    (
        row_values("name.jsonl", ICONS[FileKind.JSONL], second="p1", tone=ACCENT),
        "has objects on the page shown in the preview (objects on page 0, like the navbar, count for every page)",
    ),
    (
        row_values("name.jsonl", TARGET_ICON, second="p1–p3", icon_tone=ACCENT, bold=True),
        'new objects are added to this file (choose it with "Add new objects here" in its context menu)',
    ),
    (
        row_values("name.cmd", ICONS[FileKind.CMD], second="boot.cmd", tone=MUTED, icon_tone=MUTED),
        "not part of the draft: the preview doesn't show objects of it",
    ),
    (
        row_values("name.jsonl", ICONS[FileKind.JSONL], second="not used", tone=MUTED, icon_tone=MUTED, italic=True),
        "no startup script (boot.cmd, online.cmd, offline.cmd) runs it. Shown with the eye button",
    ),
    (
        row_values("vars.yaml", ICONS[FileKind.VARIABLES], second="not used", tone=MUTED, icon_tone=MUTED, italic=True),
        "none of its variables is used by a file the plate runs",
    ),
    (
        row_values("config.json", ICONS[FileKind.CONFIG], second="settings"),
        "the settings of the plate (WiFi, MQTT, the screen, ...), sent with every deploy",
    ),
]
"""What the colors of the tree mean: a sample row, and its explanation."""

LEGEND_COLUMN = [
    "p1, p2–p4: the pages a .jsonl file has objects on",
    "boot.cmd, ...: the startup script that loads a file that is not in the draft",
    "part: a .jsonl file that other files include (!include); the preview shows its objects with them",
    "title, theme: the variables of a variable file that are used",
    "global, shared, this device: what the top-level folders are for. The ones further down win: the variables of the "
    "device override the shared and the global ones",
]
"""What the second column of the tree says."""


def legend_rows() -> List[Dict[str, Any]]:
    """The legend as QML shows it: each sample row with its explanation (`text`)."""
    return [{**sample, "text": text} for sample, text in LEGEND]


# --- carrying out file operations ---


def blocked_reason(plan: FilePlan, draft_dirty: Iterable[Path], editor_dirty: Iterable[Path]) -> Optional[str]:
    """
    :param draft_dirty: the files the drafts with unsaved changes show (of any device), not only the changed ones
    :param editor_dirty: the files with unsaved changes of the text editor
    :return: why the plan can't be carried out now: unsaved changes in the files it changes, None if it can
    """
    touched = plan.touched
    if any(within(path.resolve(), touched) for path in draft_dirty):
        return "The draft has unsaved changes in files this changes. Save or revert the draft first."
    unsaved = [path for path in editor_dirty if within(path.resolve(), touched)]
    if unsaved:
        return f"The text editor has unsaved changes in {', '.join(path.name for path in unsaved)}. Save them first."
    return None


def within(path: Path, roots: Iterable[Path]) -> bool:
    return any(path == root or path.is_relative_to(root) for root in roots)


def folder_name(files: ConfigFiles, folder: Path) -> str:
    """:return: how a folder to move something to is named in the choice"""
    return f"{files.root.name} (the root: global variables)" if folder == files.root else files.config_path(folder)
