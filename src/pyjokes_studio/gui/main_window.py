"""Top-level window: sidebar navigation, pages, shortcuts and toasts."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import asdict

from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication, QKeySequence, QShortcut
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
from pyjokes_studio.gui.pages.browser import BrowserPage
from pyjokes_studio.gui.pages.daily import DailyPage
from pyjokes_studio.gui.pages.discover import DiscoverPage
from pyjokes_studio.gui.pages.settings import SettingsPage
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
    def __init__(self, state: AppState, paths: AppPaths, sans: str, mono: str) -> None:
        super().__init__()
        self.state = state
        self._sans, self._mono = sans, mono
        self.setWindowTitle(APP_NAME)
        self.resize(1240, 800)
        self.setMinimumSize(980, 640)

        root = QWidget()
        root.setObjectName("Root")
        self.setCentralWidget(root)
        layout = QHBoxLayout(root)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        sidebar = QWidget()
        sidebar.setObjectName("Sidebar")
        sidebar.setFixedWidth(228)
        sl = QVBoxLayout(sidebar)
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
            self.stack.addWidget(self.pages[key])
            bind_shortcut(self, f"Ctrl+{i + 1}", self._nav_handler(key))
        sl.addStretch(1)
        sl.addWidget(labelled(f"v{__version__}  ·  MIT", "SidebarFoot"))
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

    # --------------------------------------------------------------- navigation
    def _nav_handler(self, key: str) -> Callable[[], None]:
        return lambda: self.navigate(key)

    def navigate(self, key: str) -> None:
        page = self.pages[key]
        self.stack.setCurrentWidget(page)
        self.nav_buttons[key].setChecked(True)
        if isinstance(page, DiscoverPage):
            page.ensure_joke()
        elif isinstance(page, DailyPage):
            page.refresh()
        elif isinstance(page, BrowserPage):
            page.reload()

    def current_key(self) -> str:
        current = self.stack.currentWidget()
        return next(k for k, w in self.pages.items() if w is current)

    def _new_joke(self) -> None:
        page = self.stack.currentWidget()
        if isinstance(page, DiscoverPage):
            page.new_joke()
        else:
            self.navigate("discover")
            self.pages["discover"].new_joke()  # type: ignore[attr-defined]

    def _favourite(self) -> None:
        self._current_view_call("toggle_favourite")

    def _current_view_call(self, method: str) -> None:
        view = getattr(self.stack.currentWidget(), "view", None)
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
