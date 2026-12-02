"""Joke of the day plus personal statistics."""

from __future__ import annotations

import datetime as dt

from PySide6.QtWidgets import QHBoxLayout, QVBoxLayout, QWidget

from pyjokes_studio.core.errors import StudioError
from pyjokes_studio.gui.state import AppState
from pyjokes_studio.gui.widgets import JokeView, StatTile, page_header


class DailyPage(QWidget):
    def __init__(self, state: AppState, today: dt.date | None = None) -> None:
        super().__init__()
        self.setObjectName("Page")
        self.state = state
        self._today = today
        self._recorded: set[tuple[str, str, str | None]] = set()

        root = QVBoxLayout(self)
        root.setContentsMargins(40, 34, 40, 30)
        root.setSpacing(20)
        header, self.subtitle = page_header("Joke of the day", "")
        root.addLayout(header)

        self.view = JokeView(state)
        root.addWidget(self.view, 1)

        tiles = QHBoxLayout()
        tiles.setSpacing(14)
        self.streak = StatTile("Day streak")
        self.seen = StatTile("Jokes seen")
        self.favs = StatTile("Favourites")
        self.library = StatTile("In library")
        for tile in (self.streak, self.seen, self.favs, self.library):
            tiles.addWidget(tile)
        root.addLayout(tiles)

        state.history_changed.connect(self.refresh_stats)
        state.favourites_changed.connect(self.refresh_stats)
        state.settings_changed.connect(self.refresh)

    def today(self) -> dt.date:
        return self._today or dt.date.today()

    def refresh(self) -> None:
        s = self.state.settings
        day = self.today()
        self.subtitle.setText(day.strftime("%A, %d %B %Y") + " · the same joke for everyone today")
        try:
            joke = self.state.catalog.daily(day, s.language, s.category_filter)
        except StudioError as exc:
            self.state.report(exc, "daily")
            self.view.set_joke(None, exc.user_message)
            return
        self.view.set_joke(joke)
        key = (day.isoformat(), s.language, s.category_filter)
        if key not in self._recorded:
            self._recorded.add(key)
            self.state.record_view(joke)
        self.refresh_stats()

    def refresh_stats(self) -> None:
        s = self.state.settings
        try:
            stats = self.state.store.stats()
            size = len(self.state.catalog.jokes(s.language, s.category_filter))
        except StudioError as exc:
            self.state.report(exc, "stats")
            return
        self.streak.set_value(stats.streak_days)
        self.seen.set_value(stats.jokes_seen)
        self.favs.set_value(stats.favourites)
        self.library.set_value(size)
