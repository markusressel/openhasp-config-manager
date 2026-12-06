"""
Which config directory the GUI opens (Qt-free): the one of `-c`, else `./openhasp-configs` if it exists, else the one used
last, else none (the start screen). Also the list of recently opened directories and where the output of a directory
goes. The list is kept in QSettings by `gui/qtcore/recent_config_dirs.py`.
"""

from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional, Sequence

from openhasp_config_manager.const import DEVICES_FOLDER_NAME
from openhasp_config_manager.gui.domain.gui_state import STATE_DIR_NAME

DEFAULT_CONFIG_DIR = Path("./openhasp-configs")
"""The config directory in the current directory, used without `-c` (as before the GUI could choose one)."""
DEFAULT_OUTPUT_DIR = Path("./output")
"""The output directory of a config directory of the command line, without `-o`."""
OUTPUT_DIR_NAME = "output"
"""The output directory of a config directory chosen in the GUI: `<config>/.openhasp-config-manager/output`."""
RECENT_LIMIT = 8


def config_dir_problem(path: Path) -> str:
    """:return: why `path` is no config directory (it must be a folder with `devices/`, see `ConfigManager.analyze`), "" if it is one"""
    if not path.exists():
        return f"{path} doesn't exist."
    if not path.is_dir():
        return f"{path} is no folder."
    if not (path / DEVICES_FOLDER_NAME).is_dir():
        return (
            f"{path} is no config directory: it has no '{DEVICES_FOLDER_NAME}' folder (see the README, \"Folder Structure\")."
        )
    return ""


@dataclass(frozen=True)
class StartChoice:
    """What the GUI opens when it starts."""

    path: Optional[Path]
    """The config directory to open, None for the start screen."""
    problem: str = ""
    """Why the start screen shows instead of a directory ("" for none, or for a directory that opens)."""
    from_command_line: bool = False
    """The directory came from `-c` or the current directory (its output goes to `./output` as before)."""


def choose_start(given: Optional[Path], cwd: Path, recent: Sequence[str]) -> StartChoice:
    """
    :param given: the directory of `-c`, None without it
    :param cwd: the current directory, which may have the default `openhasp-configs`
    :param recent: the recently opened directories, the last one first
    """
    if given is None and (cwd / DEFAULT_CONFIG_DIR).is_dir():
        given = DEFAULT_CONFIG_DIR
    if given is not None:
        problem = config_dir_problem(cwd / given)
        return StartChoice(None if problem else given, problem, from_command_line=True)
    if recent:
        last = Path(recent[0])
        problem = config_dir_problem(last)
        if not problem:
            return StartChoice(last)
        return StartChoice(None, f"The config directory used last can't be opened: {problem}")
    return StartChoice(None)


def remember(recent: Sequence[str], path: Path, limit: int = RECENT_LIMIT) -> List[str]:
    """:return: `recent` with `path` (resolved) first, each directory once, at most `limit`"""
    opened = str(path.resolve())
    return [opened, *(entry for entry in recent if entry != opened)][:limit]


def openable(recent: Sequence[str]) -> List[str]:
    """:return: the recent directories that are still config directories (the gone ones are dropped)"""
    return [entry for entry in recent if not config_dir_problem(Path(entry))]


def output_dir(config_dir: Path, given: Optional[Path], from_command_line: bool) -> Path:
    """
    The output directory of `config_dir`: `-o` if given; `./output` for a directory of the command line (as before);
    inside the config directory for one chosen in the GUI, which doesn't depend on the current directory.
    """
    if given is not None:
        return given
    if from_command_line:
        return DEFAULT_OUTPUT_DIR
    return config_dir / STATE_DIR_NAME / OUTPUT_DIR_NAME
