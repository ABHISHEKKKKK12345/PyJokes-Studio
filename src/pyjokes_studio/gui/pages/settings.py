"""Settings, data locations and about."""

from __future__ import annotations

import platform
from pathlib import Path

from PySide6 import __version__ as pyside_version
from PySide6.QtCore import QSignalBlocker, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QFormLayout, QFrame, QHBoxLayout, QVBoxLayout, QWidget

from pyjokes_studio import APP_NAME, OWNER_LINKEDIN, OWNER_NAME, __version__
from pyjokes_studio.core.catalog import CATEGORIES
from pyjokes_studio.core.comment import STYLES
from pyjokes_studio.core.paths import AppPaths
from pyjokes_studio.gui.state import AppState
from pyjokes_studio.gui.widgets import (
    CATEGORY_LABELS,
    ChevronCombo,
    StudioButton,
    labelled,
    page_header,
)


def _pyjokes_version() -> str:
    try:
        from importlib.metadata import version

        return version("pyjokes")
    except Exception:  # noqa: BLE001 - purely informational
        return "unknown"


class SettingsPage(QWidget):
    def __init__(self, state: AppState, paths: AppPaths) -> None:
        super().__init__()
        self.setObjectName("Page")
        self.state = state
        self.paths = paths

        root = QVBoxLayout(self)
        root.setContentsMargins(40, 34, 40, 30)
        root.setSpacing(18)
        header, _ = page_header("Settings", "Preferences are saved automatically.")
        root.addLayout(header)

        card = QFrame()
        card.setObjectName("Tile")
        form = QFormLayout(card)
        form.setContentsMargins(24, 20, 24, 20)
        form.setVerticalSpacing(14)
        form.setHorizontalSpacing(28)

        self.theme_combo = ChevronCombo()
        for key, label in (("dark", "Dark"), ("light", "Light"), ("system", "Follow system")):
            self.theme_combo.addItem(label, key)
        self.language_combo = ChevronCombo()
        for lang in state.catalog.languages():
            self.language_combo.addItem(lang.name, lang.code)
        self.category_combo = ChevronCombo()
        self.category_combo.addItem("All categories", "all")
        for key in CATEGORIES:
            self.category_combo.addItem(CATEGORY_LABELS[key], key)
        self.style_combo = ChevronCombo()
        for key, style in STYLES.items():
            self.style_combo.addItem(style.label, key)
        form.addRow("Theme", self.theme_combo)
        form.addRow("Default language", self.language_combo)
        form.addRow("Default category", self.category_combo)
        form.addRow("Comment style", self.style_combo)
        root.addWidget(card)

        data = QFrame()
        data.setObjectName("Tile")
        dl = QVBoxLayout(data)
        dl.setContentsMargins(24, 18, 24, 18)
        dl.addWidget(labelled("Your data", "SectionTitle"))
        self.data_label = labelled(f"Data: {paths.data_dir}", "Muted", wrap=True)
        self.log_label = labelled(f"Logs: {paths.log_dir}", "Muted", wrap=True)
        dl.addWidget(self.data_label)
        dl.addWidget(self.log_label)
        row = QHBoxLayout()
        self.open_data = StudioButton("Open data folder", "folder")
        self.open_data.clicked.connect(lambda: self.open_path(self.paths.data_dir))
        self.open_logs = StudioButton("Open log folder", "folder")
        self.open_logs.clicked.connect(lambda: self.open_path(self.paths.log_dir))
        row.addWidget(self.open_data)
        row.addWidget(self.open_logs)
        row.addStretch(1)
        dl.addLayout(row)
        root.addWidget(data)

        about = QFrame()
        about.setObjectName("Tile")
        al = QVBoxLayout(about)
        al.setContentsMargins(24, 18, 24, 18)
        al.addWidget(labelled(f"{APP_NAME} {__version__}", "SectionTitle"))
        al.addWidget(labelled(f"Created and maintained by {OWNER_NAME}  ·  MIT licence", "Muted"))
        self.env_label = labelled(
            f"Python {platform.python_version()} · PySide6 {pyside_version} · "
            f"pyjokes {_pyjokes_version()} · {platform.system()} {platform.machine()}",
            "Muted",
            wrap=True,
        )
        al.addWidget(self.env_label)
        self.linkedin_btn = StudioButton("Owner on LinkedIn", "external")
        self.linkedin_btn.clicked.connect(self.open_linkedin)
        link_row = QHBoxLayout()
        link_row.addWidget(self.linkedin_btn)
        link_row.addStretch(1)
        al.addLayout(link_row)
        root.addWidget(about)
        root.addStretch(1)

        self.theme_combo.activated.connect(lambda: self._apply("theme", self.theme_combo))
        self.language_combo.activated.connect(lambda: self._apply("language", self.language_combo))
        self.category_combo.activated.connect(lambda: self._apply("category", self.category_combo))
        self.style_combo.activated.connect(lambda: self._apply("comment_style", self.style_combo))
        state.settings_changed.connect(self.sync)
        self.sync()

    def _apply(self, field: str, combo: ChevronCombo) -> None:
        self.state.update_settings(**{field: str(combo.currentData())})

    def sync(self) -> None:
        s = self.state.settings
        for combo, value in (
            (self.theme_combo, s.theme),
            (self.language_combo, s.language),
            (self.category_combo, s.category),
            (self.style_combo, s.comment_style),
        ):
            idx = combo.findData(value)
            if idx >= 0:
                with QSignalBlocker(combo):
                    combo.setCurrentIndex(idx)

    def open_path(self, path: Path) -> None:
        try:
            path.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            self.state.notify.emit(f"Cannot access folder: {exc.strerror or exc}", "error")
            return
        if not QDesktopServices.openUrl(QUrl.fromLocalFile(str(path))):
            self.state.notify.emit("Your system could not open that folder.", "error")

    def open_linkedin(self) -> None:
        if not QDesktopServices.openUrl(QUrl(OWNER_LINKEDIN)):
            self.state.notify.emit(f"Could not open a browser. Visit {OWNER_LINKEDIN}", "error")


__all__ = ["SettingsPage"]
