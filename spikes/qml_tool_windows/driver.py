"""
Spike 3, offscreen: drives the tool windows with synthesized mouse and key events, checks them, measures a move and a
resize step, and saves screenshots (`shots/`).

    ../../.venv/bin/python driver.py            # checks and numbers, motion off (as in tests)
    ../../.venv/bin/python driver.py --motion   # the frames of an opening and closing side, motion on
"""

import os
import statistics
import sys
import tempfile
import time
from pathlib import Path

os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp(prefix="spike-tool-windows-")

from PyQt6.QtCore import QEvent, QObject, QPointF, Qt  # noqa: E402
from PyQt6.QtGui import QGuiApplication, QKeyEvent  # noqa: E402
from PyQt6.QtQuick import QQuickItem, QQuickWindow, QSGRendererInterface  # noqa: E402
from PyQt6.QtTest import QTest  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))

from backend import ToolWindows  # noqa: E402
from run import start  # noqa: E402

from openhasp_config_manager.gui.domain.tool_window_rails import Slot  # noqa: E402

SHOTS = Path(__file__).resolve().parent / "shots"
LEFT = Qt.MouseButton.LeftButton
RIGHT = Qt.MouseButton.RightButton
FRAME = 1 / 60


class Driver:
    def __init__(self, motion: bool):
        QQuickWindow.setGraphicsApi(QSGRendererInterface.GraphicsApi.Software)
        self.spike = start([sys.argv[0]], motion=motion)
        self.window = self.spike.window
        self.rails = self.spike.rails
        self.window.resize(1200, 800)
        self.render()

    # --- helpers ---

    def render(self):
        """Processes the events and draws a frame: grabWindow renders the scene (offscreen, software)."""
        QGuiApplication.processEvents()
        return self.window.grabWindow()

    def shot(self, name: str):
        SHOTS.mkdir(exist_ok=True)
        self.render().save(str(SHOTS / f"{name}.png"))

    def item(self, name: str) -> QQuickItem:
        found = self.window.findChild(QObject, name)
        if found is None:
            # items made by a Repeater have no QObject parent: search the tree of items
            found = self._find_item(self.window.contentItem(), name)
        assert found is not None, f"no item {name}"
        return found

    def find(self, matches, item=None):
        """The first visible item of the tree that `matches`."""
        item = item or self.window.contentItem()
        if item.isVisible() and matches(item):
            return item
        for child in item.childItems():
            found = self.find(matches, child)
            if found is not None:
                return found
        return None

    def _find_item(self, item: QQuickItem, name: str):
        if item.objectName() == name:
            return item
        for child in item.childItems():
            found = self._find_item(child, name)
            if found is not None:
                return found
        return None

    def center(self, name: str) -> QPointF:
        item = self.item(name)
        return item.mapToScene(QPointF(item.width() / 2, item.height() / 2))

    # QTest, not QMouseEvents of our own: those (without the state QTest keeps) let a DragHandler start on a plain click
    def click(self, at: QPointF, button=LEFT):
        QTest.mouseClick(self.window, button, Qt.KeyboardModifier.NoModifier, at.toPoint())
        self.render()

    def drag(self, start: QPointF, end: QPointF, steps: int = 12, halfway=None):
        """A drag with the left button, in steps; `halfway()` runs at its end, before the button is let go."""
        QTest.mousePress(self.window, LEFT, Qt.KeyboardModifier.NoModifier, start.toPoint())
        self.render()
        for i in range(1, steps + 1):
            QTest.mouseMove(self.window, (start + (end - start) * (i / steps)).toPoint())
            QGuiApplication.processEvents()
        if halfway is not None:
            halfway()
        QTest.mouseRelease(self.window, LEFT, Qt.KeyboardModifier.NoModifier, end.toPoint())
        self.render()

    def key(self, key: Qt.Key, text: str = "", modifiers=Qt.KeyboardModifier.NoModifier):
        target = self.window
        QGuiApplication.sendEvent(target, QKeyEvent(QEvent.Type.KeyPress, key, modifiers, text))
        QGuiApplication.sendEvent(target, QKeyEvent(QEvent.Type.KeyRelease, key, modifiers, text))
        self.render()

    def host_of_panel(self, name: str) -> str:
        """The objectName of the host a panel is in (its parent is the body of a host), "" while it is parked."""
        body = self.item(f"panel_{name}").parentItem()
        return "" if body.objectName() == "parking" else body.parentItem().objectName()

    @staticmethod
    def times(action, count: int):
        """Mean and longest time of `count` runs of `action(i)`, each until drawn, in ms."""
        times = []
        for i in range(count):
            start = time.perf_counter()
            action(i)
            times.append((time.perf_counter() - start) * 1000)
        return statistics.mean(times), max(times)


def checks_and_numbers():
    d = Driver(motion=False)
    rails, window = d.rails, d.window
    assert window.property("panelsBuilt") == 6
    assert d.host_of_panel("devices") == "host_left_top"
    d.shot("01_start")

    # state in the Devices panel: a counter and a text field
    for _ in range(3):
        d.click(d.center("counter_devices"))
    d.click(d.center("field_devices"))
    for char in "kept":
        d.key(Qt.Key(ord(char.upper())), char)
    assert d.item("panel_devices").property("count") == 3
    assert d.item("field_devices").property("text") == "kept"

    # open Logs and Live device with their buttons
    d.click(d.center("railButton_logs"))
    d.click(d.center("railButton_live_device"))
    assert rails.layout.open >= {"logs", "live_device"}
    assert d.item("railButton_logs").property("checked") is True
    d.shot("02_all_open")

    # a click on an open view's button closes it, one on another view of its place closes the open one
    d.click(d.center("railButton_logs"))
    assert "logs" not in rails.layout.open, rails.layout.open
    assert d.host_of_panel("logs") == "", d.host_of_panel("logs")
    d.click(d.center("railButton_logs"))

    # drag Devices from the left rail to the right rail, above Properties
    right_rail = d.item("rail_right")
    target = right_rail.mapToScene(QPointF(right_rail.width() / 2, 10))

    def halfway():
        # the picture comes from grabToImage, after a frame
        for _ in range(10):
            if d.item("dragGhost").property("visible"):
                break
            d.render()
        assert d.item("dragGhost").property("visible") is True
        assert d.item("dropMark_right").property("visible") is True
        assert d.item("dropPlace_right_top").property("visible") is True
        d.shot("03_dragging")

    start = time.perf_counter()
    d.drag(d.center("railButton_devices"), target, halfway=halfway)
    drag_ms = (time.perf_counter() - start) * 1000
    assert rails.layout.slot_of("devices") is Slot.RIGHT_TOP, rails.layout.slots
    assert rails.layout.views(Slot.RIGHT_TOP) == ["devices", "properties"], rails.layout.views(Slot.RIGHT_TOP)
    assert "devices" in rails.layout.open and "properties" not in rails.layout.open
    assert d.host_of_panel("devices") == "host_right_top"
    assert d.item("panel_devices").property("count") == 3
    assert d.item("field_devices").property("text") == "kept"
    assert window.property("panelsBuilt") == 6
    assert d.item("railButton_devices").property("checked") is True
    d.shot("04_moved_right")

    # the handle between the center and the right side: 80 px to the left
    side = d.item("side_right")
    before = rails.layout.sizes.get(Slot.RIGHT_TOP)
    edge = side.mapToScene(QPointF(-2, side.height() / 2))
    d.drag(edge, edge - QPointF(80, 0), steps=8)
    after = rails.layout.sizes[Slot.RIGHT_TOP]
    assert before is None and abs(after[0] - (360 + 80)) <= 2, (before, after)
    # and the one between the two places of the right side
    split_y = d.item("host_right_top").height() + 2
    split = side.mapToScene(QPointF(side.width() / 2, split_y))
    d.drag(split, split + QPointF(0, 120), steps=8)
    top, bottom = rails.layout.sizes[Slot.RIGHT_TOP], rails.layout.sizes[Slot.RIGHT_BOTTOM]
    assert top[1] > bottom[1], (top, bottom)
    d.shot("05_resized")

    # the context menu of Files: Move to > Bottom right
    d.click(d.center("railButton_files"), button=RIGHT)
    assert d.item("viewMenu").property("visible") is True
    # the item of the sub menu is made by the Menu, without an objectName
    move_item = d.find(lambda item: item.property("subMenu") is not None and item.property("text") == "Move to")
    d.click(move_item.mapToScene(QPointF(move_item.width() / 2, move_item.height() / 2)))
    d.shot("06_menu")
    d.click(d.center("moveTo_bottom_right"))
    assert rails.layout.slot_of("files") is Slot.BOTTOM_RIGHT
    assert d.host_of_panel("files") == "host_bottom_right"
    # the left rail has no buttons now, and stays for drops
    assert rails.layout.views(Slot.LEFT_TOP) == [] and rails.layout.views(Slot.LEFT_BOTTOM) == []
    assert d.item("rail_left").property("width") > 0
    d.shot("07_left_empty")

    # keyboard: focus a button, Space toggles it, the Menu key opens its menu
    button = d.item("railButton_code")
    button.forceActiveFocus(Qt.FocusReason.TabFocusReason)
    was_open = "code" in rails.layout.open
    d.key(Qt.Key.Key_Space, " ")
    assert ("code" in rails.layout.open) != was_open
    d.key(Qt.Key.Key_Menu)
    assert d.item("viewMenu").property("visible") is True
    d.key(Qt.Key.Key_Escape)
    d.key(Qt.Key.Key_Space, " ")

    # a drop on the bottom rail next to the right rail goes to the bottom rail (the right rail's catch zone is there too)
    bottom_rail = d.item("rail_bottom")
    d.drag(d.center("railButton_code"), bottom_rail.mapToScene(QPointF(bottom_rail.width() - 4, 14)))
    assert rails.layout.slot_of("code") is Slot.BOTTOM_RIGHT, rails.layout.slots
    assert rails.layout.views(Slot.BOTTOM_RIGHT)[-1] == "code"

    # remembered: a new backend reads the same arrangement from QSettings
    again = ToolWindows()
    assert again.layout.to_json() == rails.layout.to_json(), (again.layout.to_json(), rails.layout.to_json())

    # --- numbers (motion off) ---
    slots = [Slot.LEFT_TOP, Slot.BOTTOM_LEFT]
    move = Driver.times(lambda i: (rails.move("code", slots[i % 2].value, -1), d.render()), 40)
    toggle = Driver.times(lambda i: (rails.toggle("logs"), d.render()), 40)
    sizes = [(1200 - 20 * (i % 20), 800 - 10 * (i % 20)) for i in range(40)]
    resize = Driver.times(lambda i: (window.resize(*sizes[i]), d.render()), 40)
    window.resize(1200, 800)
    d.shot("08_end")
    assert not d.spike.warnings, d.spike.warnings
    print(
        f"move (rails.move to another side) mean {move[0]:.1f} ms max {move[1]:.1f} ms\n"
        f"open/close a view mean {toggle[0]:.1f} ms max {toggle[1]:.1f} ms\n"
        f"resize step mean {resize[0]:.1f} ms max {resize[1]:.1f} ms\n"
        f"the whole drag of a button (14 events, 12 moves, first frame after) {drag_ms:.0f} ms\n"
        "all checks passed"
    )


def animation_frames():
    """Closes and opens the left side with motion on, drawing frames until it stops: how long, how many frames, how slow."""
    d = Driver(motion=True)
    rails = d.rails
    side = d.item("side_left")
    # the side closes with its last view
    rails.setOpen("files", False)
    d.render()
    for action, target in (("close", 0.0), ("open", 280.0)):
        rails.setOpen("devices", action == "open")
        # a frame every 16.7 ms, as at 60 Hz; each is timed from its events to its picture
        frames, start = [], time.perf_counter()
        while abs(side.property("extent") - target) > 0.5 and time.perf_counter() - start < 2:
            began = time.perf_counter()
            d.render()
            frames.append((time.perf_counter() - began) * 1000)
            time.sleep(max(0.0, FRAME - (time.perf_counter() - began)))
            if action == "close" and len(frames) == 4:
                # while it shrinks, the panel stays in its host
                assert d.host_of_panel("devices") == "host_left_top"
                d.shot("09_closing")
        total = (time.perf_counter() - start) * 1000
        print(
            f"{action} the left side: {total:.0f} ms, {len(frames)} frames, "
            f"a frame takes mean {statistics.mean(frames):.1f} ms max {max(frames):.1f} ms"
        )
    d.render()
    assert d.host_of_panel("devices") == "host_left_top"
    assert not d.spike.warnings, d.spike.warnings


if __name__ == "__main__":
    if "--motion" in sys.argv:
        animation_frames()
    else:
        checks_and_numbers()
