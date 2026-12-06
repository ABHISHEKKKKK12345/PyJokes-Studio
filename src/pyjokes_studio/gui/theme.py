"""Visual identity: palettes, bundled typography and the application stylesheet."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtGui import QFontDatabase
from PySide6.QtWidgets import QApplication

log = logging.getLogger(__name__)

FONT_DIR = Path(__file__).resolve().parent.parent / "assets" / "fonts"
BUNDLED_SANS = "Hanken Grotesk"
SANS_FALLBACKS = ("Segoe UI", "SF Pro Text", "Helvetica Neue", "Ubuntu", "Noto Sans", "DejaVu Sans")
MONO_CANDIDATES = (
    "JetBrains Mono",
    "Cascadia Code",
    "SF Mono",
    "Menlo",
    "Consolas",
    "Fira Code",
    "Ubuntu Mono",
    "DejaVu Sans Mono",
    "Courier New",
)


@dataclass(frozen=True, slots=True)
class Palette:
    name: str
    bg: str
    sidebar: str
    surface: str
    surface_alt: str
    border: str
    text: str
    muted: str
    accent: str
    accent_text: str
    accent_soft: str
    secondary: str
    danger: str


DARK = Palette(
    name="dark",
    bg="#0F1117",
    sidebar="#0A0C11",
    surface="#161923",
    surface_alt="#1D212D",
    border="#272C3A",
    text="#ECEEF4",
    muted="#8D94A8",
    accent="#FFB547",
    accent_text="#1B1203",
    accent_soft="#2B2415",
    secondary="#5EEAD4",
    danger="#FF6B6B",
)
LIGHT = Palette(
    name="light",
    bg="#F7F4ED",
    sidebar="#EFEADF",
    surface="#FFFFFF",
    surface_alt="#F3EFE6",
    border="#E1DACA",
    text="#1C1E26",
    muted="#697082",
    accent="#D97706",
    accent_text="#FFFFFF",
    accent_soft="#FCEBD0",
    secondary="#0F766E",
    danger="#C2410C",
)


def palette_for(theme: str, system_dark: bool) -> Palette:
    if theme == "light":
        return LIGHT
    if theme == "dark":
        return DARK
    return DARK if system_dark else LIGHT


def load_fonts() -> str:
    """Register bundled fonts; return the preferred UI family (with safe fallback)."""
    loaded = 0
    if FONT_DIR.is_dir():
        for path in sorted(FONT_DIR.glob("*.otf")):
            if QFontDatabase.addApplicationFont(str(path)) >= 0:
                loaded += 1
            else:
                log.warning("Could not load bundled font %s", path.name)
    if loaded and BUNDLED_SANS in QFontDatabase.families():
        return BUNDLED_SANS
    families = set(QFontDatabase.families())
    for name in SANS_FALLBACKS:
        if name in families:
            return name
    return QApplication.font().family()


def mono_family() -> str:
    families = set(QFontDatabase.families())
    for name in MONO_CANDIDATES:
        if name in families:
            return name
    return QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont).family()


def build_stylesheet(p: Palette, sans: str, mono: str) -> str:
    return f"""
* {{ font-family: "{sans}"; font-size: 14px; color: {p.text}; outline: 0; }}
QMainWindow, QWidget#Root, QStackedWidget, QWidget#Page {{ background: {p.bg}; }}
QToolTip {{ background: {p.surface_alt}; color: {p.text}; border: 1px solid {p.border};
            padding: 5px 8px; border-radius: 6px; }}

QWidget#Sidebar {{ background: {p.sidebar}; border-right: 1px solid {p.border}; }}
QLabel#BrandMark {{ color: {p.accent_text}; background: {p.accent}; border-radius: 10px;
                    font-family: "{mono}"; font-weight: 700; font-size: 15px; }}
QLabel#BrandName {{ font-size: 17px; font-weight: 700; }}
QLabel#BrandSub {{ color: {p.muted}; font-size: 12px; }}
QLabel#SidebarFoot {{ color: {p.muted}; font-size: 11px; }}

QPushButton[variant="nav"] {{ text-align: left; padding: 10px 14px; border: none;
    border-radius: 10px; background: transparent; color: {p.muted}; font-weight: 600; }}
QPushButton[variant="nav"]:hover {{ background: {p.surface_alt}; color: {p.text}; }}
QPushButton[variant="nav"]:focus {{ border: none; }}
QPushButton[variant="nav"]:checked {{ background: {p.accent_soft}; color: {p.accent}; }}

QLabel#PageTitle {{ font-size: 28px; font-weight: 700; }}
QLabel#PageSub {{ color: {p.muted}; font-size: 14px; }}
QLabel#Muted {{ color: {p.muted}; }}
QLabel#SectionTitle {{ font-size: 15px; font-weight: 700; }}

QFrame#JokeCard {{ background: {p.surface}; border: 1px solid {p.border}; border-radius: 16px; }}
QFrame#CardHeader {{ background: {p.surface_alt}; border: none; border-bottom: 1px solid {p.border};
    border-top-left-radius: 16px; border-top-right-radius: 16px; }}
QLabel#CardFile {{ color: {p.muted}; font-family: "{mono}"; font-size: 12px; }}
QLabel#Prompt {{ color: {p.secondary}; font-family: "{mono}"; font-size: 12px; }}
QLabel#JokeText {{ font-size: 30px; font-weight: 600; }}
QLabel#Chip {{ background: {p.accent_soft}; color: {p.accent}; border-radius: 9px;
               padding: 3px 10px; font-size: 12px; font-weight: 600; }}
QLabel#ChipAlt {{ background: {p.surface_alt}; color: {p.muted}; border-radius: 9px;
               padding: 3px 10px; font-size: 12px; font-weight: 600; }}

QFrame#Tile {{ background: {p.surface}; border: 1px solid {p.border}; border-radius: 14px; }}
QLabel#TileValue {{ font-size: 30px; font-weight: 700; color: {p.accent}; }}
QLabel#TileLabel {{ color: {p.muted}; font-size: 12px; font-weight: 600; }}

QPushButton {{ padding: 9px 16px; border-radius: 10px; border: 1px solid {p.border};
               background: {p.surface}; font-weight: 600; }}
QPushButton:hover {{ background: {p.surface_alt}; }}
QPushButton:pressed {{ background: {p.border}; }}
QPushButton:disabled {{ color: {p.muted}; background: {p.surface}; }}
QPushButton:focus {{ border: 1px solid {p.accent}; }}
QPushButton[variant="primary"] {{ background: {p.accent}; color: {p.accent_text};
                                  border: 1px solid {p.accent}; padding: 11px 24px; }}
QPushButton[variant="primary"]:hover {{ background: {p.accent}; border: 1px solid {p.text}; }}
QPushButton[variant="ghost"] {{ background: transparent; }}
QPushButton[variant="ghost"]:hover {{ background: {p.surface_alt}; }}
QPushButton[variant="danger"] {{ color: {p.danger}; }}
QPushButton[variant="tool"]:checked {{ background: {p.accent_soft}; border: 1px solid {p.accent};
                                       color: {p.accent}; }}

QLineEdit {{ background: {p.surface}; border: 1px solid {p.border}; border-radius: 10px;
             padding: 9px 12px; selection-background-color: {p.accent}; selection-color: {p.accent_text}; }}
QLineEdit:focus {{ border: 1px solid {p.accent}; }}
QComboBox {{ background: {p.surface}; border: 1px solid {p.border}; border-radius: 10px;
             padding: 8px 34px 8px 12px; min-height: 20px; }}
QComboBox:hover {{ background: {p.surface_alt}; }}
QComboBox:focus {{ border: 1px solid {p.accent}; }}
QComboBox::drop-down {{ border: none; width: 30px; }}
QComboBox::down-arrow {{ image: none; width: 0; height: 0; }}
QComboBox QAbstractItemView {{ background: {p.surface}; border: 1px solid {p.border};
    selection-background-color: {p.accent_soft}; selection-color: {p.accent}; padding: 4px; }}

QListWidget {{ background: transparent; border: none; }}
QListWidget::item {{ border: none; }}
QScrollArea#PageScroll, QScrollArea#PageScroll > QWidget#qt_scrollarea_viewport {{
    background: {p.bg}; border: none; }}
QScrollArea#SidebarScroll, QScrollArea#SidebarScroll > QWidget#qt_scrollarea_viewport {{
    background: transparent; border: none; }}
QWidget#SidebarInner {{ background: transparent; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 2px; }}
QScrollBar::handle:horizontal {{ background: {p.border}; border-radius: 4px; min-width: 30px; }}
QScrollBar::handle:horizontal:hover {{ background: {p.muted}; }}
QScrollBar::handle:vertical {{ background: {p.border}; border-radius: 4px; min-height: 30px; }}
QScrollBar::handle:vertical:hover {{ background: {p.muted}; }}
QScrollBar::add-line, QScrollBar::sub-line, QScrollBar::add-page, QScrollBar::sub-page {{
    background: none; height: 0; width: 0; }}
QSplitter::handle {{ background: transparent; width: 14px; }}
QFrame#Toast {{ background: {p.surface_alt}; border: 1px solid {p.border}; border-radius: 12px; }}
QLabel#ToastText {{ font-weight: 600; }}
QMessageBox {{ background: {p.surface}; }}
QDialog {{ background: {p.surface}; }}
"""


def apply_theme(app: QApplication, palette: Palette, sans: str, mono: str) -> None:
    app.setStyleSheet(build_stylesheet(palette, sans, mono))
