import json
from pathlib import Path

from openhasp_config_manager.manager import ConfigManager
from openhasp_config_manager.processing.variables import VariableManager
from tests.helpers import DEVICE_DIR, copy_test_config

LABEL = '{"page": 9, "id": 1, "obj": "label", "text": "{{ name }}"}\n'


def _text_of(cfg_root: Path, output: Path, name: str) -> str:
    """:return: the text of the label of the file `name` on the plate, after a generate"""
    variable_manager = VariableManager(cfg_root)
    variable_manager.read()
    manager = ConfigManager(cfg_root, output, variable_manager)
    for device in manager.analyze():
        manager.process(device)
    [line] = (output / "test_device" / name).read_text().splitlines()
    return json.loads(line)["text"]


class TestVariablesOfTheCommonFolder:
    def test_the_common_folder_wins_over_the_root(self, tmp_path):
        # GIVEN
        cfg_root = copy_test_config(
            tmp_path,
            {
                "name.yaml": "name: root\n",
                "common/name.yaml": "name: common\n",
                "common/page.jsonl": LABEL,
                f"{DEVICE_DIR}/boot.cmd": "run L:/common_page.jsonl\n",
            },
        )

        # WHEN
        text = _text_of(cfg_root, tmp_path / "output", "common_page.jsonl")

        # THEN
        assert text == "common"

    def test_a_subfolder_of_the_common_folder_wins_over_the_root(self, tmp_path):
        # GIVEN
        cfg_root = copy_test_config(
            tmp_path,
            {
                "name.yaml": "name: root\n",
                "common/dialog/name.yaml": "name: dialog\n",
                "common/dialog/page.jsonl": LABEL,
                f"{DEVICE_DIR}/boot.cmd": "run L:/common_dialog_page.jsonl\n",
            },
        )

        # WHEN
        text = _text_of(cfg_root, tmp_path / "output", "common_dialog_page.jsonl")

        # THEN
        assert text == "dialog"

    def test_the_device_folder_wins_over_the_common_folder(self, tmp_path):
        # GIVEN
        cfg_root = copy_test_config(
            tmp_path,
            {
                "name.yaml": "name: root\n",
                "common/name.yaml": "name: common\n",
                f"{DEVICE_DIR}/name.yaml": "name: device\n",
                "common/page.jsonl": LABEL,
                f"{DEVICE_DIR}/boot.cmd": "run L:/common_page.jsonl\n",
            },
        )

        # WHEN
        text = _text_of(cfg_root, tmp_path / "output", "common_page.jsonl")

        # THEN
        assert text == "device"

    def test_a_config_directory_below_a_folder_named_common(self, tmp_path):
        # GIVEN: the config directory is in a folder named `common`: the files of the device are not in the common folder
        cfg_root = copy_test_config(
            tmp_path / "common",
            {
                f"{DEVICE_DIR}/name.yaml": "name: device\n",
                f"{DEVICE_DIR}/home/name.yaml": "name: home\n",
                f"{DEVICE_DIR}/home/editor.jsonl": LABEL,
                f"{DEVICE_DIR}/boot.cmd": "run L:/home_editor.jsonl\n",
            },
        )

        # WHEN
        text = _text_of(cfg_root, tmp_path / "output", "home_editor.jsonl")

        # THEN: the deeper folder wins
        assert text == "home"
