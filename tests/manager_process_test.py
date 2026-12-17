import json
from pathlib import Path

import pytest

from openhasp_config_manager.manager import ConfigManager
from openhasp_config_manager.processing.variables import VariableManager
from tests import TestBase
from tests.helpers import copy_test_config, write_page


class TestConfigManager(TestBase):
    def test_process_whole_config(self, tmp_path):
        # GIVEN
        variable_manager = VariableManager(self.cfg_root)
        manager = ConfigManager(self.cfg_root, tmp_path, variable_manager)

        devices = manager.analyze()

        # WHEN
        for device in devices:
            manager.process(device)

        # THEN
        file_count = 0
        for file in tmp_path.rglob("*.jsonl"):
            file_count += 1
            content = file.read_text()
            assert len(content) > 0
            for line in content.splitlines():
                assert line.startswith("{")
                assert line.endswith("}")

        assert file_count > 0

    def test_image_file_is_copied_when_referenced_in_jsonl_src(self, tmp_path):
        # GIVEN
        variable_manager = VariableManager(self.cfg_root)
        manager = ConfigManager(self.cfg_root, tmp_path, variable_manager)

        devices = manager.analyze()

        # WHEN
        for device in devices:
            manager.process(device)

        # THEN
        file_count = 0
        for file in tmp_path.rglob("*.png"):
            file_count += 1
            content = file.read_bytes()
            assert len(content) > 0

        assert file_count > 0

    def test_global_variable(self, tmp_path):
        # GIVEN
        variable_manager = VariableManager(self.cfg_root)
        manager = ConfigManager(self.cfg_root, tmp_path, variable_manager)
        devices = manager.analyze()

        # WHEN
        for device in devices:
            manager.process(device)

        # THEN
        home_page_file = Path(tmp_path, "test_device", "home_page.jsonl")
        content = home_page_file.read_text()
        assert "global_var_value" in content
        assert "global_value" not in content
        assert "test_device_value" in content

    def test_a_file_that_is_only_included_is_not_deployed_on_its_own(self, tmp_path):
        # GIVEN: a page includes a part that no .cmd file runs
        cfg_root = copy_test_config(
            tmp_path, {"common/parts/dot.jsonl": '{"page": 9, "id": "{{ id }}", "obj": "obj", "x": "{{ id * 2 }}"}\n'}
        )
        (cfg_root / "devices" / "test_device" / "home" / "dots.jsonl").write_text(
            '{"!include": "common/parts/dot.jsonl", "for": {"id": [1, 2]}}\n'
        )
        home_cmd = cfg_root / "devices" / "test_device" / "home.cmd"
        home_cmd.write_text(home_cmd.read_text().rstrip("\n") + "\nrun L:/home_dots.jsonl\n")
        variable_manager = VariableManager(cfg_root)
        variable_manager.read()
        manager = ConfigManager(cfg_root, tmp_path / "output", variable_manager)

        # WHEN
        for device in manager.analyze():
            manager.process(device)

        # THEN
        output = tmp_path / "output" / "test_device"
        assert not (output / "common_parts_dot.jsonl").exists()
        assert [json.loads(line) for line in (output / "home_dots.jsonl").read_text().splitlines()] == [
            {"page": 9, "id": 1, "obj": "obj", "x": 2},
            {"page": 9, "id": 2, "obj": "obj", "x": 4},
        ]


    def test_the_hasp_pages_file_is_preprocessed_like_the_files_a_cmd_file_runs(self, tmp_path):
        # GIVEN: the file that `hasp.pages` names has a comment, an object over several lines and a template
        cfg_root = copy_test_config(
            tmp_path,
            {
                "devices/test_device/pages.jsonl": (
                    "// the pages of the plate\n"
                    '{"page": 9, "id": 1, "obj": "label",\n'
                    ' "text": "{{ 20 + 22 }}"}\n'
                ),
            },
        )
        manager = _manager(cfg_root, tmp_path / "output")

        # WHEN
        for device in manager.analyze():
            manager.process(device)

        # THEN
        output = tmp_path / "output" / "test_device" / "pages.jsonl"
        assert [json.loads(line) for line in output.read_text().splitlines()] == [
            {"page": 9, "id": 1, "obj": "label", "text": "42"},
        ]

    @pytest.mark.parametrize("pages", ["L:/pages.jsonl", "/pages.jsonl", "pages.jsonl"])
    def test_the_hasp_pages_file_is_found_in_every_spelling(self, tmp_path, pages):
        # GIVEN: `hasp.pages` as openHASP 0.7 writes it (`L:/`), as older versions do (`/`), and without either
        cfg_root = copy_test_config(tmp_path, {"devices/test_device/pages.jsonl": '{"page": 9, "id": 1, "obj": "label"}\n'})
        _set_hasp_pages(cfg_root, pages)
        manager = _manager(cfg_root, tmp_path / "output")

        # WHEN
        for device in manager.analyze():
            manager.process(device)

        # THEN
        assert (tmp_path / "output" / "test_device" / "pages.jsonl").is_file()


def _set_hasp_pages(cfg_root: Path, value: str):
    config_file = cfg_root / "devices" / "test_device" / "config.json"
    config = json.loads(config_file.read_text())
    config["hasp"]["pages"] = value
    config_file.write_text(json.dumps(config))


def _set_file_name_limit(cfg_root: Path, value):
    config_file = cfg_root / "devices" / "test_device" / "config.json"
    config = json.loads(config_file.read_text())
    config["openhasp_config_manager"]["device"]["max_file_name_length"] = value
    config_file.write_text(json.dumps(config))


def _manager(cfg_root: Path, output: Path) -> ConfigManager:
    variable_manager = VariableManager(cfg_root)
    variable_manager.read()
    return ConfigManager(cfg_root, output, variable_manager)


class TestFileNameLimit(TestBase):
    def test_the_limit_is_255_unless_the_device_sets_one(self, tmp_path):
        cfg_root = copy_test_config(tmp_path)
        (device,) = _manager(cfg_root, tmp_path / "output").analyze()
        assert device.config.openhasp_config_manager.device.max_file_name_length == 255

        _set_file_name_limit(cfg_root, 31)
        (device,) = _manager(cfg_root, tmp_path / "output").analyze()
        assert device.config.openhasp_config_manager.device.max_file_name_length == 31

    @pytest.mark.parametrize("value", [0, -1, "31", 31.5, True])
    def test_a_limit_that_is_not_a_positive_whole_number_is_refused(self, tmp_path, value):
        cfg_root = copy_test_config(tmp_path)
        _set_file_name_limit(cfg_root, value)

        with pytest.raises(Exception, match="max_file_name_length must be a positive whole number"):
            _manager(cfg_root, tmp_path / "output").analyze()

    def test_a_deploy_refuses_names_longer_than_the_limit_of_the_device(self, tmp_path):
        # GIVEN: a page of 32 characters on the plate, which fits the default but not a limit of 31
        cfg_root = copy_test_config(
            tmp_path, {"devices/test_device/home/thirty_two_characters.jsonl": '{"page": 1, "id": 9}\n'}
        )
        home_cmd = cfg_root / "devices" / "test_device" / "home.cmd"
        home_cmd.write_text(home_cmd.read_text().rstrip("\n") + "\nrun L:/home_thirty_two_characters.jsonl\n")
        assert len("home_thirty_two_characters.jsonl") == 32
        for device in _manager(cfg_root, tmp_path / "output").analyze():
            _manager(cfg_root, tmp_path / "output").process(device)

        # WHEN
        _set_file_name_limit(cfg_root, 31)
        manager = _manager(cfg_root, tmp_path / "output2")

        # THEN
        with pytest.raises(Exception, match="must not exceed 31 characters, but was 32: home_thirty_two_characters.jsonl"):
            for device in manager.analyze():
                manager.process(device)


class TestFileNameCollisions:
    def test_two_paths_that_flatten_to_the_same_name_are_an_error(self, tmp_path):
        # GIVEN
        cfg_root = copy_test_config(
            tmp_path,
            {
                "devices/test_device/a_b/c.jsonl": '{"page": 9, "id": 1, "obj": "label"}\n',
                "devices/test_device/a/b_c.jsonl": '{"page": 9, "id": 2, "obj": "label"}\n',
            },
        )
        manager = _manager(cfg_root, tmp_path / "output")
        (device,) = manager.analyze()

        # WHEN
        with pytest.raises(ValueError) as error:
            manager.process(device)

        # THEN
        assert str(error.value) == (
            "The files devices/test_device/a/b_c.jsonl and devices/test_device/a_b/c.jsonl have the same name on the plate, "
            "'a_b_c.jsonl': rename one of them"
        )

    def test_a_file_of_the_device_with_the_name_of_a_file_of_common(self, tmp_path):
        # GIVEN
        cfg_root = copy_test_config(tmp_path, {"devices/test_device/common_online.cmd": "\n"})
        manager = _manager(cfg_root, tmp_path / "output")
        (device,) = manager.analyze()

        # WHEN
        collisions = manager.file_name_collisions(device)

        # THEN
        assert collisions == [
            "The files common/online.cmd and devices/test_device/common_online.cmd have the same name on the plate, "
            "'common_online.cmd': rename one of them"
        ]


class TestWhatCheckCallsAnError:
    def test_generate_refuses_an_unknown_name_in_x(self, tmp_path):
        # GIVEN: `check` reports "x is not a number" as an error
        cfg_root = copy_test_config(tmp_path)
        write_page(cfg_root, '{"page": 9, "id": 1, "obj": "btn", "x": "{{ nope }}"}\n')
        manager = _manager(cfg_root, tmp_path / "output")
        (device,) = manager.analyze()

        # WHEN
        with pytest.raises(Exception) as error:
            manager.process(device)

        # THEN
        assert "p9b1: x is not a number: {{ nope }}" in str(error.value)

    def test_an_unknown_name_in_a_text_is_still_uploaded_as_written(self, tmp_path):
        # GIVEN: a warning of `check`
        cfg_root = copy_test_config(tmp_path)
        write_page(cfg_root, '{"page": 9, "id": 1, "obj": "label", "text": "{{ nope }}"}\n')
        manager = _manager(cfg_root, tmp_path / "output")
        (device,) = manager.analyze()

        # WHEN
        manager.process(device)

        # THEN
        output = tmp_path / "output" / "test_device" / "editor.jsonl"
        assert json.loads(output.read_text()) == {"page": 9, "id": 1, "obj": "label", "text": "{{ nope }}"}


class TestTheme:
    def test_percentages_and_numbers_of_the_theme_are_converted_like_those_of_objects(self, tmp_path):
        # GIVEN
        cfg_root = copy_test_config(tmp_path, {"theme.yaml": 'theme:\n  obj:\n    btn:\n      w: "50%"\n      radius: "8"\n'})
        write_page(cfg_root, '{"page": 9, "id": 1, "obj": "btn"}\n')
        manager = _manager(cfg_root, tmp_path / "output")
        (device,) = manager.analyze()

        # WHEN
        manager.process(device)

        # THEN: the screen of the test device is rotated, 480 wide
        output = tmp_path / "output" / "test_device" / "editor.jsonl"
        assert json.loads(output.read_text()) == {"page": 9, "id": 1, "obj": "btn", "w": 240, "radius": 8}
