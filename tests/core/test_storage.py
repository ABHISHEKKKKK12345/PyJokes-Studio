import datetime as dt
import sqlite3

import pytest

from pyjokes_studio.core.errors import StorageError
from pyjokes_studio.core.models import Joke
from pyjokes_studio.core.storage import HISTORY_LIMIT, Store, compute_streak

J1 = Joke.create("one", "en", "neutral")
J2 = Joke.create("two", "en", "chuck")


def test_favourites_lifecycle(store):
    assert not store.is_favourite(J1.id)
    store.add_favourite(J1)
    store.add_favourite(J1)  # idempotent
    store.add_favourite(J2)
    assert store.is_favourite(J1.id)
    assert [j.text for j in store.favourites()] == ["two", "one"]  # newest first
    assert store.favourite_ids() == {J1.id, J2.id}
    store.remove_favourite(J1.id)
    store.remove_favourite("missing")  # harmless
    assert store.favourite_ids() == {J2.id}


def test_history_and_recent_ids(store, clock):
    store.record_view(J1)
    clock.now += dt.timedelta(minutes=1)
    store.record_view(J2)
    hist = store.history()
    assert [h.joke.text for h in hist] == ["two", "one"]
    assert hist[0].viewed_at > hist[1].viewed_at
    assert store.recent_ids(1) == [J2.id]
    store.clear_history()
    assert store.history() == []


def test_history_is_capped(store):
    for i in range(HISTORY_LIMIT + 25):
        store.record_view(Joke.create(f"j{i}", "en", "neutral"))
    assert len(store.history(limit=HISTORY_LIMIT + 100)) == HISTORY_LIMIT


def test_stats_and_streak(store, clock):
    store.add_favourite(J1)
    for offset in (0, 1, 2, 4):  # gap at day 3 ends the streak at 3
        clock.now = dt.datetime(2026, 3, 10, tzinfo=dt.timezone.utc) - dt.timedelta(days=offset)
        store.record_view(J1 if offset % 2 else J2)
    clock.now = dt.datetime(2026, 3, 10, 12, tzinfo=dt.timezone.utc)
    stats = store.stats()
    assert (stats.favourites, stats.jokes_seen, stats.total_views, stats.streak_days) == (
        1,
        2,
        4,
        3,
    )


def test_streak_rules():
    today = dt.date(2026, 3, 10)
    d = dt.timedelta
    assert compute_streak([], today) == 0
    assert compute_streak([today - d(days=1), today - d(days=2)], today) == 2  # yesterday counts
    assert compute_streak([today - d(days=2)], today) == 0
    assert compute_streak([today], today) == 1


def test_persistence_across_reopen(tmp_path):
    path = tmp_path / "p.db"
    s = Store.open(path)
    s.add_favourite(J1)
    s.close()
    s2 = Store.open(path)
    assert s2.is_favourite(J1.id)
    s2.close()


def test_corrupt_database_is_quarantined(tmp_path):
    path = tmp_path / "bad.db"
    path.write_bytes(b"this is definitely not sqlite" * 50)
    s = Store.open(path)
    assert s.favourites() == []
    s.close()
    assert list(tmp_path.glob("bad.db.corrupt-*"))


def test_foreign_database_is_quarantined(tmp_path):
    path = tmp_path / "foreign.db"
    conn = sqlite3.connect(path)
    conn.execute("CREATE TABLE other(x)")
    conn.commit()
    conn.close()
    Store.open(path).close()
    assert list(tmp_path.glob("foreign.db.corrupt-*"))


def test_newer_schema_is_quarantined(tmp_path):
    path = tmp_path / "new.db"
    conn = sqlite3.connect(path)
    conn.execute("PRAGMA user_version = 99")
    conn.commit()
    conn.close()
    Store.open(path).close()
    assert list(tmp_path.glob("new.db.corrupt-*"))


def test_unusable_location_raises_storage_error(tmp_path):
    blocker = tmp_path / "f"
    blocker.write_text("x")
    with pytest.raises(StorageError):
        Store.open(blocker / "sub" / "db.sqlite3")


def test_operations_after_close_become_storage_errors(tmp_path):
    s = Store.open(tmp_path / "c.db")
    s.close()
    with pytest.raises(StorageError):
        s.add_favourite(J1)
