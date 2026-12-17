from pathlib import Path

import pytest
from click.testing import CliRunner

from openhasp_config_manager.cli import cli
from tests.helpers import copy_test_config


@pytest.fixture
def cfg_root(tmp_path) -> Path:
    return copy_test_config(
        tmp_path, {"computed.vars.yaml": 'margin: 4\ncard:\n  w: "{{ device.screen.width - margin * 2 }}"\n'}
    )


class TestVars:
    def test_prints_the_computed_values_with_the_device_of_the_path(self, cfg_root):
        # WHEN
        result = CliRunner().invoke(cli, ["vars", "-c", str(cfg_root), "-p", "devices/test_device/home"])

        # THEN: the screen of the test device is rotated, 480 wide
        assert result.exit_code == 0, result.output
        assert "card.w: 472\n" in result.output
        assert "margin: 4\n" in result.output
        assert not any(line.startswith("device") for line in result.output.splitlines())

    def test_a_path_outside_of_the_devices_has_no_device(self, cfg_root):
        # WHEN
        result = CliRunner().invoke(cli, ["vars", "-c", str(cfg_root), "-p", "common"])

        # THEN: the variables that need it are printed as they are written
        assert result.exit_code == 0, result.output
        assert "card.w: {{ device.screen.width - margin * 2 }}\n" in result.output
        assert "margin: 4\n" in result.output

    def test_a_path_outside_of_the_devices_with_a_device(self, cfg_root):
        # GIVEN: a variable of the device folder replaces the global one, like it does for the files of the common folder
        (cfg_root / "devices/test_device/margin.vars.yaml").write_text("margin: 10\n")

        # WHEN
        result = CliRunner().invoke(cli, ["vars", "-c", str(cfg_root), "-p", "common", "-d", "test_device"])

        # THEN
        assert result.exit_code == 0, result.output
        assert "card.w: 460\n" in result.output

    def test_the_common_folder_wins_over_the_root_with_a_device(self, cfg_root):
        # GIVEN
        (cfg_root / "common/margin.vars.yaml").write_text("margin: 6\n")

        # WHEN
        result = CliRunner().invoke(cli, ["vars", "-c", str(cfg_root), "-p", "common", "-d", "test_device"])

        # THEN: like for the files of the common folder on that device
        assert result.exit_code == 0, result.output
        assert "margin: 6\n" in result.output

    def test_the_defaults_of_a_part_that_use_its_parameters(self, cfg_root):
        # GIVEN: a default of a part uses `y`, a parameter of its instances
        (cfg_root / "common/parts/tile").mkdir(parents=True)
        (cfg_root / "common/parts/tile/tile.yaml").write_text(
            'tile:\n  value_y: "{{ y + 22 }}"\n  h: 40\n  w: "{{ margin * 2 }}"\n'
        )

        # WHEN
        result = CliRunner().invoke(cli, ["vars", "-c", str(cfg_root), "-p", "common/parts/tile"])

        # THEN: those are printed as written, the others computed
        assert result.exit_code == 0, result.output
        assert "tile.value_y: {{ y + 22 }}\n" in result.output
        assert "tile.h: 40\n" in result.output
        assert "tile.w: 8\n" in result.output
        assert "the variables that use y, which are no variables here" in result.output
        assert "ERROR" not in result.output

    def test_an_unknown_name_below_a_variable_is_still_an_error(self, cfg_root):
        # GIVEN
        (cfg_root / "common/typo.vars.yaml").write_text('width: "{{ card.nope }}"\ncard:\n  w: 1\n')

        # WHEN
        result = CliRunner().invoke(cli, ["vars", "-c", str(cfg_root), "-p", "common"])

        # THEN
        assert "Unknown variable 'card.nope'" in result.output

    def test_an_unknown_device(self, cfg_root):
        # WHEN
        result = CliRunner().invoke(cli, ["vars", "-c", str(cfg_root), "-p", "common", "-d", "nope"])

        # THEN
        assert "Unknown device: nope" in result.output
