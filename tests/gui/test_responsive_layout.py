"""Responsive window sizing and scrolling: no page may ever be clipped on any screen."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
from PySide6.QtCore import QPoint, QPointF, QRect, Qt
from PySide6.QtGui import QWheelEvent
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QFrame,
    QLabel,
    QLineEdit,
    QPushButton,
    QWidget,
)

from pyjokes_studio.core.settings import Settings, SettingsStore
from pyjokes_studio.gui.geometry import Box, FrameMargins
from pyjokes_studio.gui.main_window import NAV, MainWindow
from pyjokes_studio.gui.state import AppState
from pyjokes_studio.gui.theme import load_fonts, mono_family
from pyjokes_studio.gui.widgets import ChevronCombo

ROOT = Path(__file__).resolve().parents[2]
TASKBAR = 40
WIN_FRAME = FrameMargins(8, 31, 8, 8)
PAGES = [key for key, _label, _icon in NAV]

# name -> logical available area (Windows taskbar already removed) for the displays under test
SCREENS = {
    "1280x720@100%": QRect(0, 0, 1280, 720 - TASKBAR),
    "1366x768@100%": QRect(0, 0, 1366, 768 - TASKBAR),
    "1920x1080@100%": QRect(0, 0, 1920, 1080 - TASKBAR),
    "1920x1080@125%": QRect(0, 0, 1536, 864 - TASKBAR),
    "1920x1080@150%": QRect(0, 0, 1280, 720 - TASKBAR),
    "1920x1080@200%": QRect(0, 0, 960, 540 - TASKBAR),
    "2560x1440@100%": QRect(0, 0, 2560, 1440 - TASKBAR),
    "1366x768-taskbar-top": QRect(0, TASKBAR, 1366, 768 - TASKBAR),
    "1920x1080-taskbar-left": QRect(TASKBAR + 8, 0, 1920 - TASKBAR - 8, 1080),
}
INTERESTING = (QPushButton, QLabel, QComboBox, QLineEdit)


def settle(qapp: QApplication, rounds: int = 3) -> None:
    for _ in range(rounds):
        qapp.processEvents()


@pytest.fixture
def make_window(qtbot, state, paths, qapp):
    def factory(screen: QRect, margins: FrameMargins = WIN_FRAME) -> MainWindow:
        win = MainWindow(
            state,
            paths,
            load_fonts(),
            mono_family(),
            available_geometry=lambda: screen,
            frame_margins=lambda: margins,
        )
        qtbot.addWidget(win)
        win.show()
        settle(qapp)
        return win

    return factory


def frame_inside(win: MainWindow, screen: QRect) -> bool:
    return Box(screen.x(), screen.y(), screen.width(), screen.height()).contains(win.frame_box())


# -------------------------------------------------------------- the clipping detector
def layout_problems(win: MainWindow, key: str, qapp: QApplication) -> list[str]:
    """Everything that would make ``key`` look cut off, squeezed or needlessly scrollable."""
    win.navigate(key)
    settle(qapp)
    scroller = win.scrollers[key]
    content, viewport = scroller.widget(), scroller.viewport()
    problems: list[str] = []
    need = content.minimumSizeHint()

    if content.height() < need.height():
        problems.append(f"squeezed vertically: {content.height()} < {need.height()}")
    if content.width() < need.width():
        problems.append(f"squeezed horizontally: {content.width()} < {need.width()}")

    v_needed = content.height() > viewport.height()
    h_needed = content.width() > viewport.width()
    if scroller.needs_vertical_scroll() != v_needed:
        problems.append(f"vertical scrollbar state wrong (content needs it: {v_needed})")
    if scroller.needs_horizontal_scroll() != h_needed:
        problems.append(f"horizontal scrollbar state wrong (content needs it: {h_needed})")
    v_bar, h_bar = scroller.verticalScrollBar(), scroller.horizontalScrollBar()
    if v_needed and not v_bar.isVisibleTo(scroller):
        problems.append("content overflows vertically but the scrollbar is not visible")
    if not v_needed and v_bar.isVisibleTo(scroller):
        problems.append("unnecessary vertical scrollbar is visible")
    if h_needed and not h_bar.isVisibleTo(scroller):
        problems.append("content overflows horizontally but the scrollbar is not visible")
    if not h_needed and h_bar.isVisibleTo(scroller):
        problems.append("unnecessary horizontal scrollbar is visible")
    if not v_needed and content.height() < viewport.height():
        problems.append("page does not fill the viewport")

    lowest = rightmost = 0
    for w in content.findChildren(QWidget):
        if not isinstance(w, INTERESTING) or not w.isVisibleTo(content):
            continue
        top_left = w.mapTo(content, QPoint(0, 0))
        rect = QRect(top_left, w.size())
        if not content.rect().contains(rect):
            problems.append(
                f"{type(w).__name__} '{w.objectName() or w.text() if hasattr(w, 'text') else ''}' "
                f"outside page: {rect.getRect()} vs {content.rect().getRect()}"
            )
        lowest, rightmost = max(lowest, rect.bottom()), max(rightmost, rect.right())

    # the bottom of the page must be reachable
    bar = scroller.verticalScrollBar()
    bar.setValue(bar.maximum())
    settle(qapp, 1)
    if lowest - bar.value() >= viewport.height():
        problems.append("bottom content unreachable even when scrolled to the end")
    if bar.maximum() and content.height() - bar.value() != viewport.height():
        problems.append("scrolling does not reach the end of the page")
    bar.setValue(0)
    return problems


def sidebar_problems(win: MainWindow, qapp: QApplication) -> list[str]:
    scroller = win.sidebar_scroll
    inner, viewport = scroller.widget(), scroller.viewport()
    problems: list[str] = []
    if inner.height() < inner.minimumSizeHint().height():
        problems.append("sidebar squeezed")
    if scroller.needs_horizontal_scroll():
        problems.append("sidebar scrolls horizontally")
    bar = scroller.verticalScrollBar()
    bar.setValue(bar.maximum())
    settle(qapp, 1)
    for btn in win.nav_buttons.values():
        r = QRect(btn.mapTo(inner, QPoint(0, 0)), btn.size())
        if (
            r.bottom() - bar.value() >= viewport.height()
            or r.top() - bar.value() < 0
            and bar.maximum() == 0
        ):
            problems.append(f"nav button '{btn.text().strip()}' clipped")
    foot = win.findChild(QLabel, "SidebarFoot")
    if foot is not None:
        fr = QRect(foot.mapTo(inner, QPoint(0, 0)), foot.size())
        if fr.bottom() - bar.value() >= viewport.height():
            problems.append("sidebar footer clipped")
    bar.setValue(0)
    return problems


# ------------------------------------------------------------------ window placement
@pytest.mark.parametrize("screen_name", SCREENS)
def test_every_screen_placement_and_every_page(make_window, qapp, screen_name):
    """One window per simulated display: placement, adaptive minimum, then all pages twice
    (initial size and the smallest the user can drag to) plus the sidebar."""
    screen = SCREENS[screen_name]
    win = make_window(screen)
    report: list[str] = []

    # placement: the whole frame (title bar + borders included) is inside the work area
    frame = win.frame_box()
    if not frame_inside(win, screen):
        report.append(f"frame {frame} not inside {screen.getRect()}")
    if win.geometry().height() + WIN_FRAME.height > screen.height():
        report.append("client + frame is taller than the work area")
    if abs((frame.x - screen.x()) - (screen.right() + 1 - frame.right)) > 2:
        report.append("not centred horizontally")
    if abs((frame.y - screen.y()) - (screen.bottom() + 1 - frame.bottom)) > 2:
        report.append("not centred vertically")

    # adaptive minimum
    room_w, room_h = screen.width() - WIN_FRAME.width, screen.height() - WIN_FRAME.height
    if win.minimumWidth() > room_w or win.minimumHeight() > room_h:
        report.append("minimum size larger than the screen can hold")
    if win.minimumWidth() > win.width() or win.minimumHeight() > win.height():
        report.append("initial size below the minimum")

    # all pages + sidebar at the initial size, then at the minimum size
    for label in ("initial", "minimum"):
        if label == "minimum":
            win.resize(1, 1)
            settle(qapp)
            if (win.width(), win.height()) != (win.minimumWidth(), win.minimumHeight()):
                report.append("window can be dragged below its minimum")
            if not frame_inside(win, screen):
                report.append("minimum-size window leaves the screen")
        report += [f"[{label}] {k}: {p}" for k in PAGES for p in layout_problems(win, k, qapp)]
        report += [f"[{label}] sidebar: {p}" for p in sidebar_problems(win, qapp)]
    assert report == [], "\n".join(report)


@pytest.mark.parametrize("screen_name", ["1920x1080@100%", "1920x1080@125%", "1366x768@100%"])
def test_taskbar_is_never_overlapped(make_window, screen_name):
    screen = SCREENS[screen_name]  # the 40px taskbar sits just below `screen`
    assert make_window(screen).frame_box().bottom <= screen.bottom() + 1


def test_reported_case_1920x1080_at_125_percent_no_longer_overflows(make_window):
    """The original bug: a fixed 1240x800 window plus title bar needed 839px of 824px."""
    screen = SCREENS["1920x1080@125%"]
    win = make_window(screen)
    assert win.frame_box().h < 839  # the old fixed size
    assert win.frame_box().bottom <= screen.bottom() + 1


def test_old_fixed_size_would_have_overflowed_these_screens():
    """Documents the root cause: 1240x800 client (+39px frame) vs real work areas."""
    old_total_h = 800 + WIN_FRAME.height
    overflowing = {n for n, s in SCREENS.items() if old_total_h > s.height() and "left" not in n}
    assert {"1366x768@100%", "1280x720@100%", "1920x1080@125%", "1920x1080@150%"} <= overflowing


def test_roomy_screen_keeps_the_designed_minimum(make_window):
    win = make_window(SCREENS["1920x1080@100%"])
    assert (win.minimumWidth(), win.minimumHeight()) == (980, 640)


# ------------------------------------------------------------------- no clipping, ever
def test_sidebar_scrolls_instead_of_clipping_on_a_very_short_window(make_window, qapp):
    win = make_window(QRect(0, 0, 1280, 300))  # absurdly short work area
    settle(qapp)
    assert win.sidebar_scroll.needs_vertical_scroll()
    assert sidebar_problems(win, qapp) == []
    assert win.sidebar_scroll.width() == win.sidebar_scroll.parentWidget().width() == 228
    # the scrollbar (shown only because the window is so short) narrows the buttons by its width
    bar_width = win.sidebar_scroll.verticalScrollBar().width()
    assert win.nav_buttons["discover"].width() == 228 - 2 * 18 - bar_width


def test_no_scrollbars_at_all_on_a_full_hd_screen(make_window, qapp):
    """Avoid unnecessary scrollbars: when everything fits, nothing scrolls."""
    win = make_window(SCREENS["1920x1080@100%"])
    for page in PAGES:
        win.navigate(page)
        settle(qapp)
        assert not win.scrollers[page].needs_vertical_scroll(), page
        assert not win.scrollers[page].needs_horizontal_scroll(), page
    assert not win.sidebar_scroll.needs_vertical_scroll()
    # with no scrollbar the sidebar is exactly the original design: 228px wide, 192px buttons
    assert win.sidebar_scroll.width() == 228
    assert all(b.width() == 228 - 2 * 18 for b in win.nav_buttons.values())


def test_only_the_tall_settings_page_scrolls_on_1366x768(make_window, qapp):
    win = make_window(SCREENS["1366x768@100%"])
    scrolling = []
    for page in PAGES:
        win.navigate(page)
        settle(qapp)
        if win.scrollers[page].needs_vertical_scroll():
            scrolling.append(page)
        assert not win.scrollers[page].needs_horizontal_scroll(), page
    assert scrolling == ["settings"]


def test_vertical_scrolling_actually_moves_the_content(make_window, qapp):
    win = make_window(SCREENS["1280x720@100%"])
    win.navigate("settings")
    settle(qapp)
    sc = win.scrollers["settings"]
    assert sc.needs_vertical_scroll()
    link = win.pages["settings"].linkedin_btn  # last control on the page
    before = link.mapTo(sc.viewport(), QPoint(0, 0)).y()
    sc.verticalScrollBar().setValue(sc.verticalScrollBar().maximum())
    settle(qapp)
    after = link.mapTo(sc.viewport(), QPoint(0, 0)).y()
    assert after < before
    assert after + link.height() <= sc.viewport().height()  # fully visible after scrolling


# ------------------------------------------------------- natural resizing, all modes
def test_resizing_sweep_keeps_every_page_clean(make_window, qapp):
    win = make_window(SCREENS["1920x1080@100%"])
    sizes = [
        (980, 640),
        (1100, 700),
        (1300, 760),
        (1600, 900),
        (1900, 1000),
        (1200, 1000),
        (990, 650),
    ]
    for width, height in sizes:
        win.resize(width, height)
        settle(qapp)
        for page in PAGES:
            assert layout_problems(win, page, qapp) == [], (page, width, height)
        assert sidebar_problems(win, qapp) == []


def test_discover_card_grows_with_the_window(make_window, qapp):
    win = make_window(SCREENS["1920x1080@100%"])
    win.navigate("discover")
    heights = []
    for h in (700, 800, 900, 1000):
        win.resize(1300, h)
        settle(qapp)
        heights.append(win.pages["discover"].view.height())
    assert heights == sorted(heights) and heights[-1] > heights[0]


def test_content_tracks_viewport_width_when_not_scrolling(make_window, qapp):
    win = make_window(SCREENS["1920x1080@100%"])
    for width in (1000, 1250, 1500):
        win.resize(width, 800)
        settle(qapp)
        for page in PAGES:
            sc = win.scrollers[page]
            win.navigate(page)
            settle(qapp)
            assert sc.widget().width() == sc.viewport().width()


def test_maximised_and_normal_modes(make_window, qapp):
    screen = SCREENS["1366x768@100%"]
    win = make_window(screen)
    normal = win.geometry()
    win.showMaximized()
    settle(qapp, 5)
    assert win.isMaximized()
    for page in PAGES:
        assert layout_problems(win, page, qapp) == [], page
    win.showNormal()
    settle(qapp, 5)
    assert not win.isMaximized()
    assert win.geometry().size() == normal.size()  # restores the planned size
    assert frame_inside(win, screen)
    for page in PAGES:
        assert layout_problems(win, page, qapp) == [], page


def test_refit_leaves_a_maximised_window_alone(make_window, qapp):
    win = make_window(SCREENS["1920x1080@100%"])
    win.showMaximized()
    settle(qapp, 5)
    win.refit_to_screen()
    assert win.isMaximized()


# -------------------------------------------------- moving / changing screens at runtime
def test_window_shrinks_when_moved_to_a_smaller_screen(make_window, qapp):
    current = {"screen": SCREENS["1920x1080@100%"]}
    win = make_window(current["screen"])
    win._available_override = lambda: current["screen"]  # noqa: SLF001 - simulate a new monitor
    big = win.frame_box()
    current["screen"] = SCREENS["1280x720@100%"]
    win.refit_to_screen(move=False)
    settle(qapp)
    assert frame_inside(win, current["screen"])
    assert win.frame_box().w < big.w and win.minimumHeight() <= 720 - TASKBAR - WIN_FRAME.height


def test_taskbar_change_pushes_window_back_inside(make_window, qapp):
    current = {"screen": QRect(0, 0, 1366, 728)}
    win = make_window(current["screen"])
    win._available_override = lambda: current["screen"]  # noqa: SLF001
    current["screen"] = QRect(0, 0, 1366, 600)  # user enlarged the taskbar
    win.refit_to_screen(move=True)
    settle(qapp)
    assert frame_inside(win, current["screen"])


def test_dragging_to_another_screen_never_snaps_a_window_that_already_fits(make_window, qapp):
    screen = SCREENS["1920x1080@100%"]
    win = make_window(screen)
    win.move(win.x() + 120, win.y() - 20)
    before = win.geometry()
    win.refit_to_screen(move=False)
    assert win.geometry() == before


def test_toast_stays_at_the_bottom_when_window_is_resized(make_window, qapp):
    win = make_window(SCREENS["1920x1080@100%"])
    win.state.info("hello")
    settle(qapp)
    root = win.centralWidget()
    win.resize(1400, 900)
    settle(qapp)
    assert win.toast.geometry().bottom() < root.height()
    assert win.toast.geometry().bottom() > root.height() - 60


# ------------------------------------------------------------------ real screen, no seams
def test_default_window_uses_the_real_screen(qtbot, state, paths, qapp):
    win = MainWindow(state, paths, load_fonts(), mono_family())
    qtbot.addWidget(win)
    win.show()
    settle(qapp)
    screen = win.screen().availableGeometry()
    assert Box(screen.x(), screen.y(), screen.width(), screen.height()).contains(win.frame_box())
    for page in PAGES:
        assert layout_problems(win, page, qapp) == [], page


def test_screen_signals_are_wired_for_real_screens(qtbot, state, paths, qapp):
    win = MainWindow(state, paths, load_fonts(), mono_family())
    qtbot.addWidget(win)
    win.show()
    settle(qapp)
    assert win._watched_screen is win.screen()  # noqa: SLF001
    win._on_work_area_changed(QRect())  # noqa: SLF001 - what the taskbar signal triggers
    win._on_screen_changed()  # noqa: SLF001
    screen = win.screen().availableGeometry()
    assert Box(screen.x(), screen.y(), screen.width(), screen.height()).contains(win.frame_box())


# ------------------------------------------------------------- real Qt scale factors
SCALE_PROBE = """
import json, os, sys, tempfile
os.environ["PYJOKES_STUDIO_HOME"] = tempfile.mkdtemp()
from PySide6.QtWidgets import QApplication
from pyjokes_studio.core.catalog import JokeCatalog
from pyjokes_studio.core.paths import resolve_paths
from pyjokes_studio.core.settings import Settings, SettingsStore
from pyjokes_studio.core.storage import Store
from pyjokes_studio.gui.main_window import NAV, MainWindow
from pyjokes_studio.gui.state import AppState
from pyjokes_studio.gui.theme import load_fonts, mono_family
app = QApplication([])
paths = resolve_paths(); paths.ensure()
store = Store.open(paths.database)
state = AppState(JokeCatalog(), store, SettingsStore(paths.settings_file), Settings())
win = MainWindow(state, paths, load_fonts(), mono_family())
win.show()
for _ in range(4): app.processEvents()
screen = win.screen()
avail = screen.availableGeometry()
frame = win.frame_box()
bad = []
for key, _l, _i in NAV:
    win.navigate(key)
    for _ in range(3): app.processEvents()
    sc = win.scrollers[key]; c = sc.widget()
    if c.height() < c.minimumSizeHint().height() or c.width() < c.minimumSizeHint().width():
        bad.append(key)
print(json.dumps({"dpr": screen.devicePixelRatio(), "avail": [avail.width(), avail.height()],
    "inside": avail.contains(win.geometry()), "frame": [frame.x, frame.y, frame.w, frame.h],
    "min": [win.minimumWidth(), win.minimumHeight()], "squeezed": bad}))
"""


@pytest.mark.parametrize("factor", ["1", "1.25", "1.5", "2"])
def test_real_qt_scale_factors_100_125_150_200_percent(factor, tmp_path):
    env = {
        **os.environ,
        "QT_QPA_PLATFORM": "offscreen",
        "QT_SCALE_FACTOR": factor,
        "PYTHONPATH": str(ROOT / "src"),
    }
    out = subprocess.run(  # noqa: S603 - fixed arguments, test-only
        [sys.executable, "-c", SCALE_PROBE],
        capture_output=True,
        text=True,
        env=env,
        timeout=120,
        check=True,
    )
    result = json.loads(out.stdout.strip().splitlines()[-1])
    assert result["dpr"] == pytest.approx(float(factor))
    assert result["inside"], result
    assert result["squeezed"] == [], result
    assert result["min"][0] <= result["avail"][0] and result["min"][1] <= result["avail"][1]


# -------------------------------------------------------- combo box responsive helpers
def test_combo_keeps_preferred_width_but_can_shrink(qapp):
    combo = ChevronCombo()
    for text in ("C / C++ / Java / JS / Go / Rust  //", "Python / Shell / YAML  #"):
        combo.addItem(text)
    plain = QComboBox()
    for i in range(combo.count()):
        plain.addItem(combo.itemText(i))
    assert combo.sizeHint() == plain.sizeHint()  # appearance unchanged
    assert combo.minimumSizeHint().width() <= ChevronCombo.MIN_WIDTH < combo.sizeHint().width()


def _wheel(widget: QWidget) -> QWheelEvent:
    return QWheelEvent(
        QPointF(5, 5),
        QPointF(5, 5),
        QPoint(0, 0),
        QPoint(0, -120),
        Qt.MouseButton.NoButton,
        Qt.KeyboardModifier.NoModifier,
        Qt.ScrollPhase.NoScrollPhase,
        False,
    )


def test_wheel_over_unfocused_combo_scrolls_the_page_not_the_value(qapp, monkeypatch):
    combo = ChevronCombo()
    combo.addItems(["a", "b", "c"])
    assert combo.focusPolicy() == Qt.FocusPolicy.StrongFocus
    monkeypatch.setattr(combo, "hasFocus", lambda: False)
    event = _wheel(combo)
    QApplication.sendEvent(combo, event)
    assert combo.currentIndex() == 0 and not event.isAccepted()
    monkeypatch.setattr(combo, "hasFocus", lambda: True)
    QApplication.sendEvent(combo, _wheel(combo))
    assert combo.currentIndex() == 1  # a focused combo still responds to the wheel


def test_page_scroll_areas_style_and_structure(make_window):
    win = make_window(SCREENS["1920x1080@100%"])
    assert set(win.scrollers) == set(PAGES)
    for page, sc in win.scrollers.items():
        assert sc.objectName() == "PageScroll" and sc.widgetResizable()
        assert sc.frameShape() == QFrame.Shape.NoFrame
        assert sc.widget() is win.pages[page]
    assert win.sidebar_scroll.objectName() == "SidebarScroll"
    assert win.sidebar_scroll.horizontalScrollBarPolicy() == Qt.ScrollBarPolicy.ScrollBarAlwaysOff
    assert win.current_page() is win.pages["discover"]


def test_settings_roundtrip_is_unaffected_by_scrolling_containers(make_window, qapp):
    win = make_window(SCREENS["1280x720@100%"])
    win.navigate("settings")
    page = win.pages["settings"]
    page.theme_combo.setCurrentIndex(page.theme_combo.findData("light"))
    page.theme_combo.activated.emit(0)
    assert win.state.settings.theme == "light"
    assert isinstance(win.state.settings, Settings) and isinstance(
        win.state.settings_store, SettingsStore
    )
    assert isinstance(win.state, AppState)


# ------------------------------------------- negative controls: the detectors can fail
def test_control_the_original_fixed_size_is_detected_as_overflowing(
    qtbot, state, paths, qapp, monkeypatch
):
    """Re-create the pre-fix behaviour (fixed 1240x800, min 980x640) and expect a failure."""

    def old_behaviour(self: MainWindow) -> None:
        self.setMinimumSize(980, 640)
        self.resize(1240, 800)

    monkeypatch.setattr(MainWindow, "_place_initially", old_behaviour)
    screen = SCREENS["1920x1080@125%"]  # the reporter's most likely setup: 1536x824 work area
    win = MainWindow(
        state, paths, load_fonts(), mono_family(),
        available_geometry=lambda: screen, frame_margins=lambda: WIN_FRAME,
    )  # fmt: skip
    qtbot.addWidget(win)
    win.show()
    settle(qapp)
    assert not frame_inside(win, screen)
    # wherever it is placed, a 839px-tall frame cannot fit an 824px work area
    assert win.frame_box().h == 800 + WIN_FRAME.height > screen.height()


def test_control_squeezed_page_is_reported(make_window, qapp):
    win = make_window(SCREENS["1920x1080@100%"])
    win.navigate("settings")
    settle(qapp)
    assert layout_problems(win, "settings", qapp) == []
    win.scrollers["settings"].setWidgetResizable(False)  # old behaviour: no min-size protection
    win.pages["settings"].resize(900, 400)  # far below the page's 699px minimum
    settle(qapp)
    problems = layout_problems(win, "settings", qapp)
    assert any("squeezed vertically" in p for p in problems)


def test_control_hidden_scrollbar_is_reported(make_window, qapp):
    win = make_window(SCREENS["1280x720@100%"])
    win.navigate("settings")
    settle(qapp)
    sc = win.scrollers["settings"]
    assert sc.needs_vertical_scroll() and layout_problems(win, "settings", qapp) == []
    sc.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)  # user could not scroll
    settle(qapp)
    assert any("scrollbar is not visible" in p for p in layout_problems(win, "settings", qapp))


def test_control_unnecessary_scrollbar_is_reported(make_window, qapp):
    win = make_window(SCREENS["1920x1080@100%"])
    win.navigate("discover")
    settle(qapp)
    sc = win.scrollers["discover"]
    assert layout_problems(win, "discover", qapp) == []
    sc.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOn)  # needless scrollbar
    settle(qapp)
    assert any(
        "unnecessary vertical scrollbar" in p for p in layout_problems(win, "discover", qapp)
    )


def test_control_clipped_sidebar_is_reported(make_window, qapp):
    win = make_window(SCREENS["1920x1080@100%"])
    assert sidebar_problems(win, qapp) == []
    win.sidebar_scroll.widget().setFixedHeight(120)  # squash the navigation
    settle(qapp)
    assert sidebar_problems(win, qapp) != []


# ----------------------------------------- the lists inside the browser pages (found in audit)
@pytest.mark.parametrize("page", ["library", "favourites", "history"])
def test_joke_lists_never_show_a_needless_horizontal_scrollbar(qtbot, qapp, paths, store, page):
    """Regression: the lists showed a stray horizontal scrollbar (unstyled and white in the
    original app) because rows were sized to the full width, ignoring the vertical scrollbar.
    Uses the real 283-joke catalogue so the vertical scrollbar really appears."""
    from pyjokes_studio.core.catalog import JokeCatalog

    catalog = JokeCatalog()
    real_state = AppState(catalog, store, SettingsStore(paths.settings_file), Settings())
    win = MainWindow(
        real_state,
        paths,
        load_fonts(),
        mono_family(),
        available_geometry=lambda: SCREENS["1920x1080@100%"],
        frame_margins=lambda: WIN_FRAME,
    )
    qtbot.addWidget(win)
    win.show()
    for joke in catalog.jokes("en", "neutral")[:6]:
        store.add_favourite(joke)
        store.record_view(joke)
    for width, height in ((1000, 700), (1280, 800), (1700, 950)):
        win.resize(width, height)
        win.navigate(page)
        settle(qapp)
        view = win.pages[page].list
        assert view.count() > 0
        assert not view.horizontalScrollBar().isVisibleTo(view), (page, width)
    if page == "library":
        assert view.verticalScrollBar().isVisibleTo(view)  # the scenario really had a v-scrollbar


def test_current_page_rejects_foreign_widgets(make_window):
    win = make_window(SCREENS["1920x1080@100%"])
    stranger = QWidget()
    win.stack.addWidget(stranger)
    win.stack.setCurrentWidget(stranger)
    with pytest.raises(RuntimeError, match="unexpected widget"):
        win.current_page()
