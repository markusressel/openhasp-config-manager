"""
The Logs view in the window: what `tests/gui/log_view_test.py` (`TestLogView`) checked of the widget `LogView` and
`tests/gui/quick/devices/logs_test.py` doesn't: the color of an error, the note while the plate sends no colors, the
state of a lost connection, and following the log again by scrolling back to its end.
"""

import pytest
from PyQt6.QtGui import QColor

from openhasp_config_manager.gui.domain.log_history import LogLinkState
from openhasp_config_manager.gui.quick.devices.logs import VIEW
from openhasp_config_manager.gui.quick.engine import theme_of
from tests.gui.quick.devices.logs_test import ERROR, PLAIN, _receive
from tests.helpers import TEST_DEVICE

pytestmark = pytest.mark.usefixtures("no_telnet")


@pytest.fixture
def window(ui):
    """The window with the Logs view of the test device open."""
    window = ui()
    window.app.devices.open(TEST_DEVICE)
    window.app.toolWindows.open(VIEW)
    window.settle()
    return window


def _colors(window) -> dict:
    return {item.property("text"): item.property("color") for item in window.items("logMessage")}


def test_the_level_gives_the_message_its_color(window):
    # WHEN: an error (guessed from its words, the plate sends no colors) and a plain line
    _receive(window.app, TEST_DEVICE, ERROR, PLAIN)

    # THEN
    window.wait_until(lambda: "Hello" in _colors(window))
    theme = theme_of(window.engine).colors
    assert _colors(window)["Failed to open"] == QColor(theme["error"])
    assert _colors(window)["Hello"] != QColor(theme["error"])


def test_the_note_for_missing_colors_asks_to_enable_them(window):
    app = window.app
    stream = app.logs.log_of(TEST_DEVICE).stream
    assert not window.shows("logColorsMissing")

    # WHEN: the plate sends no colors
    stream.colors_missing = True
    stream.colorsMissingChanged.emit(True)

    # THEN: the note shows, its button asks to turn them on
    window.wait_until(lambda: window.shows("logColorsMissing"))
    window.click("enableLogColors")
    assert app.asker.titles == ["Enable colors in the log?"]

    # WHEN: it sends them
    stream.colors_missing = False
    stream.colorsMissingChanged.emit(False)

    # THEN
    window.wait_until(lambda: not window.shows("logColorsMissing"))


def test_a_lost_connection_shows_why_as_an_error(window):
    # WHEN
    window.app.logs.log_of(TEST_DEVICE).stream.stateChanged.emit(LogLinkState.RECONNECTING, "reset")

    # THEN
    pill = window.item("logLink")
    assert pill.property("text") == "Reconnecting…"
    assert pill.property("tone") == "bad"
    assert "reset" in window.app.logs.link["text"]


def test_scrolling_back_to_the_end_by_hand_follows_again(window):
    # GIVEN: a long log, scrolled up by the user
    app = window.app
    _receive(app, TEST_DEVICE, *[f"[{i:4}.000] HASP: line {i}" for i in range(200)])
    window.settle()
    lines = window.item("logLines")
    window.wait_until(lambda: lines.property("atYEnd"))
    lines.flick(0, 4000)
    window.wait_until(lambda: not app.logs.isFollowing)
    lines.cancelFlick()
    window.wait_until(lambda: not lines.property("moving"))
    window.wait_until(lambda: window.shows("logFollow"))

    # WHEN: scrolled back down to the end by hand
    lines.flick(0, -40000)
    window.wait_until(lambda: lines.property("atYEnd") and not lines.property("moving"), timeout=5000)

    # THEN: it follows again, without the button
    window.wait_until(lambda: app.logs.isFollowing)
    window.wait_until(lambda: not window.shows("logFollow"))

    # WHEN: new lines arrive
    _receive(app, TEST_DEVICE, "[ 999.000] HASP: more")
    window.settle()

    # THEN: the newest is in view
    window.wait_until(lambda: lines.property("atYEnd"))
    assert lines.indexAt(1, lines.property("contentY") + lines.property("height") - 1) == 200
