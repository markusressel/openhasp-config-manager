"""
The plate: an item for each openHASP object (`items/`), painted with `QPainter` like the firmware draws it, the plate that
holds them and lets a finger touch them in Interact mode (`PlateHost`), the fonts of the plate (`fonts/`), and images of it
for the `preview` command and the state file (`image.py`).

The items are `QGraphicsObject`s in a `QGraphicsScene`, which are in `PyQt6.QtWidgets`. That is the one use of QtWidgets
left: the scene is only a holder of the items and their painting (no view, no mouse events, no selection), and the app runs
in a `QApplication` anyway (the `preview` command makes one too). The preview in Qt Quick (`gui/quick/preview`) paints the
scene in a `QQuickPaintedItem`.
"""
