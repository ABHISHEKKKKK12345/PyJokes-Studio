"""Scrolling container used for every page and for the sidebar."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QScrollArea, QWidget


class ScrollPage(QScrollArea):
    """Hosts a page and scrolls it only when the page does not fit.

    The hosted widget keeps expanding to fill the viewport (``widgetResizable``), so the layout
    looks exactly as before whenever there is enough room. Once the viewport is smaller than the
    page's *minimum* size, the page keeps that minimum and a scrollbar appears instead of
    squeezing or clipping the content.
    """

    def __init__(
        self,
        page: QWidget,
        *,
        object_name: str = "PageScroll",
        horizontal: bool = True,
    ) -> None:
        super().__init__()
        self.setObjectName(object_name)
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAsNeeded
            if horizontal
            else Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )
        self.setWidget(page)

    def needs_vertical_scroll(self) -> bool:
        return bool(self.verticalScrollBar().maximum() > 0)

    def needs_horizontal_scroll(self) -> bool:
        return bool(self.horizontalScrollBar().maximum() > 0)
