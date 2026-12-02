import datetime as dt

import pytest

from pyjokes_studio.core.catalog import JokeCatalog, matches_query, tokenize
from pyjokes_studio.core.errors import CatalogError
from pyjokes_studio.core.models import Joke, make_joke_id


def test_joke_ids_are_stable_and_language_specific():
    assert make_joke_id("en", "x") == make_joke_id("en", "x")
    assert make_joke_id("en", "x") != make_joke_id("de", "x")
    assert Joke.create("  hi  ", "en", "neutral").text == "hi"


def test_languages_skip_empty_ones(catalog):
    assert {(lang.code, lang.count) for lang in catalog.languages()} == {("en", 4), ("de", 1)}


def test_languages_raises_when_nothing_loads():
    with pytest.raises(CatalogError):
        JokeCatalog(loader=lambda *_: []).languages()


def test_jokes_filtering_and_validation(catalog):
    assert len(catalog.jokes("en")) == 4
    assert len(catalog.jokes("en", "chuck")) == 1
    with pytest.raises(CatalogError):
        catalog.jokes("xx")
    with pytest.raises(CatalogError):
        catalog.jokes("en", "bogus")


def test_loader_ignores_blank_and_non_string_entries():
    cat = JokeCatalog(loader=lambda *_: ["ok", "  ", 5, None])  # type: ignore[list-item]
    assert [j.text for j in cat.jokes("en", "neutral")] == ["ok"]


def test_cache_loads_each_pair_once():
    calls = []

    def loader(lang, cat):
        calls.append((lang, cat))
        return ["one"]

    c = JokeCatalog(loader=loader)
    c.jokes("en")
    c.jokes("en")
    assert calls.count(("en", "neutral")) == 1


def test_get_by_id(catalog):
    joke = catalog.jokes("de")[0]
    assert catalog.get(joke.id) == joke
    assert catalog.get("nope") is None


def test_random_avoids_excluded_and_falls_back(catalog):
    pool = catalog.jokes("en")
    keep = pool[0]
    for _ in range(20):
        assert catalog.random("en", exclude=[j.id for j in pool[1:]]) == keep
    assert catalog.random("de", exclude=[catalog.jokes("de")[0].id]).language == "de"


def test_random_empty_pool_errors(catalog):
    with pytest.raises(CatalogError):
        catalog.random("de", "chuck")


def test_daily_is_deterministic_per_day_and_varies(catalog):
    d = dt.date(2026, 1, 1)
    assert catalog.daily(d, "en") == catalog.daily(d, "en")
    picks = {catalog.daily(d + dt.timedelta(days=i), "en").id for i in range(30)}
    assert len(picks) > 1
    with pytest.raises(CatalogError):
        catalog.daily(d, "de", "chuck")


def test_search(catalog):
    assert [j.text for j in catalog.search("BUG", "en")] == [
        "A bug is a feature.",
        "Debugging is fun",
    ]
    assert catalog.search("is fun", "en")[0].text == "Debugging is fun"
    assert catalog.search("zzz") == []
    assert len(catalog.search("")) == 5  # empty query returns everything
    assert {j.language for j in catalog.search("fehler")} == {"de"}
    with pytest.raises(CatalogError):
        catalog.search("x", "xx")


def test_tokenize_and_match():
    j = Joke.create("Hello World", "en", "neutral")
    assert tokenize("  A  b ") == ["a", "b"]
    assert matches_query(j, ["hello", "world"])
    assert not matches_query(j, ["hello", "mars"])


def test_default_loader_uses_real_pyjokes():
    jokes = JokeCatalog().jokes("en", "neutral")
    assert len(jokes) > 100


def test_default_loader_reports_missing_package(monkeypatch):
    import builtins

    real_import = builtins.__import__

    def fake_import(name, *a, **k):
        if name == "pyjokes":
            raise ImportError("gone")
        return real_import(name, *a, **k)

    monkeypatch.setattr(builtins, "__import__", fake_import)
    with pytest.raises(CatalogError, match="not installed"):
        JokeCatalog().jokes("en", "neutral")
