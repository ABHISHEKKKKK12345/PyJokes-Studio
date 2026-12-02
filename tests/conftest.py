from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import datetime as dt
from collections.abc import Iterator
from pathlib import Path

import pytest

from pyjokes_studio.core.catalog import JokeCatalog
from pyjokes_studio.core.storage import Store

FAKE = {
    ("en", "neutral"): ["A bug is a feature.", "Debugging is fun", "Tabs vs spaces"],
    ("en", "chuck"): ["Chuck Norris compiles in his head."],
    ("de", "neutral"): ["Ein Fehler ist ein Merkmal."],
    ("de", "chuck"): [],
}


def fake_loader(language: str, category: str) -> list[str]:
    return list(FAKE.get((language, category), []))


@pytest.fixture(autouse=True)
def _isolated_home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PYJOKES_STUDIO_HOME", str(tmp_path / "home"))


@pytest.fixture
def catalog() -> JokeCatalog:
    return JokeCatalog(loader=fake_loader)


class Clock:
    def __init__(self, start: dt.datetime) -> None:
        self.now = start

    def __call__(self) -> dt.datetime:
        return self.now


@pytest.fixture
def clock() -> Clock:
    return Clock(dt.datetime(2026, 3, 10, 9, 0, tzinfo=dt.timezone.utc))


@pytest.fixture
def store(tmp_path: Path, clock: Clock) -> Iterator[Store]:
    s = Store.open(tmp_path / "db" / "s.sqlite3", clock=clock)
    yield s
    s.close()
