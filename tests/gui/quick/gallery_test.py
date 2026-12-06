"""
Every control of our style (`OhcmStyle`) and of `Ohcm.Controls` in a small gallery: it loads without a warning of QML in
both themes, and the popups open inside the window.
"""

import os
from pathlib import Path

import pytest
from PyQt6.QtCore import QMetaObject, QPointF, Qt

from openhasp_config_manager.gui.domain.tokens import ThemeMode
from openhasp_config_manager.gui.quick.engine import QML

SHOTS = os.environ.get("OHCM_SHOTS")
"""A directory to save screenshots of the tests into, to look at them."""

GALLERY = """
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import Ohcm
import Ohcm.Controls

ApplicationWindow {
    id: window
    width: 1000; height: 800
    visible: true

    ListModel { id: rows; ListElement { name: "one" } ListElement { name: "two" } }

    Row {
        anchors.fill: parent
        anchors.margins: Theme.space.m
        spacing: Theme.space.l

        Column {
            objectName: "style"
            width: 300
            spacing: Theme.space.s
            SectionHeader { text: "The style" }
            Label { text: "A label" }
            Row {
                spacing: Theme.space.s
                Button { objectName: "button"; text: "Button"; onClicked: menu.open() }
                Button { text: "Disabled"; enabled: false }
                ToolButton { icon.source: "image://icon/content-save" }
            }
            CheckBox { text: "Check box"; checked: true }
            Switch { text: "Switch"; checked: true }
            Slider { from: 0; to: 100; value: 40 }
            SpinBox { from: 0; to: 10; value: 3 }
            ComboBox { objectName: "combo"; model: ["First", "Second", "Third"] }
            TextField { placeholderText: "Text field" }
            TextArea { width: 280; placeholderText: "Text area" }
            TabBar {
                width: 280
                TabButton { text: "One" }
                TabButton { text: "Two" }
            }
            ItemDelegate { width: 280; text: "Item delegate" }
            Popup {
                id: popup
                objectName: "popup"
                width: 200; height: 80
                Label { text: "A popup" }
            }
            Menu {
                id: menu
                objectName: "menu"
                MenuItem { text: "Open"; icon.source: "image://icon/folder-open" }
                MenuSeparator {}
                MenuItem { text: "Checkable"; checkable: true; checked: true }
            }
            ScrollView {
                width: 280; height: 40
                id: scrolled
                ScrollBar.vertical: ScrollBar {
                    parent: scrolled; x: scrolled.width - width; height: scrolled.height; policy: ScrollBar.AlwaysOn
                }
                Label { text: "1\\n2\\n3\\n4\\n5" }
            }
            SplitView {
                width: 280; height: 30
                Rectangle { SplitView.preferredWidth: 140; color: Theme.colors.raised }
                Rectangle { color: Theme.colors.sunken }
            }
        }

        Column {
            objectName: "controls"
            width: 320
            spacing: Theme.space.s
            SectionHeader { text: "Our controls" }
            Card {
                width: 300
                Label { text: "A card" }
                Divider { width: parent.width }
                TitleDetail { title: "Title"; detail: "A detail in <font color=\\"@error\\">red</font>" }
            }
            Row {
                spacing: Theme.space.s
                Pill { text: "good"; tone: "good"; iconName: "check" }
                Pill { objectName: "pill"; text: "bad"; tone: "bad"; clickable: true; onClicked: popover.toggle() }
                Chip { text: "chip" }
                Chip { text: "filled"; filled: true; swatches: ["#ff0000"] }
                Dot { on: true; hue: Theme.tone("good") }
                Dot { on: false }
                Swatch { color: Theme.colors.accent }
                Divider { vertical: true; height: 20 }
            }
            Row {
                spacing: Theme.space.s
                Icon { name: "home" }
                IconButton { iconName: "plus"; tip: "Add" }
                IconButton {
                    id: actionButton
                    objectName: "action_button"
                    iconName: "dots-vertical"
                    onClicked: actions.toggle()
                    ActionMenu {
                        id: actions
                        objectName: "action_menu"
                        anchor: actionButton
                        sections: [{"title": "Actions", "items": [
                            {"action": "a", "text": "Do", "icon": "play", "detail": "It does", "enabled": true,
                             "opens": false, "children": []},
                            {"action": "", "text": "More", "icon": "", "detail": "", "enabled": true, "opens": true,
                             "children": [{"action": "b", "text": "Sub", "detail": ""}]}]}]
                    }
                }
                Item {
                    width: 24; height: 24
                    HoverTip { text: "A tip with `code`" }
                }
            }
            Segmented {
                items: [{"value": "a", "text": "A", "checked": true}, {"value": "b", "text": "B"}]
            }
            SegmentGroup {
                SegmentButton { text: "One"; iconName: "eye"; checked: true }
                SegmentButton { text: "Two" }
            }
            Banner { width: 300; tone: "warn"; text: "A banner"; Button { text: "Act" } }
            BannerReveal { width: 300; tone: "bad"; text: "A banner that comes"; bannerName: "revealed"; shown: true }
            Reveal { width: 300; shown: true; Label { text: "Revealed" } }
            FadeText { text: "Fading text" }
            SelectableText { width: 300; text: "A text to select" }
            HelpCard {
                help: ({shown: true, name: "text", kind: "string", summary: "The `text` of a label",
                        details: [{label: "Part", text: "main"}], url: "https://www.openhasp.com"})
                issues: [{severity: "warning", text: "Not in the file"}]
            }
            Item {
                id: area
                width: 300; height: 60
                KeptLoader {
                    area: area
                    placeholder: Component { Skeleton { rows: 1; titled: false } }
                    sourceComponent: Component { Label { text: "Kept" } }
                }
            }
            Skeleton { width: 300; rows: 2 }
            PaneSplit {
                width: 300; height: 30
                minimumFirst: 50; minimumSecond: 50
                Rectangle { color: Theme.colors.raised }
                Rectangle { color: Theme.colors.sunken }
            }
            AnimatedList {
                width: 300
                model: rows
                add: GrowTransition {}
                remove: FadeOutTransition {}
                displaced: SlideTransition {}
                delegate: Label { required property string name; text: name }
            }
            SmoothScroll {
                width: 300; height: 40
                contentHeight: 100
                Label { text: "Scrolls" }
            }
            SurfaceFill { width: 300; height: 10; hovered: true }
            Rectangle {
                id: dipped
                width: 300; height: 10
                color: Theme.colors.raised
                Behavior on color { ColorFade {} }
                Behavior on height { ResizeAnimation {} }
                Behavior on opacity { NumberFade {} }
                Dip { item: dipped; key: "a" }
            }
            Item {
                StableValue { source: [1, 2] }
            }
            Popover {
                id: popover
                objectName: "popover"
                anchor: window.contentItem
                title: "A popover"
                Label { text: "Inside" }
            }
            ColorPicker {
                objectName: "colorPicker"
                anchor: window.contentItem
                value: "#FF0000"
                colors: QtObject {
                    function parseColor(text) { return { valid: true, red: 255, green: 0, blue: 0, alpha: 255 } }
                    function colorText(before, red, green, blue, alpha) { return before }
                }
            }
            Popup {
                objectName: "entering"
                enter: PopupEnter {}
                exit: FadeOutTransition {}
                Label { text: "x" }
            }
            ToolTip { objectName: "tooltip"; text: "A tooltip"; enter: FadeInTransition {} }
        }
    }
}
"""


def controls_of(module: str) -> set[str]:
    """The types a module declares in its `qmldir`."""
    qmldir = QML.joinpath(*module.split("."), "qmldir").read_text().splitlines()
    return {line.split()[0] for line in qmldir[1:] if line and not line.startswith(("import", "singleton"))}


def test_the_gallery_has_every_control():
    used = {word.strip("{").strip() for line in GALLERY.splitlines() for word in line.split()}
    missing = (controls_of("OhcmStyle") | controls_of("Ohcm.Controls")) - used
    # the parts of our style that only the style uses
    missing -= {"ApplicationWindow", "FieldFrame", "PopupBackground", "PopupScrim"}
    assert missing == set()


@pytest.mark.parametrize("mode", [ThemeMode.DARK, ThemeMode.LIGHT])
def test_every_control_loads_without_warnings(make_qml, mode):
    ui = make_qml(GALLERY, mode)

    assert ui.shows("style")
    assert ui.shows("controls")
    ui.grab(Path(SHOTS) / f"gallery_{mode}.png" if SHOTS else None)


def test_every_control_sits_on_whole_pixels(make_qml):
    """
    A box at half a pixel draws its edges blurred, and so does everything after it in a row: the controls round the
    widths that come from texts. Texts themselves may be as wide as their glyphs.
    """
    ui = make_qml(GALLERY)

    texts = ("QQuickText", "QQuickTextInput", "QQuickTextEdit")
    blurred = []
    for item in ui.all_items():
        if not item.isVisible() or any(item.inherits(kind) for kind in texts):
            continue
        at = item.mapToScene(QPointF(0, 0))
        if at.x() != round(at.x()) or at.y() != round(at.y()):
            blurred.append(f"{item.objectName() or item.metaObject().className()} at {at.x()}, {at.y()}")
    assert blurred == []


def test_popups_open_inside_the_window(make_qml):
    ui = make_qml(GALLERY)

    ui.click("button")
    ui.wait_until(lambda: ui.object("menu").property("opened"))
    ui.key(Qt.Key.Key_Escape)
    ui.wait_until(lambda: not ui.object("menu").property("opened"))

    ui.click("combo")
    # `down` while its list shows
    ui.wait_until(lambda: ui.item("combo").property("down"))
    ui.key(Qt.Key.Key_Escape)

    ui.click("pill")
    ui.wait_until(lambda: ui.object("popover").property("opened"))
    ui.key(Qt.Key.Key_Escape)

    # the entries of an action menu are built when it first opens, and kept after
    assert ui.object("action_menu").property("contentBody") is None
    ui.click("action_button")
    ui.wait_until(lambda: ui.object("action_menu").property("opened"))
    entry = ui.item("menu_a")
    ui.grab(Path(SHOTS) / "gallery_popups.png" if SHOTS else None)
    ui.key(Qt.Key.Key_Escape)
    ui.wait_until(lambda: not ui.object("action_menu").property("visible"))
    ui.click("action_button")
    ui.wait_until(lambda: ui.object("action_menu").property("opened"))
    assert ui.item("menu_a") is entry
    ui.key(Qt.Key.Key_Escape)

    # the color picker: the keys go to it, Esc closes it
    picker = ui.object("colorPicker")
    QMetaObject.invokeMethod(picker, "open")
    ui.wait_until(lambda: picker.property("opened"))
    assert ui.item("colorPicker_square").hasActiveFocus()
    ui.key(Qt.Key.Key_Escape)
    ui.wait_until(lambda: not picker.property("visible"))
