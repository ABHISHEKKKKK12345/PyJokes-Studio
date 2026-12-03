"""Shared application state: services plus Qt signals that keep pages in sync."""

from __future__ import annotations

import logging

from PySide6.QtCore import QObject, Signal
from PySide6.QtGui import QGuiApplication

from pyjokes_studio.core.catalog import JokeCatalog
from pyjokes_studio.core.comment import format_as_comment
from pyjokes_studio.core.errors import StudioError
from pyjokes_studio.core.models import Joke
from pyjokes_studio.core.settings import Settings, SettingsStore
from pyjokes_studio.core.storage import Store
from pyjokes_studio.gui.theme import DARK, Palette

log = logging.getLogger(__name__)


class AppState(QObject):
    """Owns services; pages talk to it rather than to each other."""

    favourites_changed = Signal()
    history_changed = Signal()
    settings_changed = Signal()
    theme_changed = Signal()
    notify = Signal(str, str)  # message, level ("info" | "error")

    def __init__(
        self,
        catalog: JokeCatalog,
        store: Store,
        settings_store: SettingsStore,
        settings: Settings,
    ) -> None:
        super().__init__()
        self.catalog = catalog
        self.store = store
        self.settings_store = settings_store
        self.settings = settings
        self.palette: Palette = DARK

    # ---------------------------------------------------------------- feedback
    def report(self, exc: StudioError, context: str = "") -> None:
        log.error("%s: %s", context or "Operation failed", exc, exc_info=exc)
        self.notify.emit(exc.user_message, "error")

    def info(self, message: str) -> None:
        self.notify.emit(message, "info")

    # --------------------------------------------------------------- favourites
    def is_favourite(self, joke: Joke) -> bool:
        try:
            return self.store.is_favourite(joke.id)
        except StudioError as exc:
            self.report(exc, "is_favourite")
            return False

    def toggle_favourite(self, joke: Joke) -> bool:
        """Flip favourite status. Returns the new status (unchanged on failure)."""
        try:
            if self.store.is_favourite(joke.id):
                self.store.remove_favourite(joke.id)
                self.info("Removed from favourites")
                state = False
            else:
                self.store.add_favourite(joke)
                self.info("Saved to favourites")
                state = True
        except StudioError as exc:
            self.report(exc, "toggle_favourite")
            return self.is_favourite(joke)
        self.favourites_changed.emit()
        return state

    # ------------------------------------------------------------------ history
    def record_view(self, joke: Joke) -> None:
        try:
            self.store.record_view(joke)
        except StudioError as exc:
            self.report(exc, "record_view")
            return
        self.history_changed.emit()

    # ---------------------------------------------------------------- clipboard
    def copy_joke(self, joke: Joke) -> None:
        self._copy(joke.text, "Joke copied to clipboard")

    def copy_comment(self, joke: Joke, style: str | None = None) -> None:
        key = style or self.settings.comment_style
        self._copy(format_as_comment(joke.text, key), "Copied as code comment")

    def _copy(self, text: str, message: str) -> None:
        clipboard = QGuiApplication.clipboard()
        if clipboard is None:  # pragma: no cover - headless platforms without clipboard
            self.notify.emit("Clipboard is not available on this system.", "error")
            return
        clipboard.setText(text)
        self.info(message)

    # ----------------------------------------------------------------- settings
    def update_settings(self, **changes: str) -> None:
        """Apply, validate and persist settings changes; always keeps the app usable."""
        codes: set[str] | None
        try:
            codes = {lang.code for lang in self.catalog.languages()}
        except StudioError as exc:
            self.report(exc, "update_settings")
            codes = None
        new = self.settings.with_changes(**changes).validated(codes)
        if new == self.settings:
            return
        theme_changed = new.theme != self.settings.theme
        self.settings = new
        try:
            self.settings_store.save(new)
        except StudioError as exc:
            self.report(exc, "save settings")
        self.settings_changed.emit()
        if theme_changed:
            self.theme_changed.emit()
