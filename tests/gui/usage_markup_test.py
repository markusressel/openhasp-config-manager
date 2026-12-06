import pytest

from tests import TestBase

pytest.importorskip("PyQt6")


class TestUsagesPopupColors(TestBase):
    def test_text_that_can_not_be_read_on_the_mark_gets_a_readable_color(self):
        from PyQt6.QtGui import QColor

        from openhasp_config_manager.gui.qtcore.usage_markup import contrast, readable_on

        background = QColor("#3b6070")
        readable = readable_on(QColor("#795E26"), background, QColor("#222222"))
        assert contrast(readable, background) >= 4.5
        assert readable_on(QColor("#FFFFFF"), background, QColor("#222222")) == QColor("#FFFFFF")
