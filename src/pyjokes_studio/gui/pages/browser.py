"""Library, Favourites and History share one searchable master/detail browser."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import QModelIndex, QPersistentModelIndex, QRect, QSize, Qt
from PySide6.QtGui import QColor, QFontMetrics, QPainter, QTextLayout
from PySide6.QtWidgets import (
    QFileDialog,
    QHBoxLayout,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QSplitter,
    QStyle,
    QStyledItemDelegate,
    QStyleOptionViewItem,
    QVBoxLayout,
    QWidget,
)

from pyjokes_studio.core.catalog import LANGUAGE_NAMES, matches_query, tokenize
from pyjokes_studio.core.errors import StudioError
from pyjokes_studio.core.export import FORMATS, export_jokes, extension_from_filter
from pyjokes_studio.core.models import Joke
from pyjokes_studio.gui.icons import make_icon
from pyjokes_studio.gui.state import AppState
from pyjokes_studio.gui.widgets import (
    CATEGORY_LABELS,
    ChevronCombo,
    JokeView,
    StudioButton,
    labelled,
    page_header,
)

MODES = {
    "library": ("Library", "Search every joke bundled with pyjokes."),
    "favourites": ("Favourites", "Your personal collection. Export it any time."),
    "history": ("History", "Everything you've recently viewed."),
}
JOKE_ROLE = Qt.ItemDataRole.UserRole
CAPTION_ROLE = Qt.ItemDataRole.UserRole + 1
ROW_HEIGHT = 84


class JokeDelegate(QStyledItemDelegate):
    def __init__(
        self,
        state: AppState,
        is_favourite: Callable[[Joke], bool],
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.state = state
        self._is_favourite = is_favourite  # cached lookup: painting must never hit the database

    def sizeHint(  # noqa: N802
        self, option: QStyleOptionViewItem, index: QModelIndex | QPersistentModelIndex
    ) -> QSize:  # noqa: N802
        return QSize(option.rect.width(), ROW_HEIGHT)

    def paint(
        self,
        painter: QPainter,
        option: QStyleOptionViewItem,
        index: QModelIndex | QPersistentModelIndex,
    ) -> None:
        joke: Joke = index.data(JOKE_ROLE)
        caption: str = index.data(CAPTION_ROLE) or ""
        pal = self.state.palette
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = option.rect.adjusted(2, 3, -2, -3)
        selected = option.state & QStyle.StateFlag.State_Selected
        hover = option.state & QStyle.StateFlag.State_MouseOver
        if selected:
            painter.setBrush(QColor(pal.accent_soft))
            painter.setPen(QColor(pal.accent))
        elif hover:
            painter.setBrush(QColor(pal.surface_alt))
            painter.setPen(Qt.PenStyle.NoPen)
        else:
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(Qt.PenStyle.NoPen)
        painter.drawRoundedRect(rect, 10, 10)

        font = option.font
        font.setPixelSize(14)
        painter.setFont(font)
        fm = QFontMetrics(font)
        text_rect = QRect(rect.left() + 14, rect.top() + 9, rect.width() - 48, fm.height() * 2 + 2)
        painter.setPen(QColor(pal.text))
        for i, line in enumerate(_wrap_two(joke.text, font, text_rect.width())):
            painter.drawText(
                text_rect.left(), text_rect.top() + fm.ascent() + i * fm.lineSpacing(), line
            )

        meta_font = option.font
        meta_font.setPixelSize(12)
        painter.setFont(meta_font)
        painter.setPen(QColor(pal.muted))
        meta = " · ".join(
            p
            for p in (
                LANGUAGE_NAMES.get(joke.language, joke.language),
                CATEGORY_LABELS.get(joke.category, joke.category),
                caption,
            )
            if p
        )
        painter.drawText(rect.left() + 14, rect.bottom() - 9, meta)

        if self._is_favourite(joke):
            icon = make_icon("star_filled", pal.accent, 16)
            icon.paint(painter, QRect(rect.right() - 28, rect.top() + 10, 16, 16))
        painter.restore()


def _wrap_two(text: str, font, width: int) -> list[str]:  # type: ignore[no-untyped-def]
    fm = QFontMetrics(font)
    layout = QTextLayout(text, font)
    layout.beginLayout()
    spans: list[tuple[int, int]] = []
    while len(spans) < 2:
        line = layout.createLine()
        if not line.isValid():
            break
        line.setLineWidth(max(width, 10))
        spans.append((line.textStart(), line.textLength()))
    layout.endLayout()
    if not spans:
        return [""]
    lines = [text[s : s + n].strip() for s, n in spans]
    consumed = spans[-1][0] + spans[-1][1]
    if consumed < len(text):
        lines[-1] = fm.elidedText(text[spans[-1][0] :], Qt.TextElideMode.ElideRight, width)
    return lines


class BrowserPage(QWidget):
    def __init__(self, state: AppState, mode: str) -> None:
        super().__init__()
        if mode not in MODES:
            raise ValueError(f"Unknown browser mode: {mode}")
        self.setObjectName("Page")
        self.state = state
        self.mode = mode
        self._fav_ids: set[str] = set()
        title, subtitle = MODES[mode]

        root = QVBoxLayout(self)
        root.setContentsMargins(40, 34, 40, 30)
        root.setSpacing(16)

        top = QHBoxLayout()
        header, _ = page_header(title, subtitle)
        top.addLayout(header, 1)
        if mode == "favourites":
            self.export_btn = StudioButton("Export…", "download")
            self.export_btn.clicked.connect(self.export_favourites)
            top.addWidget(self.export_btn)
        if mode == "history":
            self.clear_btn = StudioButton("Clear history", "trash", "danger")
            self.clear_btn.clicked.connect(self.clear_history)
            top.addWidget(self.clear_btn)
        root.addLayout(top)

        filters = QHBoxLayout()
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search jokes…  (all words must match)")
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self.reload)
        self.language_combo = ChevronCombo()
        self.language_combo.addItem("All languages", None)
        for lang in state.catalog.languages():
            self.language_combo.addItem(lang.name, lang.code)
        idx = self.language_combo.findData(state.settings.language) if mode == "library" else 0
        self.language_combo.setCurrentIndex(max(idx, 0))
        self.category_combo = ChevronCombo()
        self.category_combo.addItem("All categories", None)
        for key, label in CATEGORY_LABELS.items():
            self.category_combo.addItem(label, key)
        self.language_combo.activated.connect(self.reload)
        self.category_combo.activated.connect(self.reload)
        self.count_label = labelled("", "Muted")
        filters.addWidget(self.search, 1)
        filters.addWidget(self.language_combo)
        filters.addWidget(self.category_combo)
        root.addLayout(filters)

        split = QSplitter(Qt.Orientation.Horizontal)
        left = QWidget()
        ll = QVBoxLayout(left)
        ll.setContentsMargins(0, 0, 0, 0)
        ll.setSpacing(6)
        self.list = QListWidget()
        self.list.setMouseTracking(True)
        # Rows elide long text: sideways scrolling is never useful, and the bar looked out of place.
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.list.setVerticalScrollMode(QListWidget.ScrollMode.ScrollPerPixel)
        self.list.setItemDelegate(JokeDelegate(state, lambda j: j.id in self._fav_ids, self.list))
        self.list.currentItemChanged.connect(self._selection_changed)
        ll.addWidget(self.list, 1)
        ll.addWidget(self.count_label)
        self.view = JokeView(state)
        split.addWidget(left)
        split.addWidget(self.view)
        split.setStretchFactor(0, 5)
        split.setStretchFactor(1, 6)
        split.setChildrenCollapsible(False)
        root.addWidget(split, 1)

        state.theme_changed.connect(self.list.viewport().update)
        state.favourites_changed.connect(self._favourites_changed)
        if mode == "history":
            state.history_changed.connect(self.reload)

    # -------------------------------------------------------------------- data
    def entries(self) -> list[tuple[Joke, str]]:
        query = self.search.text()
        lang = self.language_combo.currentData()
        cat = self.category_combo.currentData()
        try:
            if self.mode == "library":
                return [(j, "") for j in self.state.catalog.search(query, lang, cat)]
            tokens = tokenize(query)
            if self.mode == "favourites":
                base = [(j, "") for j in self.state.store.favourites()]
            else:
                base = [
                    (e.joke, e.viewed_at.strftime("%d %b, %H:%M"))
                    for e in self.state.store.history()
                ]
        except StudioError as exc:
            self.state.report(exc, f"load {self.mode}")
            return []
        return [
            (j, c)
            for j, c in base
            if matches_query(j, tokens)
            and (lang is None or j.language == lang)
            and (cat is None or j.category == cat)
        ]

    def _refresh_fav_ids(self) -> None:
        try:
            self._fav_ids = self.state.store.favourite_ids()
        except StudioError as exc:
            self.state.report(exc, "favourite ids")

    def reload(self, *_: object, keep: str | None = None) -> None:
        self._refresh_fav_ids()
        if keep is None:
            current = self.view.joke()
            keep = current.id if current else None
        entries = self.entries()
        self.list.blockSignals(True)
        self.list.clear()
        row_to_select = 0
        for row, (joke, caption) in enumerate(entries):
            item = QListWidgetItem()
            item.setData(JOKE_ROLE, joke)
            item.setData(CAPTION_ROLE, caption)
            self.list.addItem(item)
            if joke.id == keep:
                row_to_select = row
        self.list.blockSignals(False)
        total = len(entries)
        self.count_label.setText(f"{total} joke{'s' if total != 1 else ''}")
        if total:
            self.list.setCurrentRow(row_to_select)
            self._selection_changed()
        else:
            empty = {
                "library": "No jokes match your search.",
                "favourites": "No favourites yet. Tap the star on any joke to save it here.",
                "history": "Nothing viewed yet. Head to Discover!",
            }[self.mode]
            self.view.set_joke(None, empty)
        if self.mode == "favourites":
            self.export_btn.setEnabled(total > 0 or bool(self._fav_ids))
        if self.mode == "history":
            self.clear_btn.setEnabled(total > 0)

    def _selection_changed(self, *_: object) -> None:
        item = self.list.currentItem()
        self.view.set_joke(item.data(JOKE_ROLE) if item else None)

    def _favourites_changed(self) -> None:
        if self.mode == "favourites":
            row = self.list.currentRow()
            self.reload(keep=None)
            if self.list.count():
                self.list.setCurrentRow(min(row, self.list.count() - 1))
                self._selection_changed()
        else:
            self._refresh_fav_ids()
            self.list.viewport().update()

    # ----------------------------------------------------------------- actions
    def _choose_export_path(self) -> Path | None:
        filters = ";;".join(f"{label} (*{ext})" for ext, label in FORMATS.items())
        name, selected = QFileDialog.getSaveFileName(
            self, "Export favourites", "favourites.json", filters
        )
        if not name:
            return None
        path = Path(name)
        if path.suffix.lower() not in FORMATS:
            # No (or an unknown) extension typed: honour the format chosen in the dialog.
            path = path.with_name(path.name + extension_from_filter(selected))
        return path

    def export_favourites(self) -> None:
        try:
            jokes = self.state.store.favourites()
        except StudioError as exc:
            self.state.report(exc, "export")
            return
        path = self._choose_export_path()
        if path is None:
            return
        try:
            written = export_jokes(jokes, path)
        except StudioError as exc:
            self.state.report(exc, "export")
            return
        self.state.info(f"Exported {len(jokes)} jokes to {written.name}")

    def _confirm_clear(self) -> bool:
        answer = QMessageBox.question(
            self, "Clear history", "Delete your entire viewing history? Favourites are kept."
        )
        return answer == QMessageBox.StandardButton.Yes

    def clear_history(self) -> None:
        if not self._confirm_clear():
            return
        try:
            self.state.store.clear_history()
        except StudioError as exc:
            self.state.report(exc, "clear history")
            return
        self.state.history_changed.emit()
        self.state.info("History cleared")
