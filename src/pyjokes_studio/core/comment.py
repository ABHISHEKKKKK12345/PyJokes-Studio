"""Render a joke as a source-code comment in several languages."""

from __future__ import annotations

import textwrap
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class CommentStyle:
    key: str
    label: str
    prefix: str = ""
    block_open: str = ""
    block_close: str = ""
    block_line: str = ""


STYLES: dict[str, CommentStyle] = {
    s.key: s
    for s in (
        CommentStyle("python", "Python / Shell / YAML  #", prefix="# "),
        CommentStyle("c_line", "C / C++ / Java / JS / Go / Rust  //", prefix="// "),
        CommentStyle(
            "c_block", "C-style block  /* */", block_open="/*", block_close=" */", block_line=" * "
        ),
        CommentStyle("sql", "SQL / Lua / Haskell  --", prefix="-- "),
        CommentStyle(
            "html", "HTML / XML  <!-- -->", block_open="<!--", block_close="-->", block_line="  "
        ),
        CommentStyle(
            "docstring",
            'Python docstring  """"',
            block_open='"""',
            block_close='"""',
            block_line="",
        ),
    )
}
DEFAULT_STYLE = "python"


def format_as_comment(text: str, style_key: str = DEFAULT_STYLE, width: int = 72) -> str:
    """Wrap ``text`` and format it using the comment style ``style_key``."""
    style = STYLES.get(style_key)
    if style is None:
        raise ValueError(f"Unknown comment style: {style_key}")
    if width < 20:
        raise ValueError("width must be at least 20")
    lines: list[str] = []
    for paragraph in text.strip().splitlines() or [""]:
        wrapped = textwrap.wrap(paragraph, width=width) or [""]
        lines.extend(wrapped)
    if style.prefix:
        return "\n".join((style.prefix + ln).rstrip() for ln in lines)
    body = [(style.block_line + ln).rstrip() for ln in lines]
    return "\n".join([style.block_open, *body, style.block_close])
