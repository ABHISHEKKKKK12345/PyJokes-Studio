"""Pure geometry tests: any screen size, taskbar position, scaling and window-frame size.

All values are logical pixels. A 1920x1080 panel at 150 % scaling is a 1280x720 screen to Qt,
and the Windows taskbar (40 logical px) is already excluded from the *available* area.
"""

from __future__ import annotations

import pytest

from pyjokes_studio.gui import geometry as g
from pyjokes_studio.gui.geometry import Box, FrameMargins

TASKBAR = 40
WIN_FRAME = FrameMargins(8, 31, 8, 8)  # typical Windows 10/11 title bar + borders
MAC_FRAME = FrameMargins(0, 28, 0, 0)
NO_FRAME = FrameMargins()

# (name, physical width, physical height, Windows scaling)
DISPLAYS = [
    ("1366x768@100%", 1366, 768, 1.0),
    ("1280x720@100%", 1280, 720, 1.0),
    ("1920x1080@100%", 1920, 1080, 1.0),
    ("1920x1080@125%", 1920, 1080, 1.25),
    ("1920x1080@150%", 1920, 1080, 1.5),
    ("1920x1080@200%", 1920, 1080, 2.0),
    ("2560x1440@100%", 2560, 1440, 1.0),
    ("2560x1440@150%", 2560, 1440, 1.5),
    ("3840x2160@150%", 3840, 2160, 1.5),
    ("3840x2160@100%", 3840, 2160, 1.0),
    ("1440x900@100%", 1440, 900, 1.0),
]


def available(w: int, h: int, scale: float, taskbar: str = "bottom") -> Box:
    lw, lh = round(w / scale), round(h / scale)
    return {
        "bottom": Box(0, 0, lw, lh - TASKBAR),
        "top": Box(0, TASKBAR, lw, lh - TASKBAR),
        "left": Box(TASKBAR + 8, 0, lw - TASKBAR - 8, lh),
        "right": Box(0, 0, lw - TASKBAR - 8, lh),
        "hidden": Box(0, 0, lw, lh),
    }[taskbar]


ALL = [
    pytest.param(d, tb, fm, id=f"{d[0]}-taskbar-{tb}-{name}")
    for d in DISPLAYS
    for tb in ("bottom", "top", "left", "right", "hidden")
    for name, fm in (("winframe", WIN_FRAME), ("noframe", NO_FRAME), ("macframe", MAC_FRAME))
]


@pytest.mark.parametrize(("display", "taskbar", "margins"), ALL)
def test_window_is_fully_inside_the_available_area(display, taskbar, margins):
    """The taskbar can never overlap the window, on any edge, at any scaling."""
    _, w, h, scale = display
    avail = available(w, h, scale, taskbar)
    plan = g.plan_window(avail, margins, content_width=937)
    assert avail.contains(plan.frame), (avail, plan.frame)
    assert plan.client.w >= 1 and plan.client.h >= 1
    assert g.frame_of(plan.client, margins) == plan.frame


@pytest.mark.parametrize(("display", "taskbar", "margins"), ALL)
def test_window_is_centred(display, taskbar, margins):
    _, w, h, scale = display
    avail = available(w, h, scale, taskbar)
    f = g.plan_window(avail, margins).frame
    assert abs((f.x - avail.x) - (avail.right - f.right)) <= 1
    assert abs((f.y - avail.y) - (avail.bottom - f.bottom)) <= 1


@pytest.mark.parametrize(("display", "taskbar", "margins"), ALL)
def test_minimum_adapts_and_always_fits(display, taskbar, margins):
    _, w, h, scale = display
    avail = available(w, h, scale, taskbar)
    plan = g.plan_window(avail, margins, content_width=937)
    min_w, min_h = plan.minimum
    assert min_w <= avail.w - margins.width and min_h <= avail.h - margins.height
    assert min_w <= plan.client.w and min_h <= plan.client.h
    # never below the floor unless the screen simply has no room for it
    assert min_w >= min(g.MINIMUM_FLOOR[0], avail.w - margins.width)
    assert min_h >= min(g.MINIMUM_FLOOR[1], avail.h - margins.height)


@pytest.mark.parametrize("display", DISPLAYS, ids=[d[0] for d in DISPLAYS])
def test_size_is_about_ninety_percent_when_there_is_room(display):
    _, w, h, scale = display
    avail = available(w, h, scale)
    f = g.plan_window(avail, WIN_FRAME).frame
    uncapped_w = round(avail.w * g.SCREEN_RATIO) - WIN_FRAME.width <= g.MAX_CLIENT[0]
    uncapped_h = round(avail.h * g.SCREEN_RATIO) - WIN_FRAME.height <= g.MAX_CLIENT[1]
    big_enough = avail.w * 0.9 >= 1000 and avail.h * 0.9 >= 600  # minimum not binding
    if uncapped_w and big_enough:
        assert 0.89 <= f.w / avail.w <= 0.91
    if uncapped_h and big_enough:
        assert 0.89 <= f.h / avail.h <= 0.91


def test_known_laptops_exact_numbers():
    """Pin the behaviour for the screens the project explicitly targets."""
    plan = g.plan_window(available(1366, 768, 1.0), WIN_FRAME)
    assert (plan.client.w, plan.client.h) == (1213, 616)  # 90 % of 1366x728 minus the frame
    plan = g.plan_window(available(1920, 1080, 1.25), WIN_FRAME)
    assert (
        plan.frame.h <= 824 and plan.frame.bottom <= 824
    )  # the reported "cut off at the bottom" case
    plan = g.plan_window(available(1920, 1080, 1.0), WIN_FRAME)
    assert (plan.frame.w, plan.frame.h) == (1728, 936)


def test_huge_monitors_are_capped_and_centred():
    avail = available(5120, 2880, 1.0)
    plan = g.plan_window(avail, WIN_FRAME)
    assert (plan.client.w, plan.client.h) == g.MAX_CLIENT
    assert abs((plan.frame.x - avail.x) - (avail.right - plan.frame.right)) <= 1


def test_content_width_raises_minimum_only_when_screen_has_room():
    avail = Box(0, 0, 960, 500)  # 1920x1080 at 200 %
    roomy = g.adaptive_minimum(avail, WIN_FRAME, content_width=937)
    assert roomy[0] == 937  # wins over the 760 floor: no horizontal scrollbar needed
    tight = g.adaptive_minimum(Box(0, 0, 800, 500), WIN_FRAME, content_width=937)
    assert tight[0] == 800 - WIN_FRAME.width  # capped at what fits; remainder scrolls
    assert g.adaptive_minimum(Box(0, 0, 1920, 1040), WIN_FRAME, 937)[0] == g.PREFERRED_MINIMUM[0]


def test_minimum_never_grows_when_the_screen_shrinks():
    last = (10**6, 10**6)
    for width in range(2400, 300, -50):
        height = round(width * 0.5625)
        cur = g.adaptive_minimum(Box(0, 0, width, height), WIN_FRAME)
        assert cur[0] <= last[0] and cur[1] <= last[1]
        last = cur


@pytest.mark.parametrize("margins", [NO_FRAME, WIN_FRAME, FrameMargins(16, 62, 16, 16)], ids=str)
def test_invariants_hold_for_a_dense_sweep_of_screen_sizes(margins):
    """Brute force: ~3,000 screen sizes including absurdly small ones."""
    for width in range(100, 4200, 61):
        for height in range(80, 2400, 59):
            for origin in ((0, 0), (0, 40), (55, 0)):
                avail = Box(origin[0], origin[1], width, height)
                plan = g.plan_window(avail, margins, content_width=937)
                if width > margins.width and height > margins.height:
                    assert avail.contains(plan.frame), (avail, margins, plan)
                assert plan.client.w >= 1 and plan.client.h >= 1
                assert plan.minimum[0] >= 1 and plan.minimum[1] >= 1
                if width > margins.width and height > margins.height:
                    assert plan.minimum[0] <= plan.client.w and plan.minimum[1] <= plan.client.h


def test_tiny_screen_is_still_a_valid_plan():
    plan = g.plan_window(Box(0, 0, 30, 20), WIN_FRAME)
    assert plan.client.w >= 1 and plan.client.h >= 1 and plan.minimum[0] >= 1


# ---------------------------------------------------------------------------- fit_frame
AV = Box(0, 40, 1366, 688)


@pytest.mark.parametrize(
    ("frame", "expected"),
    [
        (Box(100, 100, 800, 500), Box(100, 100, 800, 500)),  # already inside: untouched
        (Box(-50, 100, 800, 500), Box(0, 100, 800, 500)),  # off the left edge
        (Box(900, 100, 800, 500), Box(566, 100, 800, 500)),  # off the right edge
        (Box(100, 0, 800, 500), Box(100, 40, 800, 500)),  # under a top taskbar
        (Box(100, 400, 800, 500), Box(100, 228, 800, 500)),  # under a bottom taskbar
        (Box(-10, -10, 3000, 2000), Box(0, 40, 1366, 688)),  # larger than the screen
    ],
)
def test_fit_frame(frame, expected):
    fitted = g.fit_frame(frame, AV)
    assert fitted == expected
    assert AV.contains(fitted)
    assert g.fit_frame(fitted, AV) == fitted  # idempotent


def test_box_helpers():
    b = Box(10, 20, 30, 40)
    assert (b.right, b.bottom) == (40, 60)
    assert b.contains(Box(10, 20, 30, 40)) and not b.contains(Box(9, 20, 30, 40))
    m = FrameMargins(1, 2, 3, 4)
    assert (m.width, m.height) == (4, 6)
    assert g.client_of(g.frame_of(b, m), m) == b
    assert g.client_of(Box(0, 0, 2, 2), FrameMargins(5, 5, 5, 5)).w == 1  # never below 1x1
