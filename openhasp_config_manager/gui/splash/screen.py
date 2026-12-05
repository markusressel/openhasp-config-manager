"""
The process of the splash screen (see the package): a picture with the name of the app, a line of color under it, the
version and a plate, without border or title (override-redirect), in the middle of the monitor under the pointer. A
soft gleam runs along the line, from left to right; nothing else moves. It stays up until its standard input ends.
Each line of its input says what the start does now ("" for nothing); it shows under the version once it lasts
(`DOING_AFTER`), so a slow start says what it waits for. Without Tk or without an X display it shows nothing.

The picture is in two files that `scripts/splash.py` makes: `base.png`, all of it as it stays, and `sprites.png`, the
gleam and the picture around the line (`sprites()`). The geometry here is the one of both.

Only the standard library is imported here: this process must show before the GUI is done loading Qt.

    python -m openhasp_config_manager.gui.splash.screen VERSION
"""

import math
import os
import sys
import time
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    import tkinter

BASE = Path(__file__).with_name("base.png")
SPRITES = Path(__file__).with_name("sprites.png")
SIZE = (600, 340)
"""The size of the picture, in pixels."""
LINE = (36, 142, 300, 4)
"""The line of color under the name: x, y, width, height. It has round ends."""
GLEAM_WIDTH = 56
GLEAM_PERIOD = 1.6
"""Seconds from one gleam to the next: a soft light that runs along the line from left to right."""
VERSION_AT = (36, 214)
"""Where the version goes: the top left of its text."""
DOING_AT = (36, 238)
"""Where what the start does now goes: the top left of its text, under the version."""
DOING_WIDTH = 300
"""Pixels the text of what the start does may take before it wraps: up to the plate."""
DOING_AFTER = 1.0
"""Seconds a step of the start lasts before the splash screen shows it: quick ones would only flicker."""
SHOWN_AT_LEAST = 0.6
"""Seconds the splash screen stays open at least, so a quick start doesn't flash it."""
BACKGROUND = "#101318"
"""The color of the edges of the picture: behind it where X uncovers the window before Tk draws (opening, closing)."""
OPENING = 0.15
"""Seconds the splash screen takes to open, and as many to close."""
FRAME_MS = 16
"""Milliseconds from one frame to the next: about 60 a second."""
FONTS = ("Noto Sans", "DejaVu Sans", "Liberation Sans")
"""The fonts of the version, the first one there is: the name on the picture is in a font like them."""

Area = tuple[int, int, int, int]
"""A rectangle: x, y, width, height."""


def sprites() -> dict[str, Area]:
    """Where each part is on `SPRITES`, by name: `gleam`, and `ends` (the picture around the line, which rounds it)."""
    _, _, width, height = LINE
    return {"gleam": (0, 0, GLEAM_WIDTH, height), "ends": (GLEAM_WIDTH, 0, width, height)}


def gleam_at(time: float) -> tuple[int, int, int]:
    """
    The gleam on the line `time` seconds after the start: from just before its left end to just after its right one.
    Returns where the part of the gleam that is on the line starts in the gleam, how wide it is (0: none), and where it
    goes on the line.
    """
    width = LINE[2]
    left = round((time % GLEAM_PERIOD) / GLEAM_PERIOD * (width + GLEAM_WIDTH)) - GLEAM_WIDTH
    cut = max(0, -left)
    shown = max(0, min(GLEAM_WIDTH, width - left) - cut)
    return cut, shown, left + cut


def place(size: tuple[int, int], monitors: list[tuple[Area, bool]], pointer: tuple[int, int], screen: Area) -> Area:
    """
    Where the splash screen goes: in the middle of the monitor under the pointer (where the user started the GUI), else
    of the primary one; of the whole `screen` without monitors. `monitors` are their areas and whether each is primary.
    """
    px, py = pointer
    under = [area for area, _ in monitors if area[0] <= px < area[0] + area[2] and area[1] <= py < area[1] + area[3]]
    primary = [area for area, is_primary in monitors if is_primary]
    x, y, width, height = (under or primary or [screen])[0]
    return x + (width - size[0]) // 2, y + (height - size[1]) // 2, *size


def monitors() -> list[tuple[Area, bool]]:
    """The monitors of the X display (XRandR, through ctypes: no package for it), none where that fails."""
    import ctypes

    class Monitor(ctypes.Structure):
        _fields_ = [
            ("name", ctypes.c_ulong),
            ("primary", ctypes.c_int),
            ("automatic", ctypes.c_int),
            ("noutput", ctypes.c_int),
            ("x", ctypes.c_int),
            ("y", ctypes.c_int),
            ("width", ctypes.c_int),
            ("height", ctypes.c_int),
            ("mwidth", ctypes.c_int),
            ("mheight", ctypes.c_int),
            ("outputs", ctypes.c_void_p),
        ]

    try:
        x11 = ctypes.CDLL("libX11.so.6")
        xrandr = ctypes.CDLL("libXrandr.so.2")
    except OSError:
        return []
    x11.XOpenDisplay.restype = ctypes.c_void_p
    x11.XOpenDisplay.argtypes = [ctypes.c_char_p]
    x11.XDefaultRootWindow.restype = ctypes.c_ulong
    x11.XDefaultRootWindow.argtypes = [ctypes.c_void_p]
    x11.XCloseDisplay.argtypes = [ctypes.c_void_p]
    xrandr.XRRGetMonitors.restype = ctypes.POINTER(Monitor)
    xrandr.XRRGetMonitors.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.c_int, ctypes.POINTER(ctypes.c_int)]
    xrandr.XRRFreeMonitors.argtypes = [ctypes.POINTER(Monitor)]
    display = x11.XOpenDisplay(None)
    if not display:
        return []
    try:
        count = ctypes.c_int()
        found = xrandr.XRRGetMonitors(display, x11.XDefaultRootWindow(display), 1, ctypes.byref(count))
        if not found:
            return []
        try:
            return [
                ((each.x, each.y, each.width, each.height), bool(each.primary))
                for each in (found[index] for index in range(count.value))
            ]
        finally:
            xrandr.XRRFreeMonitors(found)
    finally:
        x11.XCloseDisplay(display)


class Picture:
    """The splash screen in Tk: the base, the line with its gleam, the version and what the start does."""

    def __init__(self, root: "tkinter.Tk", version: str) -> None:
        import tkinter
        import tkinter.font

        self.root = root
        width, height = SIZE
        # dark where X shows the canvas before Tk drew on it (it grows while the window opens), like the picture's edges
        self.canvas = tkinter.Canvas(
            root, width=width, height=height, highlightthickness=0, borderwidth=0, background=BACKGROUND
        )
        self.base = tkinter.PhotoImage(master=root, file=str(BASE))
        self.sheet = tkinter.PhotoImage(master=root, file=str(SPRITES))
        self.layout = sprites()
        self.ends = self._cut(*self.layout["ends"])
        self.canvas.create_image(0, 0, anchor="nw", image=self.base)
        families = set(tkinter.font.families(root))
        family = next((font for font in FONTS if font in families), "TkDefaultFont")
        self.canvas.create_text(*VERSION_AT, anchor="nw", text=f"Version {version}", fill="#9aa3ae", font=(family, -13))
        self.doing = self.canvas.create_text(
            *DOING_AT, anchor="nw", text="", fill="#6b7480", font=(family, -12), width=DOING_WIDTH
        )
        self.shown_doing = ""
        x, y, line_width, line_height = LINE
        self.line = tkinter.PhotoImage(master=root, width=line_width, height=line_height)
        self.gleam(0.0)
        self.canvas.create_image(x, y, anchor="nw", image=self.line)

    def tell(self, doing: str) -> None:
        """What the start does now, "" for nothing."""
        if doing != self.shown_doing:
            self.shown_doing = doing
            self.canvas.itemconfigure(self.doing, text=doing)

    def _cut(self, x: int, y: int, width: int, height: int) -> "tkinter.PhotoImage":
        import tkinter

        part = tkinter.PhotoImage(master=self.root, width=width, height=height)
        part.tk.call(part, "copy", self.sheet, "-from", x, y, x + width, y + height)
        return part

    def gleam(self, time: float) -> None:
        """The line `time` seconds after the start: as the base has it, the gleam over it, its round ends over both."""
        x, y, width, height = LINE
        self.line.tk.call(self.line, "copy", self.base, "-from", x, y, x + width, y + height, "-to", 0, 0)
        cut, shown, at = gleam_at(time)
        if shown > 0:
            gx, gy, _, _ = self.layout["gleam"]
            self.line.tk.call(
                self.line, "copy", self.sheet,
                "-from", gx + cut, gy, gx + cut + shown, gy + height,
                "-to", at, 0,
                "-compositingrule", "overlay",
            )  # fmt: skip
        self.line.tk.call(self.line, "copy", self.ends, "-to", 0, 0, "-compositingrule", "overlay")


class Doing:
    """What the start does now, from the lines of the input: shown once it lasts `DOING_AFTER`."""

    def __init__(self) -> None:
        self._rest = b""
        self._doing = ""
        self._since = 0.0

    def read(self, data: bytes, now: float) -> None:
        """Takes what came in at `now`: the last whole line is what the start does from now on."""
        *lines, self._rest = (self._rest + data).split(b"\n")
        if lines:
            doing = lines[-1].decode(errors="replace").strip()
            if doing != self._doing:
                self._doing, self._since = doing, now

    def shown(self, now: float) -> str:
        """What the splash screen shows at `now`: what the start does, if it lasts; "" for nothing."""
        return self._doing if now - self._since >= DOING_AFTER else ""


def unroll(area: Area, openness: float) -> tuple[Area, int]:
    """
    The splash screen `openness` (0..1) of the way between a line across the middle of `area` and all of it: where the
    window is, and how far up the picture moves in it (so its middle stays in the middle).
    """
    x, y, width, height = area
    shown = max(2, round(height * openness))
    top = (height - shown) // 2
    return (x, y + top, width, shown), top


def _ease(fraction: float) -> float:
    """0..1 to 0..1, slow at both ends (half a cosine)."""
    return (1 - math.cos(math.pi * max(0.0, min(1.0, fraction)))) / 2


def main(argv: list[str]) -> None:
    """
    Shows the splash screen until its standard input ends (and at least `SHOWN_AT_LEAST`). It opens from a line across
    the middle and closes back to one (`OPENING`): without a compositor (e.g. i3) a window can't fade; with one it
    fades as well.
    """
    try:
        import tkinter
    except ImportError:
        return
    try:
        root = tkinter.Tk(className="openhasp-config-manager")
    except tkinter.TclError:
        # no display
        return
    root.overrideredirect(True)
    root.attributes("-topmost", True)
    # behind the picture while the window opens and closes: dark, as its edges are
    root.configure(background=BACKGROUND)
    picture = Picture(root, argv[0] if argv else "")
    screen = (0, 0, root.winfo_screenwidth(), root.winfo_screenheight())
    area = place(SIZE, monitors(), root.winfo_pointerxy(), screen)
    opened = time.monotonic()
    closing: float | None = None
    ended = False
    shown_open = -1.0
    doing = Doing()

    def read(_file: object, _mask: int) -> None:
        nonlocal ended
        data = os.read(sys.stdin.fileno(), 4096)
        if not data:
            root.tk.deletefilehandler(sys.stdin)
            ended = True
            return
        doing.read(data, time.monotonic())

    def frame() -> None:
        nonlocal closing, shown_open
        now = time.monotonic()
        if ended and closing is None and now - opened >= SHOWN_AT_LEAST:
            closing = now
        if closing is None:
            openness = _ease((now - opened) / OPENING)
        else:
            openness = 1 - _ease((now - closing) / OPENING)
            if openness <= 0:
                root.destroy()
                return
        if openness != shown_open:
            shown_open = openness
            (x, y, width, height), top = unroll(area, openness)
            root.geometry(f"{width}x{height}+{x}+{y}")
            picture.canvas.place(x=0, y=-top)
            root.attributes("-alpha", openness)
            # drawn now, in this frame: Tk would draw when idle, and X shows what it uncovered meanwhile
            root.update_idletasks()
        picture.gleam(now - opened)
        picture.tell(doing.shown(now))
        root.after(FRAME_MS, frame)

    root.tk.createfilehandler(sys.stdin, tkinter.READABLE, read)
    frame()
    root.mainloop()


if __name__ == "__main__":
    main(sys.argv[1:])
