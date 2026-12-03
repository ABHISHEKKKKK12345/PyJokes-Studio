"""Validated, atomically persisted user settings."""

from __future__ import annotations

import json
import logging
import tempfile
from collections.abc import Collection
from dataclasses import asdict, dataclass, fields, replace
from pathlib import Path
from typing import Any

from pyjokes_studio.core.catalog import LANGUAGE_NAMES
from pyjokes_studio.core.comment import DEFAULT_STYLE, STYLES
from pyjokes_studio.core.errors import SettingsError

log = logging.getLogger(__name__)

THEMES = ("dark", "light", "system")
CATEGORY_CHOICES = ("all", "neutral", "chuck")


@dataclass(frozen=True, slots=True)
class Settings:
    theme: str = "dark"
    language: str = "en"
    category: str = "all"
    comment_style: str = DEFAULT_STYLE

    def validated(self, languages: Collection[str] | None = None) -> Settings:
        """Return a copy where every invalid field is reset to its default.

        Safe for *any* field content (lists, dicts, ``None``, numbers, ...): a value is
        only accepted if it is a ``str`` that is a member of the allowed choices.
        ``languages`` defaults to every language code known to the catalogue.
        """
        default = Settings()
        return Settings(
            theme=_choice(self.theme, THEMES, default.theme),
            language=_choice(
                self.language, LANGUAGE_NAMES if languages is None else languages, default.language
            ),
            category=_choice(self.category, CATEGORY_CHOICES, default.category),
            comment_style=_choice(self.comment_style, STYLES, default.comment_style),
        )

    @property
    def category_filter(self) -> str | None:
        """Category as understood by the catalogue (``None`` means all)."""
        return None if self.category == "all" else self.category

    def with_changes(self, **changes: Any) -> Settings:
        return replace(self, **changes)


def _choice(value: object, allowed: Collection[str], default: str) -> str:
    """``value`` if it is a string contained in ``allowed``; otherwise ``default``.

    The ``isinstance`` guard comes first because unhashable values (list, dict) raise
    ``TypeError`` when tested for membership in a dict or set.
    """
    if isinstance(value, str) and value in allowed:
        return value
    return default


class SettingsStore:
    """Loads and saves :class:`Settings` as JSON."""

    def __init__(self, path: Path) -> None:
        self.path = path

    def load(self, languages: Collection[str] | None = None) -> Settings:
        """Load settings; any problem yields defaults (logged), never an exception."""
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return Settings().validated(languages)
        except (OSError, ValueError, RecursionError) as exc:  # RecursionError: absurdly nested JSON
            log.warning("Ignoring unreadable settings file %s: %s", self.path, exc)
            return Settings().validated(languages)
        if not isinstance(raw, dict):
            log.warning("Settings file %s has unexpected structure", self.path)
            return Settings().validated(languages)
        known = {f.name for f in fields(Settings)}
        # Values are deliberately untyped here; validated() is the single gatekeeper.
        return Settings(**{k: v for k, v in raw.items() if k in known}).validated(languages)

    def save(self, settings: Settings) -> None:
        """Atomically write settings. Raises :class:`SettingsError` on failure."""
        tmp_name: str | None = None
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(
                "w", encoding="utf-8", dir=self.path.parent, delete=False, suffix=".tmp"
            ) as tmp:
                tmp_name = tmp.name
                json.dump(asdict(settings), tmp, indent=2)
            Path(tmp_name).replace(self.path)
        except OSError as exc:
            if tmp_name:
                Path(tmp_name).unlink(missing_ok=True)
            raise SettingsError(f"Settings could not be saved: {exc.strerror or exc}") from exc
