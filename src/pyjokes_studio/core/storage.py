"""SQLite persistence for favourites and viewing history."""

from __future__ import annotations

import datetime as dt
import logging
import sqlite3
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from pyjokes_studio.core.errors import StorageError
from pyjokes_studio.core.models import Joke, Stats

log = logging.getLogger(__name__)

SCHEMA_VERSION = 1
HISTORY_LIMIT = 1000

_SCHEMA = """
CREATE TABLE favourites (
    joke_id   TEXT PRIMARY KEY,
    language  TEXT NOT NULL,
    category  TEXT NOT NULL,
    text      TEXT NOT NULL,
    added_at  TEXT NOT NULL
);
CREATE TABLE history (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    joke_id   TEXT NOT NULL,
    language  TEXT NOT NULL,
    category  TEXT NOT NULL,
    text      TEXT NOT NULL,
    viewed_at TEXT NOT NULL,
    day       TEXT NOT NULL
);
CREATE INDEX idx_history_day ON history(day);
CREATE INDEX idx_history_joke ON history(joke_id);
"""


@dataclass(frozen=True, slots=True)
class HistoryEntry:
    joke: Joke
    viewed_at: dt.datetime


class Store:
    """Thin repository over a SQLite database.

    Joke text is snapshotted so favourites remain intact if ``pyjokes`` changes.
    Use :meth:`open` to get a connection that self-heals from a corrupted file.
    """

    def __init__(
        self,
        conn: sqlite3.Connection,
        clock: Callable[[], dt.datetime] | None = None,
    ) -> None:
        self._conn = conn
        self._clock = clock or (lambda: dt.datetime.now().astimezone())

    # ---------------------------------------------------------------- lifecycle
    @classmethod
    def open(cls, path: Path, clock: Callable[[], dt.datetime] | None = None) -> Store:
        """Open (or create) the database, quarantining it if it is corrupt."""
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            raise StorageError(f"Cannot create data folder: {exc.strerror or exc}") from exc
        try:
            return cls(cls._connect(path), clock)
        except sqlite3.OperationalError as exc:
            # Locked by another instance, read-only, permission denied, path is a folder, ...
            # The file itself may be perfectly healthy, so it must NEVER be moved aside here.
            raise StorageError(
                f"The database could not be opened (is another copy of the app using it?): {exc}"
            ) from exc
        except sqlite3.DatabaseError as exc:
            backup = path.with_name(f"{path.name}.corrupt-{dt.datetime.now():%Y%m%d%H%M%S}")
            log.error("Database %s is unusable (%s); moving to %s", path, exc, backup)
            try:
                path.replace(backup)
                return cls(cls._connect(path), clock)
            except (OSError, sqlite3.Error) as exc2:
                raise StorageError(
                    f"The database is damaged and could not be reset: {exc2}"
                ) from exc2
        except OSError as exc:
            raise StorageError(f"Cannot open database: {exc.strerror or exc}") from exc

    @staticmethod
    def _connect(path: Path) -> sqlite3.Connection:
        conn = sqlite3.connect(path)
        try:
            version = conn.execute("PRAGMA user_version").fetchone()[0]
            if version == 0:
                if conn.execute("SELECT count(*) FROM sqlite_master").fetchone()[0] == 0:
                    conn.executescript(_SCHEMA)
                    conn.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
                    conn.commit()
                else:
                    raise sqlite3.DatabaseError("unrecognised database layout")
            elif version != SCHEMA_VERSION:
                raise sqlite3.DatabaseError(f"unsupported schema version {version}")
            try:
                conn.execute("SELECT count(*) FROM favourites").fetchone()
                conn.execute("SELECT count(*) FROM history").fetchone()
            except sqlite3.OperationalError as exc:  # tables missing => damaged, not "busy"
                raise sqlite3.DatabaseError(f"incomplete schema: {exc}") from exc
        except sqlite3.Error:
            conn.close()
            raise
        return conn

    def close(self) -> None:
        self._conn.close()

    @contextmanager
    def _tx(self) -> Iterator[sqlite3.Connection]:
        try:
            with self._conn:
                yield self._conn
        except sqlite3.Error as exc:
            log.exception("Database operation failed")
            raise StorageError(f"Database error: {exc}") from exc

    # --------------------------------------------------------------- favourites
    def add_favourite(self, joke: Joke) -> None:
        with self._tx() as c:
            c.execute(
                "INSERT OR IGNORE INTO favourites VALUES (?,?,?,?,?)",
                (joke.id, joke.language, joke.category, joke.text, self._clock().isoformat()),
            )

    def remove_favourite(self, joke_id: str) -> None:
        with self._tx() as c:
            c.execute("DELETE FROM favourites WHERE joke_id = ?", (joke_id,))

    def is_favourite(self, joke_id: str) -> bool:
        with self._tx() as c:
            return (
                c.execute("SELECT 1 FROM favourites WHERE joke_id=?", (joke_id,)).fetchone()
                is not None
            )

    def favourite_ids(self) -> set[str]:
        with self._tx() as c:
            return {r[0] for r in c.execute("SELECT joke_id FROM favourites")}

    def favourites(self) -> list[Joke]:
        """Newest first."""
        with self._tx() as c:
            rows = c.execute(
                "SELECT joke_id, text, language, category FROM favourites ORDER BY added_at DESC, rowid DESC"
            ).fetchall()
        return [Joke(r[0], r[1], r[2], r[3]) for r in rows]

    # ------------------------------------------------------------------ history
    def record_view(self, joke: Joke) -> None:
        now = self._clock()
        with self._tx() as c:
            c.execute(
                "INSERT INTO history (joke_id, language, category, text, viewed_at, day) VALUES (?,?,?,?,?,?)",
                (
                    joke.id,
                    joke.language,
                    joke.category,
                    joke.text,
                    now.isoformat(),
                    now.date().isoformat(),
                ),
            )
            c.execute(
                "DELETE FROM history WHERE id NOT IN (SELECT id FROM history ORDER BY id DESC LIMIT ?)",
                (HISTORY_LIMIT,),
            )

    def history(self, limit: int = 200) -> list[HistoryEntry]:
        with self._tx() as c:
            rows = c.execute(
                "SELECT joke_id, text, language, category, viewed_at FROM history ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()
        entries: list[HistoryEntry] = []
        for r in rows:
            try:
                viewed = dt.datetime.fromisoformat(r[4])
            except ValueError:
                log.warning("Skipping history row with invalid timestamp %r", r[4])
                continue
            entries.append(HistoryEntry(Joke(r[0], r[1], r[2], r[3]), viewed))
        return entries

    def clear_history(self) -> None:
        with self._tx() as c:
            c.execute("DELETE FROM history")

    def recent_ids(self, limit: int = 20) -> list[str]:
        with self._tx() as c:
            return [
                r[0]
                for r in c.execute("SELECT joke_id FROM history ORDER BY id DESC LIMIT ?", (limit,))
            ]

    # -------------------------------------------------------------------- stats
    def stats(self) -> Stats:
        with self._tx() as c:
            favs = c.execute("SELECT count(*) FROM favourites").fetchone()[0]
            seen = c.execute("SELECT count(DISTINCT joke_id) FROM history").fetchone()[0]
            views = c.execute("SELECT count(*) FROM history").fetchone()[0]
            raw_days = [r[0] for r in c.execute("SELECT DISTINCT day FROM history")]
        days: list[dt.date] = []
        for raw in raw_days:
            try:
                days.append(dt.date.fromisoformat(raw))
            except (ValueError, TypeError):
                log.warning("Ignoring history row with invalid day %r", raw)
        return Stats(favs, seen, views, compute_streak(days, self._clock().date()))


def compute_streak(days: list[dt.date], today: dt.date) -> int:
    """Consecutive active days ending today (or yesterday, so the streak isn't lost at midnight)."""
    active = set(days)
    cursor = today if today in active else today - dt.timedelta(days=1)
    streak = 0
    while cursor in active:
        streak += 1
        cursor -= dt.timedelta(days=1)
    return streak
