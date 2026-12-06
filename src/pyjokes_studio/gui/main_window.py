"""Top-level window: sidebar navigation, pages, shortcuts and toasts."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import asdict

from PySide6.QtCore import QRect, Qt, QTimer
from PySide6.QtGui import (
    QCursor,
    QGuiApplication,
    QKeySequence,
    QResizeEvent,
    QScreen,
    QShortcut,
    QShowEvent,
)
from PySide6.QtWidgets import (
    QApplication,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from pyjokes_studio import APP_NAME, __version__
from pyjokes_studio.core.paths import AppPaths
from pyjokes_studio.gui.geometry import (
    Box,
    FrameMargins,
    adaptive_minimum,
    client_of,
    fit_frame,
    frame_of,
    plan_window,
)
from pyjokes_studio.gui.pages.browser import BrowserPage
from pyjokes_studio.gui.pages.daily import DailyPage
from pyjokes_studio.gui.pages.discover import DiscoverPage
from pyjokes_studio.gui.pages.settings import SettingsPage
from pyjokes_studio.gui.scroll import ScrollPage
from pyjokes_studio.gui.state import AppState
from pyjokes_studio.gui.theme import apply_theme, palette_for
from pyjokes_studio.gui.widgets import StudioButton, Toast, labelled

NAV = (
    ("discover", "Discover", "spark"),
    ("daily", "Daily", "calendar"),
    ("library", "Library", "grid"),
    ("favourites", "Favourites", "star"),
    ("history", "History", "clock"),
    ("settings", "Settings", "sliders"),
)


def system_is_dark() -> bool:
    hints = QGuiApplication.styleHints()
    return hints is not None and hints.colorScheme() == Qt.ColorScheme.Dark


def bind_shortcut(owner: QWidget, sequence: str, callback: Callable[[], None]) -> QShortcut:
    shortcut = QShortcut(QKeySequence(sequence), owner)
    shortcut.activated.connect(callback)
    return shortcut


class MainWindow(QMainWindow):
    """Main window.

    ``available_geometry`` / ``frame_margins`` are optional test seams that replace the real
    screen and window-frame lookups, so any display (size, taskbar position, scaling) can be
    simulated. In production both are left at ``None``.
    """

    def __init__(
        self,
        state: AppState,
        paths: AppPaths,
        sans: str,
        mono: str,
        *,
        available_geometry: Callable[[], QRect] | None = None,
        frame_margins: Callable[[], FrameMargins] | None = None,
    ) -> None:
        super().__init__()
        self.state = state
        self._sans, self._mono = sans, mono
        self._available_override = available_geometry
        self._frame_override = frame_margins
        self._watched_screen: QScreen | None = None
        self._placed = False
        self.setWindowTitle(APP_NAME)

        root = QWidget()
        root.setObjectName("Root")
        self.setCentralWidget(root)
        layout = QHBoxLayout(root)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        sidebar = QWidget()
        sidebar.setObjectName("Sidebar")
        sidebar.setFixedWidth(228)
        # The navigation lives in a scroll area so it can never be clipped on very short
        # screens. The area is transparent and full-width, so the layout (and the sidebar's own
        # right border) look exactly as they did before scrolling was added.
        sidebar_outer = QVBoxLayout(sidebar)
        sidebar_outer.setContentsMargins(0, 0, 0, 0)
        sidebar_inner = QWidget()
        sidebar_inner.setObjectName("SidebarInner")
        sl = QVBoxLayout(sidebar_inner)
        sl.setContentsMargins(18, 24, 18, 18)
        sl.setSpacing(4)
        brand = QHBoxLayout()
        mark = labelled(">_", "BrandMark")
        mark.setFixedSize(40, 40)
        mark.setAlignment(Qt.AlignmentFlag.AlignCenter)
        names = QVBoxLayout()
        names.setSpacing(0)
        names.addWidget(labelled("PyJokes", "BrandName"))
        names.addWidget(labelled("STUDIO", "BrandSub"))
        brand.addWidget(mark)
        brand.addSpacing(6)
        brand.addLayout(names)
        brand.addStretch(1)
        sl.addLayout(brand)
        sl.addSpacing(22)

        self.stack = QStackedWidget()
        self.scrollers: dict[str, ScrollPage] = {}
        self.pages: dict[str, QWidget] = {
            "discover": DiscoverPage(state),
            "daily": DailyPage(state),
            "library": BrowserPage(state, "library"),
            "favourites": BrowserPage(state, "favourites"),
            "history": BrowserPage(state, "history"),
            "settings": SettingsPage(state, paths),
        }
        self.nav_buttons: dict[str, StudioButton] = {}
        for i, (key, label, icon) in enumerate(NAV):
            btn = StudioButton(f"  {label}", icon, "nav")
            btn.setCheckable(True)
            btn.setAutoExclusive(True)
            btn.setToolTip(f"{label} (Ctrl+{i + 1})")
            btn.clicked.connect(self._nav_handler(key))
            sl.addWidget(btn)
            self.nav_buttons[key] = btn
            self.scrollers[key] = ScrollPage(self.pages[key])
            self.stack.addWidget(self.scrollers[key])
            bind_shortcut(self, f"Ctrl+{i + 1}", self._nav_handler(key))
        sl.addStretch(1)
        sl.addWidget(labelled(f"v{__version__}  ·  MIT", "SidebarFoot"))
        self.sidebar_scroll = ScrollPage(
            sidebar_inner, object_name="SidebarScroll", horizontal=False
        )
        sidebar_outer.addWidget(self.sidebar_scroll)
        layout.addWidget(sidebar)
        layout.addWidget(self.stack, 1)

        self.toast = Toast(root)
        state.notify.connect(self.toast.show_message)
        state.theme_changed.connect(self.apply_theme)
        hints = QGuiApplication.styleHints()
        if hints is not None:
            hints.colorSchemeChanged.connect(lambda *_: self._on_system_scheme())

        bind_shortcut(self, "Ctrl+N", self._new_joke)
        bind_shortcut(self, "Ctrl+D", self._favourite)
        bind_shortcut(self, "Ctrl+J", lambda: self._current_view_call("copy_joke"))
        bind_shortcut(self, "Ctrl+Shift+J", lambda: self._current_view_call("copy_comment"))

        self.apply_theme()
        self.navigate("discover")
        self._place_initially()

    # ----------------------------------------------------- size, position, screens
    def available_geometry(self) -> Box:
        """Usable area of the relevant screen: the desktop minus taskbar/dock/menu bar."""
        if self._available_override is not None:
            rect = self._available_override()
        else:
            screen = self._target_screen()
            rect = screen.availableGeometry() if screen is not None else QRect(0, 0, 1280, 720)
        return Box(rect.x(), rect.y(), rect.width(), rect.height())

    def _target_screen(self) -> QScreen | None:
        if self.isVisible() and self.screen() is not None:
            return self.screen()
        return QGuiApplication.screenAt(QCursor.pos()) or QGuiApplication.primaryScreen()

    def frame_margins(self) -> FrameMargins:
        """Title-bar/border thickness as reported by the window system (0 when unknown)."""
        if self._frame_override is not None:
            return self._frame_override()
        handle = self.windowHandle()
        if handle is None:
            return FrameMargins()
        m = handle.frameMargins()
        return FrameMargins(m.left(), m.top(), m.right(), m.bottom())

    def frame_box(self) -> Box:
        g = self.geometry()
        return frame_of(Box(g.x(), g.y(), g.width(), g.height()), self.frame_margins())

    def content_width(self) -> int:
        """Window width at which the sidebar and widest page fit without horizontal scrolling."""
        widest = max(page.minimumSizeHint().width() for page in self.pages.values())
        sidebar = self.sidebar_scroll.parentWidget()
        return (sidebar.width() if sidebar else 0) + widest + self._scrollbar_allowance()

    @staticmethod
    def _scrollbar_allowance() -> int:
        """Room for a vertical scrollbar, which narrows the viewport when it appears."""
        return 14

    def _apply_client(self, client: Box) -> None:
        self.setGeometry(client.x, client.y, client.w, client.h)

    def _place_initially(self) -> None:
        """Size (~90 % of the available area), centre and constrain the window pre-show."""
        self.winId()  # create the native window now so the real frame margins are known
        plan = plan_window(self.available_geometry(), self.frame_margins(), self.content_width())
        self.setMinimumSize(*plan.minimum)
        self._apply_client(plan.client)
        self._placed = True
        self._watch_screen()

    def refit_to_screen(self, *, move: bool = True) -> None:
        """Re-apply the screen constraints (screen switched, taskbar moved or resized, DPI change).

        The adaptive minimum is always updated. A normal window is shrunk/shifted back inside the
        available area; with ``move=False`` it is only shrunk when it has become larger than the
        screen, so dragging a window between monitors is never fought.
        """
        available = self.available_geometry()
        margins = self.frame_margins()
        self.setMinimumSize(*adaptive_minimum(available, margins, self.content_width()))
        if self.isMaximized() or self.isFullScreen():
            return
        frame = self.frame_box()
        if not move and frame.w <= available.w and frame.h <= available.h:
            return
        fitted = fit_frame(frame, available)
        if fitted != frame:
            self._apply_client(client_of(fitted, margins))

    def showEvent(self, event: QShowEvent) -> None:  # noqa: N802 - Qt API
        super().showEvent(event)
        if self._placed:
            self._placed = False
            # Native frame margins can differ from the pre-show estimate: verify once shown.
            QTimer.singleShot(0, self.refit_to_screen)

    def _watch_screen(self) -> None:
        """Follow screen changes (monitor switch, DPI change) and work-area changes (taskbar)."""
        if self._available_override is not None:
            return
        handle = self.windowHandle()
        if handle is not None:
            handle.screenChanged.connect(lambda _s: self._on_screen_changed())
        self._on_screen_changed()

    def _on_screen_changed(self) -> None:
        screen = self.screen()
        if screen is not self._watched_screen:
            if self._watched_screen is not None:
                self._watched_screen.availableGeometryChanged.disconnect(self._on_work_area_changed)
            self._watched_screen = screen
            if screen is not None:
                screen.availableGeometryChanged.connect(self._on_work_area_changed)
        self.refit_to_screen(move=False)

    def _on_work_area_changed(self, _rect: QRect) -> None:
        self.refit_to_screen(move=True)

    def resizeEvent(self, event: QResizeEvent) -> None:  # noqa: N802 - Qt API
        super().resizeEvent(event)
        if self.toast.isVisible():
            self.toast.reposition()

    # --------------------------------------------------------------- navigation
    def _nav_handler(self, key: str) -> Callable[[], None]:
        return lambda: self.navigate(key)

    def navigate(self, key: str) -> None:
        page = self.pages[key]
        self.stack.setCurrentWidget(self.scrollers[key])
        self.nav_buttons[key].setChecked(True)
        if isinstance(page, DiscoverPage):
            page.ensure_joke()
        elif isinstance(page, DailyPage):
            page.refresh()
        elif isinstance(page, BrowserPage):
            page.reload()

    def current_page(self) -> QWidget:
        """The page widget currently shown (not its scroll container)."""
        scroller = self.stack.currentWidget()
        widget = scroller.widget() if isinstance(scroller, ScrollPage) else None
        if widget is None:  # defensive: only ScrollPage containers are ever added to the stack
            raise RuntimeError("the page stack contains an unexpected widget")
        return widget

    def current_key(self) -> str:
        current = self.current_page()
        return next(k for k, w in self.pages.items() if w is current)

    def _new_joke(self) -> None:
        page = self.current_page()
        if isinstance(page, DiscoverPage):
            page.new_joke()
        else:
            self.navigate("discover")
            self.pages["discover"].new_joke()  # type: ignore[attr-defined]

    def _favourite(self) -> None:
        self._current_view_call("toggle_favourite")

    def _current_view_call(self, method: str) -> None:
        view = getattr(self.current_page(), "view", None)
        if view is not None:
            getattr(view, method)()

    # -------------------------------------------------------------------- theme
    def _on_system_scheme(self) -> None:
        if self.state.settings.theme == "system":
            self.apply_theme()

    def apply_theme(self) -> None:
        palette = palette_for(self.state.settings.theme, system_is_dark())
        self.state.palette = palette
        self.setProperty("studio_palette", asdict(palette))
        app = QApplication.instance()
        if isinstance(app, QApplication):
            apply_theme(app, palette, self._sans, self._mono)
        for btn in self.findChildren(StudioButton):
            btn.refresh_icon()
        self.update()
        for combo in self.findChildren(QWidget):
            if combo.metaObject().className() == "ChevronCombo":
                combo.update()
        for label in self.findChildren(QLabel):
            label.update()
