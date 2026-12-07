"""Regression tests for defects found in the final engineering audit."""

from __future__ import annotations

import json
import logging
import sqlite3

import pytest

from pyjokes_studio.core.errors import ExportError, StorageError
from pyjokes_studio.core.export import FORMATS, export_jokes, extension_from_filter
from pyjokes_studio.core.logging_setup import configure_logging, shutdown_logging
from pyjokes_studio.core.models import Joke
from pyjokes_studio.core.settings import Settings, SettingsStore
from pyjokes_studio.core.storage import Store

FIELDS = ("theme", "language", "category", "comment_style")
BAD_VALUES = [
    [],
    [1, 2],
    ["dark"],
    {},
    {"a": 1},
    {"theme": "dark"},
    None,
    True,
    False,
    0,
    7,
    -1,
    3.14,
    float("inf"),
    "",
    " ",
    "DARK",
    "\x00",
    "x" * 10_000,
    [[[[]]]],
]


# --------------------------------------------------------------------------- settings
@pytest.mark.parametrize("field", FIELDS)
@pytest.mark.parametrize("bad", BAD_VALUES, ids=repr)
@pytest.mark.parametrize("languages", [None, {"en", "de"}], ids=["no-langs", "langs"])
def test_malformed_field_never_crashes_and_resets_to_default(tmp_path, field, bad, languages):
    path = tmp_path / "s.json"
    # float("inf") is non-standard JSON, but Python writes/reads it: include it deliberately.
    path.write_text(json.dumps({field: bad}), encoding="utf-8")
    loaded = SettingsStore(path).load(languages)
    assert getattr(loaded, field) == getattr(Settings(), field)
    assert loaded == loaded.validated(languages)  # result is always a fixed point


@pytest.mark.parametrize("bad", BAD_VALUES, ids=repr)
def test_all_fields_malformed_at_once(tmp_path, bad):
    path = tmp_path / "s.json"
    path.write_text(json.dumps(dict.fromkeys(FIELDS, bad)), encoding="utf-8")
    assert SettingsStore(path).load({"en"}) == Settings()


@pytest.mark.parametrize("bad", BAD_VALUES, ids=repr)
def test_validated_accepts_arbitrary_runtime_values(bad):
    """``validated`` is public API; it must not depend on values having come from JSON."""
    s = Settings(theme=bad, language=bad, category=bad, comment_style=bad)  # type: ignore[arg-type]
    assert s.validated({"en"}) == Settings()
    assert s.validated() == Settings()


@pytest.mark.parametrize(
    "content",
    [
        "",
        "   \n",
        "null",
        "[]",
        '"just a string"',
        "42",
        "true",
        "{",
        '{"theme": ',
        "{'theme': 'dark'}",
        "\x00\x01\x02",
        '{"theme":"light"} trailing garbage',
        "[" * 200_000,  # absurd nesting: json raises RecursionError, not ValueError
        '{"a":' * 50_000,
    ],
    ids=lambda c: repr(c[:25]),
)
def test_malformed_documents_fall_back_to_defaults(tmp_path, content):
    path = tmp_path / "s.json"
    path.write_text(content, encoding="utf-8", errors="surrogatepass")
    assert SettingsStore(path).load() == Settings()


def test_binary_garbage_and_invalid_utf8(tmp_path):
    path = tmp_path / "s.json"
    path.write_bytes(b"\xff\xfe\x00\x81" * 64)
    assert SettingsStore(path).load() == Settings()


def test_settings_path_is_a_directory(tmp_path):
    (tmp_path / "s.json").mkdir()
    assert SettingsStore(tmp_path / "s.json").load() == Settings()


def test_valid_values_survive_next_to_invalid_ones(tmp_path):
    path = tmp_path / "s.json"
    path.write_text(
        json.dumps(
            {"theme": "light", "language": ["en"], "category": "chuck", "comment_style": {}}
        ),
        encoding="utf-8",
    )
    loaded = SettingsStore(path).load({"en"})
    assert (loaded.theme, loaded.language, loaded.category, loaded.comment_style) == (
        "light",
        "en",
        "chuck",
        "python",
    )


def test_language_defaults_to_known_catalogue_codes_when_none_supplied():
    assert Settings(language="de").validated().language == "de"
    assert Settings(language="klingon").validated().language == "en"


# ---------------------------------------------------------------------------- storage
def test_locked_database_is_never_quarantined(tmp_path, monkeypatch):
    """DATA-LOSS regression: a busy/locked DB used to be renamed to *.corrupt-* and replaced."""
    path = tmp_path / "keep.db"
    store = Store.open(path)
    store.add_favourite(Joke.create("precious", "en", "neutral"))
    store.close()

    def locked(*_a, **_k):
        raise sqlite3.OperationalError("database is locked")

    monkeypatch.setattr(sqlite3, "connect", locked)
    with pytest.raises(StorageError, match="locked"):
        Store.open(path)
    monkeypatch.undo()
    assert path.exists()
    assert not list(tmp_path.glob("*.corrupt-*"))
    reopened = Store.open(path)
    assert [j.text for j in reopened.favourites()] == ["precious"]
    reopened.close()


def test_database_path_that_is_a_directory_is_not_moved(tmp_path):
    folder = tmp_path / "studio.sqlite3"
    folder.mkdir()
    (folder / "marker").write_text("x")
    with pytest.raises(StorageError):
        Store.open(folder)
    assert (folder / "marker").exists()
    assert not list(tmp_path.glob("*.corrupt-*"))


def test_database_with_missing_tables_is_treated_as_damaged(tmp_path):
    path = tmp_path / "half.db"
    conn = sqlite3.connect(path)
    conn.execute("PRAGMA user_version = 1")  # claims our schema, contains nothing
    conn.commit()
    conn.close()
    s = Store.open(path)
    assert s.favourites() == []
    s.close()
    assert len(list(tmp_path.glob("half.db.corrupt-*"))) == 1


def test_bad_history_rows_do_not_break_history_or_stats(tmp_path, clock):
    s = Store.open(tmp_path / "rows.db", clock=clock)
    s.record_view(Joke.create("good", "en", "neutral"))
    s._conn.execute(
        "INSERT INTO history(joke_id,language,category,text,viewed_at,day)"
        " VALUES('x','en','neutral','bad','garbage','not-a-date')"
    )
    s._conn.commit()
    assert [h.joke.text for h in s.history()] == ["good"]
    stats = s.stats()
    assert stats.total_views == 2 and stats.streak_days == 1
    s.close()


# ----------------------------------------------------------------------------- export
def test_unencodable_text_is_an_export_error_and_leaves_no_files(tmp_path):
    bad = Joke("id", "lone surrogate \ud800", "en", "neutral")  # unreachable via pyjokes; defensive
    with pytest.raises(ExportError):
        export_jokes([bad], tmp_path / "x.json")
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize(
    ("selected", "expected"),
    [
        ("CSV (spreadsheet) (*.csv)", ".csv"),
        ("Markdown (*.md)", ".md"),
        ("Plain text (*.txt)", ".txt"),
        ("JSON (*.json)", ".json"),
        ("", ".json"),
        ("Something else", ".json"),
    ],
)
def test_extension_from_filter(selected, expected):
    assert extension_from_filter(selected) == expected
    assert expected in FORMATS


# ----------------------------------------------------------------------------- logging
def test_shutdown_logging_releases_the_log_file(tmp_path):
    log_file = tmp_path / "logs" / "a.log"
    logger = configure_logging(log_file)
    logger.info("x")
    shutdown_logging()
    assert logger.handlers == []
    log_file.unlink()  # would fail on Windows if the handler still held it open
    shutdown_logging()  # idempotent
    assert logging.getLogger("pyjokes_studio").handlers == []


# ----------------------------------------------- languages with a missing category (final audit)
def test_languages_without_a_chuck_category_are_not_hidden():
    """Regression: pyjokes 0.8.3 ships French, Swedish, Basque, Galician and Lithuanian with only
    'neutral' jokes. A missing category used to make the whole language unavailable (116 jokes)."""
    import pyjokes

    from pyjokes_studio.core.catalog import LANGUAGE_NAMES, JokeCatalog

    catalog = JokeCatalog()
    offered = {lang.code: lang.count for lang in catalog.languages()}
    expected: dict[str, int] = {}
    for code in LANGUAGE_NAMES:  # independent ground truth read straight from pyjokes
        texts: set[str] = set()
        for category in ("neutral", "chuck"):
            try:
                texts |= {
                    t.strip()
                    for t in pyjokes.get_jokes(language=code, category=category)
                    if t.strip()
                }
            except pyjokes.exc.CategoryNotFoundError:
                continue
        if texts:
            expected[code] = len(texts)
    assert offered == expected
    for code in ("eu", "fr", "gl", "lt", "sv"):
        assert code in offered, code
        assert catalog.jokes(code, "chuck") == ()  # empty, not an error
        assert len(catalog.jokes(code, "neutral")) == offered[code] == len(catalog.jokes(code))


def test_loader_treats_missing_category_as_empty_but_other_errors_as_errors():
    from pyjokes_studio.core.catalog import _pyjokes_loader
    from pyjokes_studio.core.errors import CatalogError

    assert _pyjokes_loader("fr", "chuck") == []
    assert len(_pyjokes_loader("fr", "neutral")) == 26
    with pytest.raises(CatalogError, match="xx"):
        _pyjokes_loader("xx", "neutral")  # unknown language is still an error


def test_a_language_that_genuinely_fails_to_load_is_skipped_not_fatal():
    """With real data no language fails any more, so cover the defensive path explicitly."""
    from pyjokes_studio.core.catalog import JokeCatalog
    from pyjokes_studio.core.errors import CatalogError

    def loader(language: str, category: str) -> list[str]:
        if language == "fr":
            raise CatalogError("simulated broken language")
        return [f"{language}-{category}-joke"] if language in {"en", "de"} else []

    catalog = JokeCatalog(loader=loader)
    assert [lang.code for lang in catalog.languages()] == ["de", "en"]  # fr skipped, others kept
    joke = catalog.jokes("en")[0]
    assert catalog.get(joke.id) == joke  # index building tolerates the failing language
    with pytest.raises(CatalogError, match="simulated"):
        catalog.jokes("fr")
