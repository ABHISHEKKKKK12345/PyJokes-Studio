"""Joke catalogue: a thin, testable adapter over the ``pyjokes`` package."""

from __future__ import annotations

import datetime as dt
import hashlib
import random
from collections.abc import Callable, Iterable, Sequence

from pyjokes_studio.core.errors import CatalogError
from pyjokes_studio.core.models import Joke, Language

CATEGORIES: tuple[str, ...] = ("neutral", "chuck")

LANGUAGE_NAMES: dict[str, str] = {
    "cs": "Čeština",
    "de": "Deutsch",
    "en": "English",
    "es": "Español",
    "eu": "Euskara",
    "fr": "Français",
    "gl": "Galego",
    "hu": "Magyar",
    "it": "Italiano",
    "lt": "Lietuvių",
    "pl": "Polski",
    "ru": "Русский",
    "sv": "Svenska",
}

Loader = Callable[[str, str], Sequence[str]]


def _pyjokes_loader(language: str, category: str) -> Sequence[str]:
    try:
        import pyjokes  # noqa: PLC0415 - deferred so a missing package is reportable
    except ImportError as exc:
        raise CatalogError(
            "The 'pyjokes' package is not installed. Run: pip install pyjokes"
        ) from exc
    try:
        return list(pyjokes.get_jokes(language=language, category=category))
    except pyjokes.exc.CategoryNotFoundError:
        # Some languages (e.g. French, Swedish) have no "chuck" jokes: that is an empty
        # category, not a broken language, so the language must stay usable.
        return []
    except Exception as exc:  # e.g. pyjokes' LanguageNotFoundError
        raise CatalogError(f"Could not load jokes for '{language}/{category}': {exc}") from exc


def tokenize(query: str) -> list[str]:
    return [t for t in query.casefold().split() if t]


def matches_query(joke: Joke, tokens: Iterable[str]) -> bool:
    """True if every token occurs in the joke text (case-insensitive)."""
    haystack = joke.text.casefold()
    return all(t in haystack for t in tokens)


class JokeCatalog:
    """Read-only catalogue with caching, search and deterministic daily selection."""

    def __init__(self, loader: Loader | None = None) -> None:
        self._load = loader or _pyjokes_loader
        self._cache: dict[tuple[str, str], tuple[Joke, ...]] = {}
        self._index: dict[str, Joke] | None = None

    # ------------------------------------------------------------------ queries
    def language_codes(self) -> list[str]:
        return sorted(LANGUAGE_NAMES)

    def languages(self) -> list[Language]:
        """Languages that actually contain jokes, with counts."""
        found: list[Language] = []
        for code in self.language_codes():
            try:
                count = len(self.jokes(code))
            except CatalogError:
                continue
            if count:
                found.append(Language(code, LANGUAGE_NAMES[code], count))
        if not found:
            raise CatalogError("No jokes could be loaded from pyjokes.")
        return found

    def jokes(self, language: str, category: str | None = None) -> tuple[Joke, ...]:
        """All jokes for a language, optionally restricted to a category."""
        if language not in LANGUAGE_NAMES:
            raise CatalogError(f"Unsupported language: {language}")
        if category is not None and category not in CATEGORIES:
            raise CatalogError(f"Unsupported category: {category}")
        cats = (category,) if category else CATEGORIES
        collected: list[Joke] = []
        seen: set[str] = set()
        for cat in cats:
            for joke in self._category(language, cat):
                if joke.id not in seen:
                    seen.add(joke.id)
                    collected.append(joke)
        return tuple(collected)

    def get(self, joke_id: str) -> Joke | None:
        if self._index is None:
            index: dict[str, Joke] = {}
            for code in self.language_codes():
                try:
                    for joke in self.jokes(code):
                        index[joke.id] = joke
                except CatalogError:
                    continue
            self._index = index
        return self._index.get(joke_id)

    def random(
        self,
        language: str,
        category: str | None = None,
        *,
        exclude: Iterable[str] = (),
        rng: random.Random | None = None,
    ) -> Joke:
        """A random joke, avoiding ``exclude`` ids while alternatives exist."""
        pool = self.jokes(language, category)
        if not pool:
            raise CatalogError("No jokes match the current filters.")
        banned = set(exclude)
        candidates = [j for j in pool if j.id not in banned] or list(pool)
        return (rng or random).choice(candidates)

    def daily(self, day: dt.date, language: str, category: str | None = None) -> Joke:
        """The same joke for everyone on a given day, language and category."""
        pool = self.jokes(language, category)
        if not pool:
            raise CatalogError("No jokes match the current filters.")
        seed = hashlib.sha256(f"{day.isoformat()}|{language}|{category}".encode()).digest()
        return pool[int.from_bytes(seed[:8], "big") % len(pool)]

    def search(
        self, query: str, language: str | None = None, category: str | None = None
    ) -> list[Joke]:
        """Case-insensitive AND-search. ``language=None`` searches every language."""
        tokens = tokenize(query)
        codes = [language] if language else self.language_codes()
        results: list[Joke] = []
        for code in codes:
            try:
                pool = self.jokes(code, category)
            except CatalogError:
                if language:
                    raise
                continue
            results.extend(j for j in pool if matches_query(j, tokens))
        return results

    # ----------------------------------------------------------------- internals
    def _category(self, language: str, category: str) -> tuple[Joke, ...]:
        key = (language, category)
        cached = self._cache.get(key)
        if cached is None:
            raw = self._load(language, category)
            cached = tuple(
                Joke.create(text, language, category)
                for text in raw
                if isinstance(text, str) and text.strip()
            )
            self._cache[key] = cached
        return cached
