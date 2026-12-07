"""GUI/application regression tests for defects found in the final audit."""

from __future__ import annotations

import json
import logging
from pathlib import Path

import pytest
from PySide6.QtWidgets import QFileDialog, QMessageBox

import pyjokes_studio.app as app_mod
from pyjokes_studio.core.errors import CatalogError, StorageError
from pyjokes_studio.core.settings import Settings, SettingsStore
from pyjokes_studio.gui.main_window import MainWindow
from pyjokes_studio.gui.state import AppState
from pyjokes_studio.gui.theme import load_fonts, mono_family


@pytest.mark.parametrize(
    "document",
    [
        {"theme": [], "language": {}, "category": None, "comment_style": ["python"]},
        {"comment_style": {"a": 1}},
        [1, 2, 3],
        None,
    ],
)
def test_startup_path_survives_malformed_settings_file(qtbot, catalog, store, paths, document):
    """Mirrors app.run(): load settings from disk -> build state -> build window -> open pages."""
    paths.settings_file.write_text(json.dumps(document), encoding="utf-8")
    settings_store = SettingsStore(paths.settings_file)
    settings = settings_store.load({lang.code for lang in catalog.languages()})
    assert settings == Settings()
    state = AppState(catalog, store, settings_store, settings)
    window = MainWindow(state, paths, load_fonts(), mono_family())
    qtbot.addWidget(window)
    window.show()
    for key in window.pages:
        window.navigate(key)


def test_update_settings_survives_broken_catalogue(window, state, messages, monkeypatch):
    monkeypatch.setattr(
        state.catalog, "languages", lambda: (_ for _ in ()).throw(CatalogError("catalogue down"))
    )
    state.update_settings(theme="light")
    assert state.settings.theme == "light"
    assert ("catalogue down", "error") in messages


def test_painting_the_list_never_queries_the_database(window, state, monkeypatch):
    window.navigate("library")
    page = window.pages["library"]

    def boom(*_a, **_k):
        raise AssertionError("database queried during paint")

    monkeypatch.setattr(state.store, "is_favourite", boom)
    monkeypatch.setattr(state.store, "favourite_ids", boom)
    page.list.viewport().repaint()
    page.list.grab()


def test_favourite_star_in_list_follows_toggles(window, state):
    window.navigate("library")
    page = window.pages["library"]
    joke = page.view.joke()
    assert joke.id not in page._fav_ids
    page.view.toggle_favourite()
    assert joke.id in page._fav_ids
    page.view.toggle_favourite()
    assert joke.id not in page._fav_ids


def test_failing_favourite_lookup_is_reported_not_raised(window, state, messages, monkeypatch):
    monkeypatch.setattr(
        state.store, "favourite_ids", lambda: (_ for _ in ()).throw(StorageError("ids failed"))
    )
    window.navigate("favourites")
    window.navigate("library")
    assert ("ids failed", "error") in messages


def test_export_dialog_filter_decides_extension(window, monkeypatch, tmp_path):
    page = window.pages["favourites"]
    calls = iter(
        [
            (str(tmp_path / "mine"), "CSV (spreadsheet) (*.csv)"),
            (str(tmp_path / "notes.favs"), "Markdown (*.md)"),
            (str(tmp_path / "keep.TXT"), "JSON (*.json)"),
            ("", ""),
        ]
    )
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *a, **k: next(calls))
    assert page._choose_export_path() == Path(tmp_path / "mine.csv")
    assert page._choose_export_path() == Path(tmp_path / "notes.favs.md")
    assert page._choose_export_path() == Path(tmp_path / "keep.TXT")  # explicit known suffix wins
    assert page._choose_export_path() is None


# ------------------------------------------------------------------ application bootstrap
def test_self_test_releases_log_file_and_removes_temp_profile(qapp, capsys, monkeypatch, tmp_path):
    import tempfile

    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    assert app_mod.main(["--self-test"]) == 0
    assert logging.getLogger("pyjokes_studio").handlers == []
    assert not list(tmp_path.glob("pyjokes-selftest-*"))
    assert "font Hanken Grotesk" in capsys.readouterr().out


def test_self_test_fails_when_bundled_font_is_missing(qapp, monkeypatch, tmp_path, capsys):
    """Guards PyInstaller builds: a spec that forgets assets/fonts must fail the smoke test."""
    import pyjokes_studio.gui.theme as theme

    monkeypatch.setattr(theme, "FONT_DIR", tmp_path / "no-fonts-here")
    shown = []
    monkeypatch.setattr(QMessageBox, "critical", lambda *a: shown.append(a[-1]))
    assert app_mod.main(["--self-test"]) == 1
    assert shown and "Bundled font" in shown[0]
    assert "Bundled font" in capsys.readouterr().err


def test_fatal_startup_error_still_cleans_up(qapp, monkeypatch, tmp_path):
    import tempfile

    from pyjokes_studio.core.catalog import JokeCatalog

    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    monkeypatch.setattr(
        JokeCatalog, "languages", lambda self: (_ for _ in ()).throw(CatalogError("x"))
    )
    monkeypatch.setattr(QMessageBox, "critical", lambda *a: None)
    assert app_mod.main(["--self-test"]) == 1
    assert logging.getLogger("pyjokes_studio").handlers == []
    assert not list(tmp_path.glob("pyjokes-selftest-*"))


def test_unopenable_database_is_a_clean_fatal_error(qapp, monkeypatch, capsys):
    from pyjokes_studio.core.storage import Store

    monkeypatch.setattr(
        Store,
        "open",
        classmethod(lambda cls, *a, **k: (_ for _ in ()).throw(StorageError("locked"))),
    )
    monkeypatch.setattr(QMessageBox, "critical", lambda *a: None)
    assert app_mod.main(["--self-test"]) == 1
    assert "locked" in capsys.readouterr().err


def test_every_pyjokes_language_is_selectable_and_empty_category_is_graceful(
    qtbot, paths, store, qapp
):
    """Discover offers all 13 languages; one without Chuck Norris jokes shows an empty state."""
    import random

    from pyjokes_studio.core.catalog import JokeCatalog

    real_state = AppState(JokeCatalog(), store, SettingsStore(paths.settings_file), Settings())
    window = MainWindow(real_state, paths, load_fonts(), mono_family())
    qtbot.addWidget(window)
    window.show()
    page = window.pages["discover"]
    page._rng = random.Random(3)  # noqa: SLF001
    codes = [page.language_combo.itemData(i) for i in range(page.language_combo.count())]
    assert codes == ["cs", "de", "en", "es", "eu", "fr", "gl", "hu", "it", "lt", "pl", "ru", "sv"]
    for code, category in (("fr", "all"), ("fr", "neutral"), ("sv", "all")):
        for combo, value in ((page.language_combo, code), (page.category_combo, category)):
            idx = combo.findData(value)
            combo.setCurrentIndex(idx)
            combo.activated.emit(idx)
        joke = page.view.joke()
        assert joke is not None and joke.language == code and joke.category == "neutral"
    idx = page.category_combo.findData("chuck")  # French has no Chuck Norris jokes
    page.category_combo.setCurrentIndex(idx)
    page.category_combo.activated.emit(idx)
    assert page.view.joke() is None
    assert "No jokes match" in page.view.text.text()
