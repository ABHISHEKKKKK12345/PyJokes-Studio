"""Reusable UI components."""

from __future__ import annotations

from PySide6.QtCore import QPoint, QRectF, QSize, Qt, QTimer
from PySide6.QtGui import QColor, QPainter, QPen, QWheelEvent
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from pyjokes_studio.core.catalog import LANGUAGE_NAMES
from pyjokes_studio.core.comment import STYLES
from pyjokes_studio.core.models import Joke
from pyjokes_studio.gui.icons import make_icon
from pyjokes_studio.gui.state import AppState

CATEGORY_LABELS = {"neutral": "Neutral", "chuck": "Chuck Norris"}


class StudioButton(QPushButton):
    """Button whose painter-drawn icon follows the theme."""

    def __init__(
        self,
        text: str = "",
        icon_name: str | None = None,
        variant: str = "default",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(text, parent)
        self._icon_name = icon_name
        self.setProperty("variant", variant)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.toggled.connect(lambda _c: self.refresh_icon())

    def set_icon_name(self, name: str | None) -> None:
        self._icon_name = name
        self.refresh_icon()

    def icon_color(self) -> str:
        palette = self.window().property("studio_palette")
        colors = palette if isinstance(palette, dict) else {}
        variant = self.property("variant")
        if variant == "primary":
            return str(colors.get("accent_text", "#1B1203"))
        if variant == "nav":
            key = "accent" if self.isChecked() else "muted"
            return str(colors.get(key, "#8D94A8"))
        if self.isCheckable() and self.isChecked():
            return str(colors.get("accent", "#FFB547"))
        return str(colors.get("text", "#ECEEF4"))

    def refresh_icon(self) -> None:
        if self._icon_name:
            self.setIcon(make_icon(self._icon_name, self.icon_color(), 18))


class ChevronCombo(QComboBox):
    """QComboBox that paints its own drop-down chevron (QSS removes the native arrow).

    Responsive behaviour: the *preferred* width is unchanged (so the design looks the same
    when there is room), but the *minimum* width is small so rows of controls can shrink on
    narrow windows instead of forcing the page wider than the screen. Long entries then elide.
    Mouse-wheel events are ignored unless the combo has focus, so scrolling a page with the
    wheel never changes a setting by accident.
    """

    MIN_WIDTH = 150

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

    def minimumSizeHint(self) -> QSize:  # noqa: N802 - Qt API
        hint = super().minimumSizeHint()
        return QSize(min(hint.width(), self.MIN_WIDTH), hint.height())

    def wheelEvent(self, event: QWheelEvent) -> None:  # noqa: N802 - Qt API
        if self.hasFocus():
            super().wheelEvent(event)
        else:
            event.ignore()  # let the enclosing scroll area handle it

    def paintEvent(self, event: object) -> None:  # noqa: N802 - Qt API
        super().paintEvent(event)  # type: ignore[arg-type]
        palette = self.window().property("studio_palette")
        color = QColor(palette.get("muted", "#8D94A8") if isinstance(palette, dict) else "#8D94A8")
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        pen = QPen(color, 1.8)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(pen)
        cx, cy = self.width() - 18, self.height() / 2
        painter.drawPolyline(
            [
                QPoint(int(cx - 4), int(cy - 2)),
                QPoint(int(cx), int(cy + 2)),
                QPoint(int(cx + 4), int(cy - 2)),
            ]
        )
        painter.end()


class TrafficLights(QWidget):
    """Decorative editor-window dots used in the joke card header."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFixedSize(54, 14)

    def paintEvent(self, event: object) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        for i, color in enumerate(("#FF6B6B", "#FFB547", "#5EEAD4")):
            painter.setBrush(QColor(color))
            painter.drawEllipse(QRectF(1 + i * 18, 1, 12, 12))
        painter.end()


def labelled(text: str, name: str, wrap: bool = False) -> QLabel:
    label = QLabel(text)
    label.setObjectName(name)
    label.setWordWrap(wrap)
    return label


class StatTile(QFrame):
    def __init__(self, label: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("Tile")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 14, 18, 14)
        layout.setSpacing(2)
        self.value = labelled("0", "TileValue")
        layout.addWidget(self.value)
        layout.addWidget(labelled(label.upper(), "TileLabel"))

    def set_value(self, value: int | str) -> None:
        self.value.setText(str(value))


class Toast(QFrame):
    """Transient message pinned to the bottom of its parent."""

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        self.setObjectName("Toast")
        layout = QHBoxLayout(self)
        layout.setContentsMargins(16, 10, 16, 10)
        self.text = labelled("", "ToastText")
        layout.addWidget(self.text)
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self.hide)
        self.hide()

    def show_message(self, message: str, level: str = "info", msec: int = 2600) -> None:
        palette = self.window().property("studio_palette")
        colors = palette if isinstance(palette, dict) else {}
        color = colors.get("danger" if level == "error" else "secondary", "#5EEAD4")
        self.text.setStyleSheet(f"color: {color};")
        self.text.setText(message)
        self.adjustSize()
        self.reposition()
        self.show()
        self.raise_()
        self._timer.start(msec if level != "error" else 5000)

    def reposition(self) -> None:
        parent = self.parentWidget()
        if parent is not None:
            self.move((parent.width() - self.width()) // 2, parent.height() - self.height() - 28)


class JokeView(QWidget):
    """Editor-style joke card with favourite / copy actions."""

    def __init__(self, state: AppState, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.state = state
        self._joke: Joke | None = None

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(14)

        card = QFrame()
        card.setObjectName("JokeCard")
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(0, 0, 0, 0)
        card_layout.setSpacing(0)

        header = QFrame()
        header.setObjectName("CardHeader")
        header.setFixedHeight(44)
        hl = QHBoxLayout(header)
        hl.setContentsMargins(16, 0, 16, 0)
        hl.addWidget(TrafficLights())
        self.file_label = labelled("joke.py", "CardFile")
        hl.addWidget(self.file_label)
        hl.addStretch(1)
        self.lang_chip = labelled("", "Chip")
        self.cat_chip = labelled("", "ChipAlt")
        for chip in (self.lang_chip, self.cat_chip):
            chip.setFixedHeight(24)
            chip.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)
        hl.addWidget(self.lang_chip)
        hl.addWidget(self.cat_chip)
        card_layout.addWidget(header)

        body = QVBoxLayout()
        body.setContentsMargins(32, 26, 32, 30)
        body.setSpacing(18)
        self.prompt = labelled("", "Prompt")
        self.prompt.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.text = labelled("", "JokeText", wrap=True)
        self.text.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.text.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        self.text.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        body.addWidget(self.prompt)
        body.addWidget(self.text, 1)
        card_layout.addLayout(body, 1)
        outer.addWidget(card, 1)

        actions = QHBoxLayout()
        actions.setSpacing(10)
        self.fav_btn = StudioButton("Favourite", "star", "tool")
        self.fav_btn.setCheckable(True)
        self.fav_btn.setToolTip("Save or remove from favourites (Ctrl+D)")
        self.fav_btn.clicked.connect(self.toggle_favourite)
        self.copy_btn = StudioButton("Copy", "copy")
        self.copy_btn.setToolTip("Copy the joke text (Ctrl+J)")
        self.copy_btn.clicked.connect(self.copy_joke)
        self.comment_btn = StudioButton("Copy as comment", "code")
        self.comment_btn.setToolTip("Copy formatted as a source-code comment (Ctrl+Shift+J)")
        self.comment_btn.clicked.connect(self.copy_comment)
        self.style_combo = ChevronCombo()
        for key, style in STYLES.items():
            self.style_combo.addItem(style.label, key)
        self.style_combo.setToolTip("Comment syntax")
        self.style_combo.activated.connect(self._style_picked)
        for widget in (self.fav_btn, self.copy_btn, self.comment_btn, self.style_combo):
            actions.addWidget(widget)
        actions.addStretch(1)
        outer.addLayout(actions)

        state.favourites_changed.connect(self._sync_favourite)
        state.settings_changed.connect(self._sync_style)
        self._sync_style()
        self.set_joke(None)

    # ------------------------------------------------------------------- public
    def joke(self) -> Joke | None:
        return self._joke

    def set_joke(self, joke: Joke | None, empty_message: str = "Nothing to show yet.") -> None:
        self._joke = joke
        has = joke is not None
        for btn in (self.fav_btn, self.copy_btn, self.comment_btn, self.style_combo):
            btn.setEnabled(has)
        if joke is None:
            self.text.setText(empty_message)
            self.prompt.setText(">>> # waiting for a joke…")
            self.lang_chip.hide()
            self.cat_chip.hide()
        else:
            self.text.setText(joke.text)
            self.prompt.setText(
                f">>> pyjokes.get_joke(language='{joke.language}', category='{joke.category}')"
            )
            self.lang_chip.setText(LANGUAGE_NAMES.get(joke.language, joke.language))
            self.cat_chip.setText(CATEGORY_LABELS.get(joke.category, joke.category))
            self.lang_chip.show()
            self.cat_chip.show()
        self._sync_favourite()

    def toggle_favourite(self) -> None:
        if self._joke is not None:
            self.state.toggle_favourite(self._joke)
        self._sync_favourite()

    def copy_joke(self) -> None:
        if self._joke is not None:
            self.state.copy_joke(self._joke)

    def copy_comment(self) -> None:
        if self._joke is not None:
            self.state.copy_comment(self._joke, self.style_combo.currentData())

    # ----------------------------------------------------------------- internals
    def _style_picked(self) -> None:
        self.state.update_settings(comment_style=str(self.style_combo.currentData()))

    def _sync_style(self) -> None:
        idx = self.style_combo.findData(self.state.settings.comment_style)
        if idx >= 0 and idx != self.style_combo.currentIndex():
            self.style_combo.setCurrentIndex(idx)

    def _sync_favourite(self) -> None:
        fav = self._joke is not None and self.state.is_favourite(self._joke)
        self.fav_btn.blockSignals(True)
        self.fav_btn.setChecked(fav)
        self.fav_btn.blockSignals(False)
        self.fav_btn.setText("Favourited" if fav else "Favourite")
        self.fav_btn.set_icon_name("star_filled" if fav else "star")


def page_header(title: str, subtitle: str) -> tuple[QVBoxLayout, QLabel]:
    box = QVBoxLayout()
    box.setSpacing(4)
    box.addWidget(labelled(title, "PageTitle"))
    sub = labelled(subtitle, "PageSub", wrap=True)
    box.addWidget(sub)
    return box, sub
