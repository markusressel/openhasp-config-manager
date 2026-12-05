"""
What the engine still builds over several frames, for QML as `Building.busy` (`import Ohcm`).

A `KeptLoader` loads asynchronously: Qt builds its content in slices between frames. The Loader is `Ready` once its
own item is made, but the parts in it that are built asynchronously too (the delegates of a Repeater, a Loader inside
it) go on for many frames after that; shown at once, a page would show half of itself and grow. So a `KeptLoader`
shows its content only when nothing is built any more (`Building.busy` false), and its placeholder until then.

Qt's own incubation controller tells nobody how much it has to build, so the engine gets ours (`Incubator`): it builds
in slices of `SLICE_MS` while something waits (a timer of 0 ms, so the window draws and takes input between the
slices), and keeps `Building.busy` up to date.
"""

from PyQt6.QtCore import QObject, QTimer, pyqtProperty, pyqtSignal
from PyQt6.QtQml import QQmlIncubationController

SLICE_MS = 5
"""How long one slice of building takes at most, in ms: about a third of a frame at 60 frames a second."""


class Building(QObject):
    """See the module: `busy` while the engine builds something over several frames; `incubator` goes to the engine."""

    busyChanged = pyqtSignal(arguments=[])

    def __init__(self) -> None:
        super().__init__()
        self._busy = False
        self.incubator = Incubator(self)

    @pyqtProperty(bool, notify=busyChanged)
    def busy(self) -> bool:
        return self._busy

    def show(self, busy: bool) -> None:
        if busy != self._busy:
            self._busy = busy
            self.busyChanged.emit()


class Incubator(QQmlIncubationController):
    """
    The incubation controller of an engine: tells `building` whether something is built. With `drive` it builds in
    slices of `SLICE_MS`; without, whoever owns it calls `incubateFor` (a test that holds a build back).
    """

    def __init__(self, building: Building, drive: bool = True) -> None:
        super().__init__()
        self.building = building
        self._timer = QTimer(building)
        self._timer.setInterval(0)
        self._timer.timeout.connect(lambda: self.incubateFor(SLICE_MS))
        self._drive = drive

    def incubatingObjectCountChanged(self, count: int) -> None:
        self.building.show(count > 0)
        if self._drive:
            if count > 0:
                self._timer.start()
            else:
                self._timer.stop()
