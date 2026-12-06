"""
The Logs view (`app.logs`): a log per open device, streaming only while the view is open, filtered, cleared, followed, and
the colors of the levels turned on at the plate. Ported from `tests/gui/log_view_test.py` (`TestLogView`),
`tests/gui/device_tabs_test.py` (`TestDeviceLogs`) and `tests/gui/main_window_test.py` (`TestLogsPanel`,
`TestEnableLogColors`); the stream itself is `LogStreamController` (`tests/gui/log_view_test.py`).
"""

import pytest

from openhasp_config_manager.gui.domain.log_history import LogLinkState
from openhasp_config_manager.gui.domain.tokens import ThemeMode
from openhasp_config_manager.gui.quick.devices.log_lines import LogLines, line_values
from openhasp_config_manager.gui.quick.devices.logs import BOTH, PLATE_ONLY, VIEW
from openhasp_config_manager.openhasp_client.logs import parse_log_line
from tests.gui.helpers import wait_until
from tests.gui.quick.devices.conftest import OTHER_DEVICE, shot
from tests.gui.quick.shared.helpers import open_device
from tests.helpers import TEST_DEVICE

ERROR = "[   1.000][1/2  3][4/5  6] FILE: Failed to open"
PLAIN = "[   2.000][1/2  3][4/5  6] HASP: Hello"


def _receive(app, name: str, *lines: str):
    app.logs.log_of(name).stream.entriesReceived.emit([parse_log_line(line) for line in lines])


class TestLines:
    def test_a_line_in_its_parts(self):
        assert line_values(parse_log_line(ERROR)) == {
            "prefix": "[   1.000][1/2  3][4/5  6]",
            "tag": " FILE: ",
            "message": "Failed to open",
            "level": "error",
        }

    def test_the_oldest_lines_go(self, qapp):
        lines = LogLines(capacity=3)
        lines.append(parse_log_line(f"[{i:4}.000] HASP: line {i}") for i in range(2))
        lines.append(parse_log_line(f"[{i:4}.000] HASP: line {i}") for i in range(2, 5))

        assert lines.count == 3
        assert [text.split(": ")[1] for text in lines.texts()] == ["line 2", "line 3", "line 4"]


class TestSelection:
    @pytest.fixture
    def lines(self, qapp):
        lines = LogLines(capacity=5)
        lines.append(parse_log_line(f"[{i:4}.000] HASP: line {i}") for i in range(5))
        return lines

    @staticmethod
    def _selected(lines):
        from openhasp_config_manager.gui.quick.devices.log_lines import SELECTED

        return [row for row in range(lines.count) if lines.data(lines.index(row), SELECTED)]

    def test_click_shift_click_and_arrows(self, lines):
        # WHEN: a click, then Shift+click further down
        lines.select(1)
        lines.select(3, True)

        # THEN: the lines in between, as plain text in the widget's format
        assert self._selected(lines) == [1, 2, 3]
        assert lines.selected_text() == "[   1.000] HASP: line 1\n[   2.000] HASP: line 2\n[   3.000] HASP: line 3"

        # WHEN: Shift+Up shrinks it towards the anchor, Up moves a single line
        lines.move_selection(-1, True, 0)
        assert self._selected(lines) == [1, 2]
        lines.move_selection(-1, False, 0)
        assert self._selected(lines) == [1]

        # WHEN: an arrow without a selection starts at the given row
        lines.clear_selection()
        lines.move_selection(-1, True, 4)
        assert self._selected(lines) == [4] and lines.hasSelection

    def test_stays_on_its_lines_while_the_oldest_go(self, lines):
        # GIVEN
        lines.select(2)
        lines.select(4, True)

        # WHEN: two new lines push two old ones out
        lines.append(parse_log_line(f"[{i:4}.000] HASP: line {i}") for i in (5, 6))

        # THEN: the same lines, now at rows 0..2
        assert self._selected(lines) == [0, 1, 2]
        assert lines.selected_text().endswith("line 4")

        # WHEN: they are gone too
        lines.append(parse_log_line(f"[{i:4}.000] HASP: line {i}") for i in range(7, 12))

        # THEN
        assert not lines.hasSelection and lines.selected_text() == ""

    def test_a_filter_or_clear_ends_it(self, lines):
        lines.select(0)

        lines.clear()

        assert not lines.hasSelection


@pytest.mark.usefixtures("no_telnet")
class TestLogs:
    @pytest.fixture
    def logs(self, app):
        open_device(app, TEST_DEVICE)
        return app.logs

    def test_not_connected_until_the_view_opens(self, app, logs):
        # THEN
        assert not app.toolWindows.isOpen(VIEW)
        assert logs.link["label"] == "Not connected"
        assert logs.log_of(TEST_DEVICE).stream.state == LogLinkState.INACTIVE

        # WHEN
        app.toolWindows.open(VIEW)

        # THEN
        assert logs.link == {"label": "Connected", "text": "Connected", "tone": "good"}

        # WHEN
        app.toolWindows.close(VIEW)

        # THEN
        assert logs.log_of(TEST_DEVICE).stream.state == LogLinkState.INACTIVE

    def test_every_open_device_streams_while_the_view_is_open(self, app, logs):
        # GIVEN
        open_device(app, OTHER_DEVICE)

        # WHEN
        app.toolWindows.open(VIEW)

        # THEN: the empty log without a tab, and one per tab
        assert len(logs.logs) == 3
        assert all(log.stream._active for log in logs.logs)

        # WHEN: another view of its place opens, it closes
        app.toolWindows.open("jsonl_dock")
        app.toolWindows.move(VIEW, "bottom_left", -1)
        app.toolWindows.open("jsonl_dock")

        # THEN
        assert not app.toolWindows.isOpen(VIEW)
        assert not any(log.stream._active for log in logs.logs)

    def test_the_log_of_a_device_survives_a_tab_switch_and_goes_with_its_tab(self, app, logs):
        # GIVEN
        _receive(app, TEST_DEVICE, PLAIN)
        open_device(app, OTHER_DEVICE)

        # THEN
        assert logs.lines.texts() == []

        # WHEN
        app.tabs.activate(app.tabs.find(TEST_DEVICE).id)

        # THEN
        assert logs.lines.texts() == [PLAIN]

        # WHEN: its tab closes, and the device is opened again
        lines = logs.lines
        app.tabs.close_device(TEST_DEVICE)
        open_device(app, TEST_DEVICE)

        # THEN: a new, empty log
        assert logs.lines is not lines
        assert logs.lines.texts() == []

    def test_the_filter_hides_other_lines_and_brings_them_back(self, app, logs):
        # GIVEN
        _receive(app, TEST_DEVICE, ERROR, PLAIN)

        # WHEN
        logs.setFilter("hello")

        # THEN
        assert logs.lines.texts() == [PLAIN]

        # WHEN: lines arrive while filtering
        _receive(app, TEST_DEVICE, "[   3.000] HASP: no match", "[   4.000] HASP: Hello again")

        # THEN
        assert logs.lines.texts() == [PLAIN, "[   4.000] HASP: Hello again"]

        # WHEN: the filter is also applied to the log of another tab
        open_device(app, OTHER_DEVICE)
        _receive(app, OTHER_DEVICE, ERROR)
        assert logs.lines.texts() == []
        logs.setFilter("")

        # THEN
        assert logs.lines.texts() == [ERROR]
        app.tabs.activate(app.tabs.find(TEST_DEVICE).id)
        assert len(logs.lines.texts()) == 4

    def test_clear_and_follow_are_commands_of_the_header(self, app, logs):
        # GIVEN
        _receive(app, TEST_DEVICE, PLAIN)

        # WHEN
        app.commands.trigger("logs.clear")
        _receive(app, TEST_DEVICE, ERROR)

        # THEN
        assert logs.lines.texts() == [ERROR]

        # WHEN: scrolled up, then Follow
        logs.scrolled(False)

        # THEN
        assert app.commands.checkedMap["logs.follow"] is False

        # WHEN
        app.commands.trigger("logs.follow")

        # THEN
        assert logs.isFollowing and app.commands.checkedMap["logs.follow"] is True

    def test_tells_when_the_plate_sends_no_colors(self, app, logs):
        # WHEN
        logs.log_of(TEST_DEVICE).stream.colorsMissingChanged.emit(True)
        logs.log_of(TEST_DEVICE).stream.colors_missing = True

        # THEN
        assert logs.colorsMissing


class TestEnableColors:
    @pytest.fixture
    def setup(self, app, monkeypatch):
        """The test device open, the colors off in its config.json; :return: (app, the path, what the plate got)"""
        from openhasp_config_manager.gui.qtcore.log_stream import LogStreamController

        tab = open_device(app, TEST_DEVICE)
        calls = []

        class Client:
            async def set_ansi_colors(self, enabled):
                calls.append(enabled)

        monkeypatch.setattr(LogStreamController, "_restart", lambda self: None)
        app.logs.log_of(TEST_DEVICE).stream._client_factory = lambda device: Client()
        path = tab.device.path / "config.json"
        path.write_text(path.read_text().replace('"ansi": 1', '"ansi": 0'))
        return app, path, calls

    def test_enables_the_colors_at_the_plate_and_in_config_json(self, setup):
        # GIVEN
        app, path, calls = setup
        written = []
        app.config.written.connect(written.append)
        app.asker.answers = [BOTH]

        # WHEN
        app.logs.enableColors()

        # THEN
        assert app.asker.titles == ["Enable colors in the log?"]
        wait_until(lambda: calls == [True])
        assert '"ansi": 1' in path.read_text()

    def test_enables_the_colors_at_the_plate_only(self, setup):
        # GIVEN
        app, path, calls = setup
        before = path.read_text()
        app.asker.answers = [PLATE_ONLY]

        # WHEN
        app.logs.enableColors()

        # THEN
        wait_until(lambda: calls == [True])
        assert path.read_text() == before

    def test_a_config_without_the_setting_is_reported_and_nothing_is_sent(self, setup):
        # GIVEN
        app, path, calls = setup
        path.write_text('{"debug": {"baud": 1}}')
        failures = []
        app.status.failed.connect(lambda description, error: failures.append(description))

        # WHEN
        app.logs.enable_colors(update_config=True)

        # THEN
        assert failures == ["Updating config.json of test_device"]
        assert calls == []


@pytest.mark.usefixtures("no_telnet")
class TestView:
    def test_follows_the_newest_line_but_not_after_scrolling_up(self, ui):
        # GIVEN
        window = ui()
        app = window.app
        app.devices.open(TEST_DEVICE)
        app.toolWindows.open(VIEW)
        _receive(app, TEST_DEVICE, *[f"[{i:4}.000] HASP: line {i}" for i in range(200)])
        window.settle()
        lines = window.item("logLines")

        # THEN: at the end
        window.wait_until(lambda: lines.property("atYEnd"))
        assert not window.shows("logFollow")

        # WHEN: scrolled up by the user
        lines.flick(0, 4000)
        window.wait_until(lambda: not app.logs.isFollowing)
        # and stopped (a flick runs out in about 1.7 s, too close to the timeout of a wait)
        lines.cancelFlick()
        window.wait_until(lambda: not lines.property("moving"))
        _receive(app, TEST_DEVICE, "[ 999.000] HASP: more")
        window.settle()

        # THEN: the view stays, and a button follows it again
        assert not lines.property("atYEnd")
        assert window.shows("logFollow")

        # WHEN
        window.click("logFollow")

        # THEN
        window.wait_until(lambda: lines.property("atYEnd"))
        assert app.logs.isFollowing

    def test_follows_a_full_log(self, ui):
        """At capacity the oldest lines go as many as come: the count stays, the view still goes to the newest."""
        from PyQt6.QtCore import QCoreApplication

        # GIVEN: a full log
        window = ui()
        app = window.app
        app.devices.open(TEST_DEVICE)
        app.toolWindows.open(VIEW)
        app.logs.log_of(TEST_DEVICE).lines.capacity = 20
        _receive(app, TEST_DEVICE, *[f"[{i:4}.000] HASP: line {i}" for i in range(20)])
        window.settle()
        lines = window.item("logLines")

        # WHEN: lines stream in one by one, as the plate sends them
        for i in range(20, 60):
            _receive(app, TEST_DEVICE, f"[{i:4}.000] HASP: line {i}")
            QCoreApplication.processEvents()
        window.settle()

        # THEN: the newest line is in view
        bottom = lines.property("contentY") + lines.property("height") - 1
        assert lines.indexAt(1, bottom) == 19
        assert lines.property("atYEnd")

    def test_select_and_copy_lines(self, ui):
        from PyQt6.QtCore import QPointF, Qt
        from PyQt6.QtGui import QGuiApplication
        from PyQt6.QtTest import QTest

        # GIVEN
        window = ui()
        app = window.app
        app.devices.open(TEST_DEVICE)
        app.toolWindows.open(VIEW)
        texts = [f"[{i:4}.000] HASP: line {i}" for i in range(5)]
        _receive(app, TEST_DEVICE, *texts)
        window.settle()
        lines = window.item("logLines")
        clipboard = QGuiApplication.clipboard()
        clipboard.clear()

        def row_point(row: int) -> QPointF:
            return QPointF(10, lines.itemAtIndex(row).y() - lines.property("contentY") + 2)

        # WHEN: a click on a line, Shift+click on another
        window.click(lines, at=row_point(1))
        window.grab()
        QTest.mouseClick(window.window, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.ShiftModifier,
                         lines.mapToScene(row_point(3)).toPoint())
        window.settle()

        # THEN: Edit > Copy is there for them, Ctrl+C copies them
        assert app.commands.enabledMap["copy"]
        window.key(Qt.Key.Key_C, Qt.KeyboardModifier.ControlModifier)
        assert clipboard.text() == "\n".join(texts[1:4])

        # WHEN: Shift+Down, then Ctrl+C
        window.key(Qt.Key.Key_Down, Qt.KeyboardModifier.ShiftModifier)
        window.key(Qt.Key.Key_C, Qt.KeyboardModifier.ControlModifier)

        # THEN
        assert clipboard.text() == "\n".join(texts[1:5])

        # WHEN: the context menu by the keyboard, Copy all
        window.key(Qt.Key.Key_Menu)
        window.wait_until(lambda: window.shows("logMenu_copyAll"))
        window.click("logMenu_copyAll")

        # THEN: every line, and the keyboard is back in the lines
        assert clipboard.text() == "\n".join(texts)
        window.wait_until(lambda: lines.hasActiveFocus())

        # WHEN: Escape
        window.key(Qt.Key.Key_Escape)

        # THEN: nothing to copy
        assert not app.commands.enabledMap["copy"]

    def test_a_click_selects_the_line_under_it_in_a_scrolled_log(self, ui):
        """The click handler lives in the content of the list, whose position moves with the scrolling (a bug: clicks
        selected a line further down, or none, once the log was scrolled)."""
        from PyQt6.QtCore import QPointF

        # GIVEN: a log scrolled to its end
        window = ui()
        app = window.app
        app.devices.open(TEST_DEVICE)
        app.toolWindows.open(VIEW)
        texts = [f"[{i:4}.000] HASP: line {i}" for i in range(200)]
        _receive(app, TEST_DEVICE, *texts)
        window.settle()
        lines = window.item("logLines")
        window.wait_until(lambda: lines.property("atYEnd"))
        window.grab()

        # WHEN: a click on the last line in view
        row = lines.indexAt(1, lines.property("contentY") + lines.property("height") - 1)
        window.click(lines, at=QPointF(10, lines.itemAtIndex(row).y() - lines.property("contentY") + 2))

        # THEN: that line
        assert app.logs.lines.selected_text() == texts[row]

    @pytest.mark.parametrize("mode", [ThemeMode.DARK, ThemeMode.LIGHT])
    def test_screenshot(self, ui, mode):
        from PyQt6.QtGui import QColor

        from openhasp_config_manager.gui.quick.engine import theme_of

        window = ui(mode=mode)
        app = window.app
        app.devices.open(TEST_DEVICE)
        app.toolWindows.open(VIEW)
        # the whole bottom: the lines have room next to their time and tag
        app.toolWindows.close("jsonl_dock")
        _receive(
            app,
            TEST_DEVICE,
            "\x1b[97m[   1.000][1/2  3][4/5  6]\x1b[97m HASP: Starting",
            "\x1b[91m[   1.100][1/2  3][4/5  6]\x1b[91m FILE: Failed to open /pages.jsonl",
            "\x1b[93m[   1.200][1/2  3][4/5  6]\x1b[93m WIFI: Weak signal",
            "\x1b[94m[   1.300][1/2  3][4/5  6]\x1b[94m MQTT: Subscribed",
            "\x1b[92m[   1.400][1/2  3][4/5  6]\x1b[92m MQTT PUB: hasp/plate/state/page => 1",
            "\x1b[38;5;214m[   1.500][1/2  3][4/5  6]\x1b[38;5;214m MQTT RCV: hasp/plate/command/p1b1.text = Hi",
        )
        app.logs.log_of(TEST_DEVICE).stream.colors_missing = True
        app.logs.colorsMissingChanged.emit()
        window.wait_until(lambda: any(item.property("text") == "Subscribed" for item in window.items("logMessage")))
        colors = {item.property("text"): item.property("color") for item in window.items("logMessage")}
        theme = theme_of(window.engine).colors
        assert colors["Subscribed"] == QColor(theme["log_debug"]) and colors["Weak signal"] == QColor(theme["warning"])
        # two selected lines
        app.logs.lines.select(1)
        app.logs.lines.select(2, True)
        window.focus("logLines")
        assert not window.grab(shot(f"logs_{mode}.png")).isNull()
