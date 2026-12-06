"""Floating views in `ToolWindowLayout` (`gui/domain/tool_window_rails.py`) and where their windows show: Qt-free."""

from openhasp_config_manager.gui.domain.tool_window_rails import (
    DEFAULT_WINDOW_SIZE,
    WINDOW_MINIMUM,
    Slot,
    ToolWindowLayout,
    place_window,
)


def _layout() -> ToolWindowLayout:
    layout = ToolWindowLayout()
    layout.add("devices", Slot.LEFT_TOP, is_open=True)
    layout.add("code", Slot.BOTTOM_LEFT, is_open=True)
    layout.add("page", Slot.BOTTOM_LEFT)
    layout.add("logs", Slot.BOTTOM_RIGHT)
    return layout


def _restored(layout: ToolWindowLayout) -> ToolWindowLayout:
    restored = ToolWindowLayout()
    assert restored.load(layout.to_json())
    restored.add("devices", Slot.LEFT_TOP, is_open=True)
    restored.add("code", Slot.BOTTOM_LEFT, is_open=True)
    restored.add("page", Slot.BOTTOM_LEFT)
    restored.add("logs", Slot.BOTTOM_RIGHT)
    restored.normalize()
    return restored


def test_a_floating_view_keeps_its_place_open():
    layout = _layout()

    # WHEN: the code floats
    assert layout.set_floating("code", True) == []

    # THEN: open, in its place still, but not shown there
    assert layout.is_floating("code") and "code" in layout.open
    assert layout.slot_of("code") == Slot.BOTTOM_LEFT
    assert layout.shown(Slot.BOTTOM_LEFT) is None

    # WHEN: the page of its place opens: the code stays open
    assert layout.open_view("page") == []
    assert layout.open == {"devices", "code", "page"}
    assert layout.shown(Slot.BOTTOM_LEFT) == "page"

    # WHEN: the code docks again: the open view of its place, the page closes
    assert layout.set_floating("code", False) == ["page"]
    assert layout.open == {"devices", "code"}
    assert layout.shown(Slot.BOTTOM_LEFT) == "code"


def test_a_closed_floating_view_floats_when_it_opens_and_docks_closed():
    layout = _layout()
    layout.set_floating("logs", True)
    layout.set_open("logs", False)

    # opened again: in its window, nothing else closes
    assert layout.open_view("logs") == []
    assert layout.is_floating("logs") and layout.shown(Slot.BOTTOM_RIGHT) is None

    # docked while closed: nothing opens or closes
    layout.set_open("logs", False)
    assert layout.set_floating("logs", False) == []
    assert "logs" not in layout.open


def test_a_moved_view_docks_in_its_new_place():
    layout = _layout()
    layout.set_floating("code", True)
    layout.set_open("logs", True)

    layout.move("code", Slot.BOTTOM_RIGHT)

    assert not layout.is_floating("code")
    assert layout.shown(Slot.BOTTOM_RIGHT) == "code"
    assert "logs" not in layout.open


def test_floating_views_and_their_windows_survive_the_settings():
    layout = _layout()
    layout.set_floating("code", True)
    layout.open_view("page")
    layout.windows["code"] = (10, 20, 500, 300)

    restored = _restored(layout)

    # both open: the code in its window, the page in its place
    assert restored.floating == {"code"}
    assert restored.open == {"devices", "code", "page"}
    assert restored.shown(Slot.BOTTOM_LEFT) == "page"
    assert restored.windows == {"code": (10, 20, 500, 300)}


def test_an_arrangement_from_before_floating_views_is_read():
    stored = {"slots": {"bottom_left": ["code", "page"]}, "open": ["code"], "sizes": {}}
    layout = ToolWindowLayout()

    assert layout.load(stored)
    layout.add("code", Slot.BOTTOM_LEFT)
    layout.add("page", Slot.BOTTOM_LEFT)

    assert layout.floating == set() and layout.windows == {}
    assert layout.open == {"code"}
    # and the new keys are written for it
    assert layout.to_json()["floating"] == [] and layout.to_json()["windows"] == {}


def test_a_broken_window_is_ignored_with_the_rest():
    layout = ToolWindowLayout()

    assert not layout.load({"slots": {}, "open": [], "windows": {"code": [1, 2]}})
    assert not layout.load({"slots": {}, "open": [], "windows": {"code": ["a", 2, 3, 4]}})


def test_restore_default_docks_every_view_and_forgets_their_windows():
    layout = _layout()
    layout.set_floating("logs", True)
    layout.windows["logs"] = (1, 2, 300, 200)

    layout.reset()

    assert layout.floating == set() and layout.windows == {}
    assert layout.open == {"devices", "code"}


def test_normalize_keeps_floating_views_open():
    layout = _layout()
    layout.set_floating("page", True)
    layout.open.add("logs")

    layout.normalize()

    assert layout.open == {"devices", "code", "page", "logs"}


SCREEN = (0, 0, 1920, 1080)
SECOND = (1920, 0, 1280, 1024)


def test_a_window_shows_where_it_was_while_that_is_on_a_screen():
    assert place_window((100, 200, 500, 400), [SCREEN]) == (100, 200, 500, 400)
    # on the second screen
    assert place_window((2000, 100, 500, 400), [SCREEN, SECOND]) == (2000, 100, 500, 400)
    # partly off a screen, its top still on it
    assert place_window((1800, 900, 500, 400), [SCREEN]) == (1800, 900, 500, 400)


def test_a_window_off_the_screens_goes_to_the_middle_of_the_first():
    # the second screen is gone
    assert place_window((2000, 100, 500, 400), [SCREEN]) == (710, 340, 500, 400)
    # its title bar above the screen
    assert place_window((100, -300, 500, 400), [SCREEN]) == (710, 340, 500, 400)
    # larger than the screen
    assert place_window((5000, 0, 3000, 2000), [SCREEN]) == (0, 0, 1920, 1080)


def test_a_window_without_a_geometry_takes_the_default_size_and_not_less_than_the_minimum():
    width, height = DEFAULT_WINDOW_SIZE
    assert place_window(None, [SCREEN]) == ((1920 - width) // 2, (1080 - height) // 2, width, height)
    assert place_window((10, 10, 5, 5), [SCREEN])[2:] == WINDOW_MINIMUM
