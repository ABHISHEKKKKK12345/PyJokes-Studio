"""Window-geometry maths, kept free of Qt types so it can be tested for any screen.

All numbers are *logical* (device-independent) pixels, which is what Qt uses for window
geometry on every platform. Windows display scaling (100 %, 125 %, 150 %, 200 %, ...) is
already folded into the screen's logical size by Qt, so a 1920x1080 panel at 150 % is simply a
1280x720 screen here; the taskbar is already excluded from ``available``.

Terminology: *client* = the window's content area (what ``QWidget.setGeometry`` takes);
*frame* = client plus title bar and borders (what the user sees and what must fit on screen).
"""

from __future__ import annotations

from dataclasses import dataclass

#: Target size of the whole window (frame included) relative to the available screen area.
SCREEN_RATIO = 0.90
#: Upper bound for the client area, so very large monitors don't get an absurdly large window.
MAX_CLIENT = (1920, 1200)
#: The size the design was made for. Used as the minimum on roomy screens.
PREFERRED_MINIMUM = (980, 640)
#: The minimum never goes below this unless the screen itself is smaller.
MINIMUM_FLOOR = (760, 480)
#: On small screens the minimum is limited to this share of the available area.
MINIMUM_SCREEN_SHARE = 0.75


@dataclass(frozen=True, slots=True)
class Box:
    """An axis-aligned rectangle."""

    x: int
    y: int
    w: int
    h: int

    @property
    def right(self) -> int:
        return self.x + self.w

    @property
    def bottom(self) -> int:
        return self.y + self.h

    def contains(self, other: Box) -> bool:
        return (
            other.x >= self.x
            and other.y >= self.y
            and other.right <= self.right
            and other.bottom <= self.bottom
        )


@dataclass(frozen=True, slots=True)
class FrameMargins:
    """Space the window system adds around the client area (title bar, borders)."""

    left: int = 0
    top: int = 0
    right: int = 0
    bottom: int = 0

    @property
    def width(self) -> int:
        return self.left + self.right

    @property
    def height(self) -> int:
        return self.top + self.bottom


@dataclass(frozen=True, slots=True)
class WindowPlan:
    """Where and how large the window should be."""

    client: Box
    frame: Box
    minimum: tuple[int, int]


def _clamp(value: int, low: int, high: int) -> int:
    return max(low, min(value, high))


def frame_of(client: Box, margins: FrameMargins) -> Box:
    """The outer rectangle belonging to ``client``."""
    return Box(
        client.x - margins.left,
        client.y - margins.top,
        client.w + margins.width,
        client.h + margins.height,
    )


def client_of(frame: Box, margins: FrameMargins) -> Box:
    """The client rectangle inside ``frame`` (never smaller than 1x1)."""
    return Box(
        frame.x + margins.left,
        frame.y + margins.top,
        max(1, frame.w - margins.width),
        max(1, frame.h - margins.height),
    )


def adaptive_minimum(
    available: Box, margins: FrameMargins, content_width: int = 0
) -> tuple[int, int]:
    """Minimum client size that suits this screen.

    Roomy screens keep the designed minimum. On smaller screens it shrinks (never below the
    floor) so the window can always be made to fit. ``content_width`` is the width the layout
    itself needs (sidebar + widest page): when the screen can hold it, the minimum width is
    raised to it so pages never need a horizontal scrollbar. The result never exceeds what
    fits on screen; any remaining shortfall is handled by scrolling.
    """
    room_w = max(1, available.w - margins.width)
    room_h = max(1, available.h - margins.height)
    wanted_w = _clamp(
        int(available.w * MINIMUM_SCREEN_SHARE), MINIMUM_FLOOR[0], PREFERRED_MINIMUM[0]
    )
    wanted_h = _clamp(
        int(available.h * MINIMUM_SCREEN_SHARE), MINIMUM_FLOOR[1], PREFERRED_MINIMUM[1]
    )
    return min(max(wanted_w, content_width), room_w), min(wanted_h, room_h)


def plan_window(
    available: Box,
    margins: FrameMargins | None = None,
    content_width: int = 0,
) -> WindowPlan:
    """Initial geometry: about 90 % of the available area, centred, fully on screen."""
    margins = margins or FrameMargins()
    minimum = adaptive_minimum(available, margins, content_width)
    room_w = max(1, available.w - margins.width)
    room_h = max(1, available.h - margins.height)
    want_w = min(round(available.w * SCREEN_RATIO) - margins.width, MAX_CLIENT[0])
    want_h = min(round(available.h * SCREEN_RATIO) - margins.height, MAX_CLIENT[1])
    client_w = _clamp(want_w, minimum[0], room_w)
    client_h = _clamp(want_h, minimum[1], room_h)
    total_w, total_h = client_w + margins.width, client_h + margins.height
    frame = Box(
        available.x + (available.w - total_w) // 2,
        available.y + (available.h - total_h) // 2,
        total_w,
        total_h,
    )
    return WindowPlan(client_of(frame, margins), frame, minimum)


def fit_frame(frame: Box, available: Box) -> Box:
    """Shrink (if larger than the screen) and shift ``frame`` so it lies inside ``available``."""
    w = min(frame.w, available.w)
    h = min(frame.h, available.h)
    x = _clamp(frame.x, available.x, available.right - w)
    y = _clamp(frame.y, available.y, available.bottom - h)
    return Box(x, y, w, h)
