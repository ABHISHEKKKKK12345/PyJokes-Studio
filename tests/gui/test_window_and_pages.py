from __future__ import annotations

import datetime as dt
import json

import pytest
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QMessageBox

from pyjokes_studio.core.errors import StorageError
from pyjokes_studio.gui.main_window import NAV
from pyjokes_studio.gui.pages.browser import BrowserPage
from pyjokes_studio.gui.pages.daily import DailyPage
from pyjokes_studio.gui.pages.discover import DiscoverPage
from pyjokes_studio.gui.pages.settings import SettingsPage


def test_every_nav_entry_opens_its_page(window):
    for key, _label, _icon in NAV:
        window.navigate(key)
        assert window.current_key() == key
        assert window.nav_buttons[key].isChecked()
        assert window.stack.currentWidget().isVisible()


def test_starts_on_discover_with_a_joke_recorded(window, state):
    assert window.current_key() == "discover"
    assert window.pages["discover"].view.joke() is not None
    assert len(state.store.history()) == 1


def test_discover_new_previous_and_forward_trail(window):
    page: DiscoverPage = window.pages["discover"]
    first = page.view.joke()
    assert not page.prev_btn.isEnabled()
    page.new_joke()
    second = page.view.joke()
    assert page.prev_btn.isEnabled()
    page.previous_joke()
    assert page.view.joke() == first
    page.new_joke()  # forward through trail: no new history entry
    assert page.view.joke() == second
    assert len(window.state.store.history()) == 2
    page.previous_joke()
    page.previous_joke()  # at start: no-op
    assert page.view.joke() == first


def test_discover_filters_drive_settings_and_results(window, state):
    page: DiscoverPage = window.pages["discover"]
    page.category_combo.setCurrentIndex(page.category_combo.findData("chuck"))
    page.category_combo.activated.emit(page.category_combo.currentIndex())
    assert state.settings.category == "chuck"
    assert page.view.joke().category == "chuck"
    page.language_combo.setCurrentIndex(page.language_combo.findData("de"))
    page.language_combo.activated.emit(page.language_combo.currentIndex())
    # de has no chuck jokes: the user sees a message instead of a crash
    assert page.view.joke() is None
    assert state.settings_store.path.exists()


def test_discover_empty_pool_is_reported(window, messages):
    window.state.update_settings(language="de", category="chuck")
    page: DiscoverPage = window.pages["discover"]
    page._trail.clear()
    page._pos = -1
    page.new_joke()
    assert page.view.joke() is None
    assert any(lvl == "error" for _m, lvl in messages)


def test_favourite_toggle_persists_and_updates_pages(window, state):
    page = window.pages["discover"]
    joke = page.view.joke()
    window.pages["discover"].toggle_favourite()
    assert state.store.is_favourite(joke.id)
    assert page.view.fav_btn.isChecked() and page.view.fav_btn.text() == "Favourited"
    window.navigate("favourites")
    fav_page: BrowserPage = window.pages["favourites"]
    assert fav_page.list.count() == 1
    fav_page.view.toggle_favourite()  # un-favourite from within favourites
    assert fav_page.list.count() == 0
    assert "No favourites" in fav_page.view.text.text()
    assert not state.store.is_favourite(joke.id)


def test_store_failure_surfaces_as_error_toast(window, state, messages, monkeypatch):
    def boom(_):
        raise StorageError("disk full")

    monkeypatch.setattr(state.store, "add_favourite", boom)
    window.pages["discover"].toggle_favourite()
    assert ("disk full", "error") in messages


def test_clipboard_copy_joke_and_comment(window, messages):
    view = window.pages["discover"].view
    view.copy_joke()
    assert QGuiApplication.clipboard().text() == view.joke().text
    view.style_combo.setCurrentIndex(view.style_combo.findData("sql"))
    view.copy_comment()
    assert QGuiApplication.clipboard().text().startswith("-- ")
    assert any("comment" in m for m, _ in messages)


def test_comment_style_choice_is_persisted(window, state):
    view = window.pages["discover"].view
    view.style_combo.setCurrentIndex(view.style_combo.findData("c_line"))
    view.style_combo.activated.emit(view.style_combo.currentIndex())
    assert state.settings.comment_style == "c_line"
    assert json.loads(state.settings_store.path.read_text())["comment_style"] == "c_line"


def test_keyboard_actions(window, state):
    window._new_joke()
    window._favourite()
    assert state.store.favourite_ids()
    window.navigate("settings")
    window._new_joke()  # jumps back to Discover
    assert window.current_key() == "discover"
    window.navigate("settings")
    window._favourite()  # settings has no joke view: harmless no-op


def test_library_search_and_filters(window):
    window.navigate("library")
    lib: BrowserPage = window.pages["library"]
    assert lib.list.count() == 4  # default language en
    lib.search.setText("bug")
    assert lib.list.count() == 2
    lib.search.setText("nothing-matches-this")
    assert lib.list.count() == 0
    assert "No jokes match" in lib.view.text.text()
    lib.search.setText("")
    lib.language_combo.setCurrentIndex(0)
    lib.reload()
    assert lib.list.count() == 5
    lib.category_combo.setCurrentIndex(lib.category_combo.findData("chuck"))
    lib.reload()
    assert lib.list.count() == 1
    lib.list.setCurrentRow(0)
    assert lib.view.joke().category == "chuck"


def test_browser_rejects_unknown_mode(state):
    with pytest.raises(ValueError):
        BrowserPage(state, "nope")


def test_history_page_filter_and_clear(window, state, monkeypatch):
    window.pages["discover"].new_joke()
    window.navigate("history")
    page: BrowserPage = window.pages["history"]
    assert page.list.count() == 2
    page.search.setText("zzzz")
    assert page.list.count() == 0
    page.search.setText("")
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.StandardButton.No)
    page.clear_history()
    assert page.list.count() == 2
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.StandardButton.Yes)
    page.clear_history()
    assert page.list.count() == 0 and not page.clear_btn.isEnabled()
    assert state.store.history() == []


def test_history_clear_failure(window, state, messages, monkeypatch):
    window.navigate("history")
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.StandardButton.Yes)
    monkeypatch.setattr(
        state.store, "clear_history", lambda: (_ for _ in ()).throw(StorageError("locked"))
    )
    window.pages["history"].clear_history()
    assert ("locked", "error") in messages


def test_browser_reports_store_failure(window, state, messages, monkeypatch):
    monkeypatch.setattr(
        state.store, "history", lambda *a, **k: (_ for _ in ()).throw(StorageError("bad"))
    )
    window.navigate("history")
    assert ("bad", "error") in messages
    assert window.pages["history"].list.count() == 0


def test_export_flow(window, state, messages, tmp_path, monkeypatch):
    window.pages["discover"].toggle_favourite()
    window.navigate("favourites")
    page: BrowserPage = window.pages["favourites"]
    target = tmp_path / "out" / "mine.csv"
    monkeypatch.setattr(page, "_choose_export_path", lambda: target)
    page.export_favourites()
    assert target.read_text(encoding="utf-8").startswith("id,language")
    assert any("Exported 1" in m for m, _ in messages)

    monkeypatch.setattr(page, "_choose_export_path", lambda: None)  # cancelled
    page.export_favourites()

    blocker = tmp_path / "blocker"
    blocker.write_text("x")
    monkeypatch.setattr(page, "_choose_export_path", lambda: blocker / "x.json")
    page.export_favourites()
    assert any(lvl == "error" for _m, lvl in messages)


def test_export_with_no_favourites_reports_nothing_to_export(
    window, messages, tmp_path, monkeypatch
):
    window.navigate("favourites")
    page = window.pages["favourites"]
    assert not page.export_btn.isEnabled()
    monkeypatch.setattr(page, "_choose_export_path", lambda: tmp_path / "e.json")
    page.export_favourites()
    assert any("nothing to export" in m.lower() for m, _ in messages)


def test_daily_page_is_deterministic_and_records_once(window, state):
    page: DailyPage = window.pages["daily"]
    page._today = dt.date(2026, 5, 5)
    window.navigate("daily")
    joke = page.view.joke()
    assert joke == state.catalog.daily(dt.date(2026, 5, 5), "en")
    before = len(state.store.history())
    window.navigate("daily")
    assert len(state.store.history()) == before
    assert page.library.value.text() == "4"
    assert int(page.seen.value.text()) >= 1
    assert page.streak.value.text() == "1"
    assert "2026" in page.subtitle.text()


def test_daily_page_empty_pool(window, messages):
    window.state.update_settings(language="de", category="chuck")
    window.pages["daily"].refresh()
    assert window.pages["daily"].view.joke() is None
    assert any(lvl == "error" for _m, lvl in messages)


def test_daily_stats_failure(window, state, messages, monkeypatch):
    monkeypatch.setattr(state.store, "stats", lambda: (_ for _ in ()).throw(StorageError("nope")))
    window.pages["daily"].refresh_stats()
    assert ("nope", "error") in messages


def test_settings_page_changes_apply(window, state):
    page: SettingsPage = window.pages["settings"]
    page.theme_combo.setCurrentIndex(page.theme_combo.findData("light"))
    page.theme_combo.activated.emit(0)
    assert state.settings.theme == "light"
    assert state.palette.name == "light"
    page.language_combo.setCurrentIndex(page.language_combo.findData("de"))
    page.language_combo.activated.emit(0)
    page.category_combo.setCurrentIndex(page.category_combo.findData("neutral"))
    page.category_combo.activated.emit(0)
    page.style_combo.setCurrentIndex(page.style_combo.findData("sql"))
    page.style_combo.activated.emit(0)
    s = state.settings
    assert (s.language, s.category, s.comment_style) == ("de", "neutral", "sql")
    # Other widgets follow:
    assert window.pages["discover"].language_combo.currentData() == "de"
    assert window.pages["discover"].view.style_combo.currentData() == "sql"


def test_system_theme_follow(window, state):
    state.update_settings(theme="system")
    window._on_system_scheme()
    assert state.palette.name in {"dark", "light"}
    state.update_settings(theme="dark")
    window._on_system_scheme()  # no-op for non-system themes
    assert state.palette.name == "dark"


def test_settings_save_failure_is_reported_but_applied(window, state, messages, monkeypatch):
    from pyjokes_studio.core.errors import SettingsError

    monkeypatch.setattr(
        state.settings_store, "save", lambda s: (_ for _ in ()).throw(SettingsError("ro"))
    )
    state.update_settings(theme="light")
    assert state.settings.theme == "light"
    assert ("ro", "error") in messages


def test_settings_noop_does_not_emit(window, state, qtbot):
    with qtbot.assertNotEmitted(state.settings_changed):
        state.update_settings(theme=state.settings.theme)


def test_open_folder_and_linkedin(window, messages, monkeypatch):
    from PySide6.QtGui import QDesktopServices

    opened = []
    monkeypatch.setattr(
        QDesktopServices, "openUrl", lambda url: opened.append(url.toString()) or True
    )
    page: SettingsPage = window.pages["settings"]
    page.open_data.click()
    page.linkedin_btn.click()
    assert opened[0].startswith("file:")
    assert opened[1] == "https://www.linkedin.com/in/abhishek-srivastava-1538461b1"

    monkeypatch.setattr(QDesktopServices, "openUrl", lambda url: False)
    page.open_logs.click()
    page.linkedin_btn.click()
    assert sum(1 for _m, lvl in messages if lvl == "error") == 2


def test_open_folder_failure(window, messages, tmp_path):
    blocker = tmp_path / "f"
    blocker.write_text("x")
    window.pages["settings"].open_path(blocker / "sub")
    assert any("Cannot access folder" in m for m, _ in messages)


def test_toast_shows_and_hides(window, state, qtbot):
    state.info("Hello toast")
    assert window.toast.isVisible() and window.toast.text.text() == "Hello toast"
    state.notify.emit("Bad thing", "error")
    assert "Bad thing" in window.toast.text.text()
    window.toast._timer.timeout.emit()
    assert not window.toast.isVisible()
