"""
The Devices view (`app.devices`): a row per device with its plate, a click opens it, its context menu, and the problems of
a deployment that failed. Ported from `tests/gui/plates_test.py` (`TestDevicesPanel`) and `tests/gui/deploy_problems_test.py`.
"""

from pathlib import Path

import pytest

from openhasp_config_manager.gui.domain.tokens import ThemeMode
from openhasp_config_manager.gui.quick.window.dialogs import CANCEL
from tests.gui.helpers import wait_until
from tests.gui.quick.devices.conftest import OTHER_DEVICE, shot
from tests.gui.quick.shared.helpers import open_device
from tests.helpers import DEVICE_DIR, TEST_DEVICE


def _rows(app):
    return {key: values for key, values in app.devices.rows.rows}


class TestRows:
    def test_a_row_per_device_with_its_plate(self, app, broker, sent):
        # GIVEN: the other device is open with Live preview, the test device is closed
        open_device(app, OTHER_DEVICE)
        broker.client(OTHER_DEVICE).listeners[0](False, ConnectionRefusedError("refused"))

        # WHEN
        app.devices.setLive(OTHER_DEVICE, True)
        app.plates.get(OTHER_DEVICE).page_out_of_sync(4)

        # THEN
        wait_until(lambda: "refused" in _rows(app)[OTHER_DEVICE]["problems"])
        wait_until(lambda: "Sending" not in _rows(app)[OTHER_DEVICE]["connection"])
        rows = _rows(app)
        assert list(rows) == [OTHER_DEVICE, TEST_DEVICE]
        other = rows[OTHER_DEVICE]
        assert other["open"] and other["active"] and other["live"]
        assert other["connection"] == "Broker unreachable"
        assert other["tone"] == "bad"
        assert other["problems"].endswith("Out of sync: page 4")
        closed = rows[TEST_DEVICE]
        assert (closed["open"], closed["connection"], closed["tone"], closed["live"]) == (False, "Not open", "neutral", False)

    def test_the_list_says_why_it_is_empty(self, make_app, tmp_path):
        from tests.helpers import copy_test_config

        root = copy_test_config(tmp_path)
        for path in sorted((root / "devices").rglob("*"), reverse=True):
            path.unlink() if path.is_file() else path.rmdir()

        app = make_app(root)

        assert app.devices.rows.count == 0
        assert app.devices.message == "No devices found."


class TestMenu:
    def test_entries_follow_the_device(self, app):
        # GIVEN
        open_device(app, OTHER_DEVICE)
        open_device(app, TEST_DEVICE)

        # THEN: an open device in the background can be shown, closed, deployed, ...
        menu = app.devices.menu(OTHER_DEVICE)
        assert (menu["open"]["text"], menu["open"]["enabled"]) == ("Show", True)
        assert all(menu[action]["enabled"] for action in ["close", "live", "deploy", "restore_plate", "reboot", "config"])

        # WHEN: it is closed through its menu
        app.devices.act(OTHER_DEVICE, "close")

        # THEN
        assert app.tabs.find(OTHER_DEVICE) is None
        assert not _rows(app)[OTHER_DEVICE]["open"]
        menu = app.devices.menu(OTHER_DEVICE)
        assert (menu["open"]["text"], menu["open"]["enabled"]) == ("Open", True)
        assert not any(menu[action]["enabled"] for action in ["close", "live", "deploy", "restore_plate", "reboot"])
        # the device of the active tab can't be shown again
        assert not app.devices.menu(TEST_DEVICE)["open"]["enabled"]

    def test_open_config_json_and_reboot(self, app, plate, monkeypatch):
        # GIVEN
        revealed = []
        monkeypatch.setattr(app.shell, "reveal", lambda path, line: revealed.append((Path(path), line)))
        open_device(app, OTHER_DEVICE)
        app.asker.answers = ["reboot"]

        # WHEN
        app.devices.act(OTHER_DEVICE, "config")
        app.devices.act(OTHER_DEVICE, "reboot")

        # THEN
        [(path, line)] = revealed
        assert (path.name, path.parent.name, line) == ("config.json", OTHER_DEVICE, 1)
        assert app.asker.titles == ["Reboot device"]
        wait_until(lambda: plate.commands() == [(OTHER_DEVICE, "reboot")])

    def test_reboot_asks_first(self, app, plate):
        open_device(app, OTHER_DEVICE)
        app.asker.answer = CANCEL

        app.devices.act(OTHER_DEVICE, "reboot")

        assert app.asker.titles == ["Reboot device"]
        assert plate.commands() == []

    def test_live_preview_from_the_menu(self, app, sent):
        # GIVEN
        open_device(app, OTHER_DEVICE)

        # WHEN
        app.devices.act(OTHER_DEVICE, "live")

        # THEN
        assert app.plates.is_live(OTHER_DEVICE)
        assert app.devices.menu(OTHER_DEVICE)["live"]["checked"]

        # WHEN
        app.devices.act(OTHER_DEVICE, "live")

        # THEN
        assert not app.plates.is_live(OTHER_DEVICE)


class TestDeployProblems:
    def test_new_problems_open_the_view_at_once(self, app):
        """The part follows `draftActions` from its start, not one turn of the event loop later."""
        from openhasp_config_manager.check import Issue, Severity

        # GIVEN
        app.toolWindows.close("devices_dock")
        shown = []
        app.devices.problemsShown.connect(lambda: shown.append(True))

        # WHEN: no event is processed in between
        app.draftActions.show_deploy_problems(TEST_DEVICE, [Issue(Severity.ERROR, "broken")])

        # THEN
        assert shown == [True]
        assert app.toolWindows.isOpen("devices_dock")

    @pytest.fixture
    def uploads(self, monkeypatch):
        """No upload can happen."""
        uploads = []
        monkeypatch.setattr(
            "openhasp_config_manager.deployment.ConfigUploader.upload_changes", lambda *args, **kwargs: uploads.append(args)
        )
        return uploads

    @pytest.mark.parametrize("mode", [ThemeMode.DARK, ThemeMode.LIGHT])
    def test_a_failed_deployment_shows_its_problems_and_opens_their_files(self, ui, uploads, monkeypatch, cfg_root, mode):
        # GIVEN: the test device is open in the background; then a variable that nothing defines is written
        window = ui(mode=mode)
        app = window.app
        app.devices.open(TEST_DEVICE)
        app.devices.open(OTHER_DEVICE)
        (cfg_root / DEVICE_DIR / "vars.yaml").write_text('page_index: "{{ pages.room.index }}"\n')
        app.toolWindows.close("devices_dock")
        revealed = []
        monkeypatch.setattr(app.shell, "reveal", lambda path, line: revealed.append((Path(path), line)))

        # WHEN: deployed from the context menu of the device
        app.devices.act(TEST_DEVICE, "deploy")

        # THEN: nothing is uploaded, the Devices view opens with the problems
        window.wait_until(lambda: app.draftActions.deployProblems.count > 0)
        assert uploads == []
        window.wait_until(lambda: window.shows("deployProblems"))
        assert app.toolWindows.isOpen("devices_dock")
        assert window.text("deployProblemsTitle") == f"Can't deploy {TEST_DEVICE}"
        assert window.text("deployProblemLocation_0") == f"{DEVICE_DIR}/vars.yaml:1"
        # the message can be selected and copied, as in the dialog of the widget window
        assert window.item("deployProblem_0").property("selectByMouse") is True
        window.settle()
        window.grab(shot(f"deploy_problems_{mode}.png"))

        # WHEN: its location is clicked
        window.click("deployProblemLocation_0")

        # THEN: the file opens at the line
        assert revealed == [((cfg_root / DEVICE_DIR / "vars.yaml").resolve(), 1)]

        # WHEN: closed
        window.click("deployProblemsClose")

        # THEN
        assert app.draftActions.deployProblemsDevice == ""
        window.wait_until(lambda: not window.shows("deployProblems"))


class TestView:
    def test_a_click_opens_or_focuses_the_tab_of_the_device(self, ui):
        # GIVEN
        window = ui()
        app = window.app
        assert not window.item("deviceConnection_" + OTHER_DEVICE).isVisible()

        # WHEN
        window.click("device_" + OTHER_DEVICE)

        # THEN: its tab opens, and its plate is shown
        assert app.tabs.active.name == OTHER_DEVICE
        window.wait_until(lambda: window.item("deviceConnection_" + OTHER_DEVICE).isVisible())

        # WHEN: the other one is opened, then the first one clicked again
        window.click("device_" + TEST_DEVICE)
        window.click("device_" + OTHER_DEVICE)

        # THEN: its tab is focused, not opened again
        assert app.tabs.active.name == OTHER_DEVICE
        assert len(app.tabs.tabs) == 2

    def test_the_context_menu_closes_a_device(self, ui):
        from PyQt6.QtCore import Qt

        # GIVEN
        window = ui()
        app = window.app
        app.devices.open(OTHER_DEVICE)
        app.devices.open(TEST_DEVICE)
        window.settle()

        # WHEN: the menu of the other device opens by the keyboard, and Close is chosen
        window.focus("device_" + OTHER_DEVICE)
        window.key(Qt.Key.Key_Menu)
        window.wait_until(lambda: window.shows("deviceMenu_close"))
        window.click("deviceMenu_close")

        # THEN
        assert app.tabs.find(OTHER_DEVICE) is None
        window.wait_until(lambda: not window.item("deviceConnection_" + OTHER_DEVICE).isVisible())

    @pytest.mark.parametrize("mode", [ThemeMode.DARK, ThemeMode.LIGHT])
    def test_screenshot(self, ui, broker, mode, cfg_root):
        """Mixed states: one plate online with Live preview, one unreachable and out of sync, a context menu open."""
        from tests.gui.quick.devices.conftest import online

        (cfg_root / "devices" / "third_device").mkdir()
        (cfg_root / "devices" / "third_device" / "config.json").write_text((cfg_root / DEVICE_DIR / "config.json").read_text())
        window = ui(mode=mode)
        app = window.app
        app.devices.open(TEST_DEVICE)
        app.devices.open(OTHER_DEVICE)
        online(app, TEST_DEVICE)
        app.devices.setLive(TEST_DEVICE, True)
        broker.client(OTHER_DEVICE).listeners[0](False, ConnectionRefusedError("refused"))
        app.plates.get(OTHER_DEVICE).page_out_of_sync(2)
        window.wait_until(lambda: window.item("deviceProblems_" + OTHER_DEVICE).isVisible())
        window.settle()
        assert not window.grab(shot(f"devices_{mode}.png")).isNull()
        window.item("partScope_devices").openMenu(OTHER_DEVICE, window.item("device_" + OTHER_DEVICE), 40, 20)
        window.wait_until(lambda: window.shows("deviceMenu_close"))
        image = window.grab(shot(f"devices_menu_{mode}.png"))
        assert not image.isNull()
