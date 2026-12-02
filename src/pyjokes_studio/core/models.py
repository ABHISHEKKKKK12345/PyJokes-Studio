"""Immutable domain models."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass


def make_joke_id(language: str, text: str) -> str:
    """Stable identifier derived from language and text (survives library updates)."""
    digest = hashlib.sha256(f"{language}\x1f{text}".encode()).hexdigest()
    return digest[:16]


@dataclass(frozen=True, slots=True)
class Joke:
    """A single joke."""

    id: str
    text: str
    language: str
    category: str

    @classmethod
    def create(cls, text: str, language: str, category: str) -> Joke:
        cleaned = text.strip()
        return cls(make_joke_id(language, cleaned), cleaned, language, category)


@dataclass(frozen=True, slots=True)
class Language:
    """A language offered by the catalogue."""

    code: str
    name: str
    count: int


@dataclass(frozen=True, slots=True)
class Stats:
    """Aggregate personal statistics."""

    favourites: int
    jokes_seen: int
    total_views: int
    streak_days: int
