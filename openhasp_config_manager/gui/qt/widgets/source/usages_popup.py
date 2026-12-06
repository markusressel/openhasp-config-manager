from pathlib import Path
from typing import Callable, Dict, List, Optional

from PyQt6.QtCore import QPoint, Qt
from PyQt6.QtGui import QFontDatabase, QPalette
from PyQt6.QtWidgets import QFrame, QLabel, QSplitter, QTextEdit, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget

from openhasp_config_manager.gui.domain.source.syntax import Language, language_of
from openhasp_config_manager.gui.domain.tokens import ThemeMode
from openhasp_config_manager.gui.domain.variables.usage_preview import UsagePreview, group_by_file, preview_of
from openhasp_config_manager.gui.domain.variables.usages import Usage
from openhasp_config_manager.gui.qt.theme import current_mode
from openhasp_config_manager.gui.qtcore import usage_markup
from openhasp_config_manager.gui.qtcore.usage_markup import MarkupColors
from openhasp_config_manager.gui.qtcore.usage_markup import blend as _blend
from openhasp_config_manager.gui.qtcore.usage_markup import contrast as _contrast  # noqa: F401 (tests)
from openhasp_config_manager.gui.qtcore.usage_markup import readable_on as _readable_on  # noqa: F401 (tests)

# the lines of code shown before and after the usage in the preview
_CONTEXT_LINES = 6
_WIDTH = 820
_SELECTION_STRENGTH = 0.2
_HEIGHT = 520
_MAX_SCREEN_SHARE = 0.7

_USAGE_ROLE = Qt.ItemDataRole.UserRole


def _colors(palette: QPalette) -> MarkupColors:
    """The colors of the markup in the theme of the window (`gui/qtcore/usage_markup.py` makes the markup)."""
    return MarkupColors.of(
        palette.color(QPalette.ColorRole.Text),
        palette.color(QPalette.ColorRole.PlaceholderText),
        palette.color(QPalette.ColorRole.Highlight),
        palette.color(QPalette.ColorRole.Base),
        current_mode() == ThemeMode.DARK,
    )


def preview_html(preview: UsagePreview, language: Language, palette: QPalette) -> str:
    """:return: the lines of a preview as syntax highlighted HTML, with the usage marked and its line in a lighter background"""
    return usage_markup.preview_html(preview, language, _colors(palette))


def usage_html(usage: Usage, line: str, language: Language, palette: QPalette) -> str:
    """:return: the row of a usage in the list: its position, and its line without indentation with the usage marked"""
    return usage_markup.usage_html(usage, line, language, _colors(palette))


class UsagesPopup(QFrame):
    """
    The places a variable is used, like the list of usages of an IDE: the places grouped by file on top, the code around the
    selected one below. Select with the mouse or the keys (up, down), choose with a double click or enter; escape or a click
    elsewhere closes the popup.
    """

    def __init__(self, parent: QWidget, usages: List[Usage], config_dir: Path, chosen: Callable[[Usage], None]):
        super().__init__(parent, Qt.WindowType.Popup)
        self.setFrameShape(QFrame.Shape.StyledPanel)
        self._chosen = chosen
        self._lines: Dict[Path, List[str]] = {}

        grouped = group_by_file(usages)
        title = QLabel(f"{len(usages)} usages in {len(grouped)} file{'s' if len(grouped) != 1 else ''}")
        title.setContentsMargins(6, 4, 6, 4)
        title.setForegroundRole(QPalette.ColorRole.PlaceholderText)

        self.tree = QTreeWidget()
        self.tree.setHeaderHidden(True)
        self.tree.setFrameShape(QFrame.Shape.NoFrame)
        self.tree.setIndentation(14)
        self.tree.setUniformRowHeights(True)
        self.tree.setFont(QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont))
        # a tint instead of the selection color, which would make the syntax colors hard to read
        palette = self.tree.palette()
        palette.setColor(
            QPalette.ColorRole.Highlight,
            _blend(palette.color(QPalette.ColorRole.Highlight), palette.color(QPalette.ColorRole.Base), _SELECTION_STRENGTH),
        )
        palette.setColor(QPalette.ColorRole.HighlightedText, palette.color(QPalette.ColorRole.Text))
        self.tree.setPalette(palette)
        self.tree.currentItemChanged.connect(self._show_preview)
        self.tree.itemActivated.connect(self._on_activated)

        self._preview = QTextEdit()
        self._preview.setReadOnly(True)
        self._preview.setFrameShape(QFrame.Shape.NoFrame)
        self._preview.setLineWrapMode(QTextEdit.LineWrapMode.NoWrap)
        self._preview.setFont(QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont))

        splitter = QSplitter(Qt.Orientation.Vertical)
        splitter.addWidget(self.tree)
        splitter.addWidget(self._preview)
        splitter.setStretchFactor(0, 3)
        splitter.setStretchFactor(1, 2)
        splitter.setChildrenCollapsible(False)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(title)
        layout.addWidget(splitter)

        self._fill(grouped, config_dir)

    def usage_items(self) -> List[QTreeWidgetItem]:
        """:return: the items of the usages, in the order of the list"""
        return [
            file_item.child(row)
            for index in range(self.tree.topLevelItemCount())
            for file_item in [self.tree.topLevelItem(index)]
            for row in range(file_item.childCount())
        ]

    def preview_text(self) -> str:
        """:return: the code shown for the selected usage, without the formatting"""
        return self._preview.toPlainText()

    def choose(self, item: QTreeWidgetItem):
        self.close()
        self._chosen(item.data(0, _USAGE_ROLE))

    def popup_at(self, position: QPoint):
        """Show the popup with its top left corner at the position, moved so that it is on the screen."""
        screen = self.screen().availableGeometry()
        width = min(_WIDTH, screen.width())
        height = min(_HEIGHT, int(screen.height() * _MAX_SCREEN_SHARE))
        self.resize(width, height)
        x = max(screen.left(), min(position.x(), screen.right() - width))
        y = position.y() if position.y() + height <= screen.bottom() else max(screen.top(), position.y() - height)
        self.move(x, y)
        self.show()
        items = self.usage_items()
        if items:
            self.tree.setCurrentItem(items[0])
        self.tree.setFocus()

    def _fill(self, grouped: Dict[Path, List[Usage]], config_dir: Path):
        resolved_dir = config_dir.resolve()
        for path, usages in grouped.items():
            try:
                name = path.relative_to(resolved_dir).as_posix()
            except ValueError:
                name = str(path)
            file_item = QTreeWidgetItem(self.tree, [f"{name}  ({len(usages)})"])
            font = file_item.font(0)
            font.setBold(True)
            file_item.setFont(0, font)
            self._lines[path] = path.read_text(encoding="utf-8").splitlines()
            language = language_of(path)
            for usage in usages:
                item = QTreeWidgetItem(file_item)
                item.setData(0, _USAGE_ROLE, usage)
                row = QLabel(usage_html(usage, self._lines[path][usage.line - 1], language, self.palette()))
                row.setTextFormat(Qt.TextFormat.RichText)
                row.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
                self.tree.setItemWidget(item, 0, row)
            file_item.setExpanded(True)

    def _show_preview(self, item: Optional[QTreeWidgetItem]):
        usage: Optional[Usage] = item.data(0, _USAGE_ROLE) if item is not None else None
        if usage is None:
            self._preview.clear()
            return
        preview = preview_of(usage, self._lines[usage.path], _CONTEXT_LINES)
        self._preview.setHtml(preview_html(preview, language_of(usage.path), self.palette()))

    def _on_activated(self, item: QTreeWidgetItem):
        if item.data(0, _USAGE_ROLE) is not None:
            self.choose(item)
        else:
            item.setExpanded(not item.isExpanded())


def show_usages_popup(
    parent: QWidget, usages: List[Usage], config_dir: Path, position: QPoint, chosen: Callable[[Usage], None]
) -> UsagesPopup:
    popup = UsagesPopup(parent, usages, config_dir, chosen)
    popup.popup_at(position)
    return popup
