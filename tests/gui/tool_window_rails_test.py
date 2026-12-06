from openhasp_config_manager.gui.domain.tool_window_rails import (
    DEFAULT_SIZES,
    RailClick,
    Side,
    Slot,
    ToolWindowLayout,
    click_action,
    drop_target,
)
from tests import TestBase


def _layout() -> ToolWindowLayout:
    layout = ToolWindowLayout()
    layout.add("devices", Slot.LEFT_TOP, is_open=True)
    layout.add("code", Slot.BOTTOM_LEFT, is_open=True)
    layout.add("page", Slot.BOTTOM_LEFT)
    layout.add("logs", Slot.BOTTOM_RIGHT)
    return layout


class TestLayout(TestBase):
    def test_the_places_of_the_rails(self):
        assert Slot.LEFT_BOTTOM.side == Side.LEFT and Slot.LEFT_BOTTOM.secondary
        assert Slot.BOTTOM_LEFT.side == Side.BOTTOM and not Slot.BOTTOM_LEFT.secondary
        assert Slot.of(Side.RIGHT, True) == Slot.RIGHT_BOTTOM
        assert Slot.BOTTOM_LEFT.partner() == Slot.BOTTOM_RIGHT
        assert Slot.RIGHT_TOP.label == "Right top"

    def test_a_click_opens_a_closed_view_and_closes_an_open_one(self):
        assert click_action(is_open=False) == RailClick.SHOW
        assert click_action(is_open=True) == RailClick.HIDE

    def test_the_first_half_of_a_rail_is_its_first_group(self):
        # buttons of the first group at 20 and 60, of the second at 380
        assert drop_target(Side.LEFT, 400, 10, [20, 60], [380]) == (Slot.LEFT_TOP, 0)
        assert drop_target(Side.LEFT, 400, 40, [20, 60], [380]) == (Slot.LEFT_TOP, 1)
        assert drop_target(Side.LEFT, 400, 150, [20, 60], [380]) == (Slot.LEFT_TOP, 2)
        assert drop_target(Side.LEFT, 400, 390, [20, 60], [380]) == (Slot.LEFT_BOTTOM, 1)
        # an empty group takes drops too
        assert drop_target(Side.BOTTOM, 1000, 900, [100], []) == (Slot.BOTTOM_RIGHT, 0)

    def test_one_open_view_per_place(self):
        layout = _layout()

        assert layout.shown(Slot.BOTTOM_LEFT) == "code"
        # opening the page closes the code, the logs of another place don't
        layout.set_open("logs", True)
        assert layout.others_open("page") == ["code"]
        assert layout.others_open("logs") == []

    def test_opening_a_view_closes_the_open_one_of_its_place(self):
        layout = _layout()
        layout.set_open("logs", True)

        assert layout.open_view("page") == ["code"]
        assert layout.open == {"devices", "page", "logs"}
        # again: nothing else closes
        assert layout.open_view("page") == []

    def test_a_place_has_a_size_of_its_own_or_the_default_of_its_side(self):
        layout = _layout()
        assert not layout.has_size(Slot.RIGHT_TOP)
        assert layout.size(Slot.RIGHT_TOP) == (DEFAULT_SIZES[Side.RIGHT],) * 2

        layout.sizes[Slot.RIGHT_TOP] = (300, 200)

        assert layout.has_size(Slot.RIGHT_TOP)
        assert layout.size(Slot.RIGHT_TOP) == (300, 200)

    def test_a_view_moves_to_another_place_and_within_its_place(self):
        layout = _layout()
        layout.set_open("logs", True)

        # an open view stays open, the open one of its new place closes
        assert layout.move("logs", Slot.BOTTOM_LEFT, 1)
        assert layout.views(Slot.BOTTOM_LEFT) == ["code", "logs", "page"]
        assert layout.open == {"devices", "logs"}

        # within its place: before the view at the index
        assert not layout.move("code", Slot.BOTTOM_LEFT, 3)
        assert layout.views(Slot.BOTTOM_LEFT) == ["logs", "page", "code"]
        assert not layout.move("code", Slot.BOTTOM_LEFT, 0)
        assert layout.views(Slot.BOTTOM_LEFT) == ["code", "logs", "page"]

        # to the end of an empty place
        assert layout.move("page", Slot.RIGHT_BOTTOM)
        assert layout.views(Slot.RIGHT_BOTTOM) == ["page"]

    def test_the_arrangement_survives_the_settings(self):
        layout = _layout()
        layout.move("page", Slot.LEFT_BOTTOM)
        layout.set_open("page", True)
        layout.sizes[Slot.LEFT_BOTTOM] = (280, 300)

        restored = ToolWindowLayout()
        assert restored.load(layout.to_json())
        restored.add("devices", Slot.LEFT_TOP, is_open=True)
        restored.add("code", Slot.BOTTOM_LEFT, is_open=True)
        restored.add("page", Slot.BOTTOM_LEFT)
        restored.add("logs", Slot.BOTTOM_RIGHT)
        # a view that wasn't there before goes to its place, closed or open as it starts
        restored.add("new", Slot.BOTTOM_RIGHT, is_open=True)

        assert restored.views(Slot.LEFT_BOTTOM) == ["page"]
        assert restored.views(Slot.BOTTOM_LEFT) == ["code"]
        assert restored.views(Slot.BOTTOM_RIGHT) == ["logs", "new"]
        assert restored.open == {"devices", "code", "page", "new"}
        assert restored.sizes == {Slot.LEFT_BOTTOM: (280, 300)}

    def test_the_remembered_order_of_a_place(self):
        layout = _layout()
        layout.move("page", Slot.BOTTOM_LEFT, 0)

        restored = ToolWindowLayout()
        restored.load(layout.to_json())
        restored.add("code", Slot.BOTTOM_LEFT)
        restored.add("page", Slot.BOTTOM_LEFT)

        assert restored.views(Slot.BOTTOM_LEFT) == ["page", "code"]

    def test_a_broken_setting_is_ignored(self):
        layout = ToolWindowLayout()

        assert not layout.load({"slots": {"middle": ["code"]}, "open": []})
        assert not layout.load("left")
        layout.add("code", Slot.BOTTOM_LEFT, is_open=True)
        assert layout.views(Slot.BOTTOM_LEFT) == ["code"]

    def test_reset_and_normalize(self):
        layout = _layout()
        layout.move("code", Slot.RIGHT_TOP)
        layout.sizes[Slot.RIGHT_TOP] = (1, 2)

        layout.reset()

        assert layout.views(Slot.BOTTOM_LEFT) == ["code", "page"]
        assert layout.open == {"devices", "code"}
        assert layout.sizes == {}

        # two open views of a place (remembered from another version): the first one stays
        layout.open.add("page")
        layout.normalize()
        assert layout.open == {"devices", "code"}
