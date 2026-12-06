from pathlib import Path

from openhasp_config_manager.gui.domain.config_dirs import (
    DEFAULT_OUTPUT_DIR,
    RECENT_LIMIT,
    StartChoice,
    choose_start,
    openable,
    output_dir,
    remember,
)


def _config_dir(path: Path) -> Path:
    (path / "devices").mkdir(parents=True)
    return path


def test_given_directory_wins(tmp_path):
    _config_dir(tmp_path / "openhasp-configs")
    given = _config_dir(tmp_path / "other")
    assert choose_start(given, tmp_path, [str(tmp_path / "openhasp-configs")]) == StartChoice(given, from_command_line=True)


def test_given_directory_that_is_no_config_directory_shows_the_start_screen(tmp_path):
    (tmp_path / "empty").mkdir()
    choice = choose_start(tmp_path / "empty", tmp_path, [])
    assert choice.path is None and "no 'devices' folder" in choice.problem
    assert "doesn't exist" in choose_start(tmp_path / "gone", tmp_path, []).problem


def test_default_directory_of_the_current_directory_before_the_last_one(tmp_path):
    _config_dir(tmp_path / "openhasp-configs")
    last = _config_dir(tmp_path / "last")
    choice = choose_start(None, tmp_path, [str(last)])
    assert choice == StartChoice(Path("./openhasp-configs"), from_command_line=True)


def test_last_directory_without_a_default(tmp_path):
    last = _config_dir(tmp_path / "last")
    assert choose_start(None, tmp_path, [str(last), str(tmp_path)]) == StartChoice(last)


def test_start_screen_without_a_directory_or_when_the_last_one_is_gone(tmp_path):
    assert choose_start(None, tmp_path, []) == StartChoice(None)
    choice = choose_start(None, tmp_path, [str(tmp_path / "gone")])
    assert choice.path is None and "used last" in choice.problem


def test_recent_list_is_limited_and_drops_gone_directories(tmp_path):
    recent: list[str] = []
    for index in range(RECENT_LIMIT + 2):
        recent = remember(recent, _config_dir(tmp_path / str(index)))
    assert recent == [str(tmp_path / str(index)) for index in reversed(range(2, RECENT_LIMIT + 2))]
    # opened again: first, once
    recent = remember(recent, tmp_path / "5")
    assert recent[0] == str(tmp_path / "5") and recent.count(str(tmp_path / "5")) == 1
    (tmp_path / "5" / "devices").rmdir()
    assert str(tmp_path / "5") not in openable(recent) and len(openable(recent)) == RECENT_LIMIT - 1


def test_output_directory(tmp_path):
    assert output_dir(tmp_path, Path("out"), False) == Path("out")
    assert output_dir(tmp_path, None, True) == DEFAULT_OUTPUT_DIR
    assert output_dir(tmp_path, None, False) == tmp_path / ".openhasp-config-manager" / "output"
