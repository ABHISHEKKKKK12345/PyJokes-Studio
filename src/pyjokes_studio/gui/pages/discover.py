"""Discover: an endless, repeat-averse stream of jokes with back navigation."""

from __future__ import annotations

import random

from PySide6.QtCore import QSignalBlocker
from PySide6.QtWidgets import QHBoxLayout, QVBoxLayout, QWidget

from pyjokes_studio.core.errors import StudioError
from pyjokes_studio.core.models import Joke
from pyjokes_studio.gui.state import AppState
from pyjokes_studio.gui.widgets import (
    CATEGORY_LABELS,
    ChevronCombo,
    JokeView,
    StudioButton,
    labelled,
    page_header,
)

RECENT_WINDOW = 25


class DiscoverPage(QWidget):
    def __init__(self, state: AppState, rng: random.Random | None = None) -> None:
        super().__init__()
        self.setObjectName("Page")
        self.state = state
        self._rng = rng
        self._trail: list[Joke] = []
        self._pos = -1

        root = QVBoxLayout(self)
        root.setContentsMargins(40, 34, 40, 30)
        root.setSpacing(20)

        top = QHBoxLayout()
        header, _ = page_header("Discover", "Fresh programming humour, one commit at a time.")
        top.addLayout(header, 1)
        self.language_combo = ChevronCombo()
        for lang in state.catalog.languages():
            self.language_combo.addItem(f"{lang.name}  ·  {lang.count}", lang.code)
        self.category_combo = ChevronCombo()
        self.category_combo.addItem("All categories", "all")
        for key, label in CATEGORY_LABELS.items():
            self.category_combo.addItem(label, key)
        top.addWidget(labelled("Language", "Muted"))
        top.addWidget(self.language_combo)
        top.addWidget(self.category_combo)
        root.addLayout(top)

        self.view = JokeView(state)
        root.addWidget(self.view, 1)

        bar = QHBoxLayout()
        self.prev_btn = StudioButton("Previous", "left", "ghost")
        self.prev_btn.clicked.connect(self.previous_joke)
        self.next_btn = StudioButton("New joke", "refresh", "primary")
        self.next_btn.setToolTip("Show another joke (Ctrl+N)")
        self.next_btn.clicked.connect(self.new_joke)
        bar.addWidget(self.prev_btn)
        bar.addStretch(1)
        self.hint = labelled("Ctrl+N new  ·  Ctrl+D favourite  ·  Ctrl+J copy", "Muted")
        bar.addWidget(self.hint)
        bar.addSpacing(12)
        bar.addWidget(self.next_btn)
        root.addLayout(bar)

        self.language_combo.activated.connect(self._filters_picked)
        self.category_combo.activated.connect(self._filters_picked)
        state.settings_changed.connect(self._sync_filters)
        self._sync_filters()
        self._update_nav()

    # ------------------------------------------------------------------ actions
    def ensure_joke(self) -> None:
        if not self._trail:
            self.new_joke()

    def new_joke(self) -> None:
        # Moving forward through a trail we previously stepped back through.
        if 0 <= self._pos < len(self._trail) - 1:
            self._pos += 1
            self._show(self._trail[self._pos])
            return
        s = self.state.settings
        try:
            exclude = self.state.store.recent_ids(RECENT_WINDOW)
            joke = self.state.catalog.random(
                s.language, s.category_filter, exclude=exclude, rng=self._rng
            )
        except StudioError as exc:
            self.state.report(exc, "discover")
            self.view.set_joke(None, exc.user_message)
            return
        self._trail.append(joke)
        self._pos = len(self._trail) - 1
        self._show(joke)
        self.state.record_view(joke)

    def previous_joke(self) -> None:
        if self._pos > 0:
            self._pos -= 1
            self._show(self._trail[self._pos])

    def toggle_favourite(self) -> None:
        self.view.toggle_favourite()

    # ----------------------------------------------------------------- internals
    def _show(self, joke: Joke) -> None:
        self.view.set_joke(joke)
        self._update_nav()

    def _update_nav(self) -> None:
        self.prev_btn.setEnabled(self._pos > 0)

    def _filters_picked(self) -> None:
        self.state.update_settings(
            language=str(self.language_combo.currentData()),
            category=str(self.category_combo.currentData()),
        )
        # Filters changed: start a fresh trail.
        self._trail.clear()
        self._pos = -1
        self.new_joke()

    def _sync_filters(self) -> None:
        s = self.state.settings
        for combo, value in ((self.language_combo, s.language), (self.category_combo, s.category)):
            idx = combo.findData(value)
            if idx >= 0 and idx != combo.currentIndex():
                with QSignalBlocker(combo):
                    combo.setCurrentIndex(idx)
