"""Validated, atomically persisted user settings."""

from __future__ import annotations

import json
import logging
import tempfile
from dataclasses import asdict, dataclass, fields, replace
from pathlib import Path
from typing import Any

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

    def validated(self, languages: set[str] | None = None) -> Settings:
        """Return a copy where every invalid field is reset to its default."""
        default = Settings()
        values: dict[str, Any] = asdict(self)
        if values["theme"] not in THEMES:
            values["theme"] = default.theme
        if values["category"] not in CATEGORY_CHOICES:
            values["category"] = default.category
        if values["comment_style"] not in STYLES:
            values["comment_style"] = default.comment_style
        if not isinstance(values["language"], str) or (
            languages is not None and values["language"] not in languages
        ):
            values["language"] = default.language
        return Settings(**values)

    @property
    def category_filter(self) -> str | None:
        """Category as understood by the catalogue (``None`` means all)."""
        return None if self.category == "all" else self.category

    def with_changes(self, **changes: Any) -> Settings:
        return replace(self, **changes)


class SettingsStore:
    """Loads and saves :class:`Settings` as JSON."""

    def __init__(self, path: Path) -> None:
        self.path = path

    def load(self, languages: set[str] | None = None) -> Settings:
        """Load settings; any problem yields defaults (logged), never an exception."""
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return Settings().validated(languages)
        except (OSError, ValueError) as exc:
            log.warning("Ignoring unreadable settings file %s: %s", self.path, exc)
            return Settings().validated(languages)
        if not isinstance(raw, dict):
            log.warning("Settings file %s has unexpected structure", self.path)
            return Settings().validated(languages)
        known = {f.name for f in fields(Settings)}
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
