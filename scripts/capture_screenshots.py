"""Render real application screenshots (offscreen) into docs/screenshots.

Usage:  QT_QPA_PLATFORM=offscreen python scripts/capture_screenshots.py
Uses a throw-away profile and seeded randomness so output is reproducible.
"""

from __future__ import annotations

import datetime as dt
import os
import random
import shutil
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QRect  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from pyjokes_studio.core.catalog import JokeCatalog  # noqa: E402
from pyjokes_studio.core.paths import AppPaths  # noqa: E402
from pyjokes_studio.core.settings import Settings, SettingsStore  # noqa: E402
from pyjokes_studio.core.storage import Store  # noqa: E402
from pyjokes_studio.gui.main_window import MainWindow  # noqa: E402
from pyjokes_studio.gui.pages.daily import DailyPage  # noqa: E402
from pyjokes_studio.gui.pages.discover import DiscoverPage  # noqa: E402
from pyjokes_studio.gui.state import AppState  # noqa: E402
from pyjokes_studio.gui.theme import load_fonts, mono_family  # noqa: E402

OUT = Path(__file__).resolve().parent.parent / "docs" / "screenshots"


PINNED_DISCOVER_JOKE = "Chuck Norris is the ultimate mutex, all threads fear him."


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    random.seed(2026)  # the window picks its first joke from the global RNG while it is built
    app = QApplication(sys.argv[:1])
    # Fixed location so the path shown on the Settings page is identical on every run.
    tmp = Path(tempfile.gettempdir()) / "pyjokes-studio-shots"
    shutil.rmtree(tmp, ignore_errors=True)
    paths = AppPaths(tmp / "data", tmp / "logs")
    paths.ensure()

    # A believable week of use: history over several days plus a few favourites.
    base = dt.datetime.now().astimezone()
    clock_now = [base - dt.timedelta(days=4)]
    store = Store.open(paths.database, clock=lambda: clock_now[0])
    catalog = JokeCatalog()
    rng = random.Random(7)
    pool = list(catalog.jokes("en", "neutral"))
    rng.shuffle(pool)
    for day in range(5):
        clock_now[0] = base - dt.timedelta(days=4 - day)
        for joke in pool[day * 4 : day * 4 + 4]:
            store.record_view(joke)
    for joke in pool[:5]:
        store.add_favourite(joke)

    settings_store = SettingsStore(paths.settings_file)
    state = AppState(catalog, store, settings_store, Settings(theme="dark"))
    # Pretend to be a 1920x1080 desktop (work area minus a 40px taskbar) so the window is not
    # shrunk to the tiny offscreen screen; the images then always show the same 1280x800 window.
    window = MainWindow(
        state,
        paths,
        load_fonts(),
        mono_family(),
        available_geometry=lambda: QRect(0, 0, 1920, 1040),
    )
    # Show one specific joke on Discover and pin Daily to a fixed date, so the images are
    # byte-for-byte reproducible no matter what the random number generator does.
    discover = window.pages["discover"]
    daily = window.pages["daily"]
    assert isinstance(discover, DiscoverPage) and isinstance(daily, DailyPage)
    pinned = next(j for j in catalog.jokes("en", "chuck") if j.text == PINNED_DISCOVER_JOKE)
    discover._trail = [pinned]  # noqa: SLF001
    discover._pos = 0  # noqa: SLF001
    discover._show(pinned)  # noqa: SLF001
    state.record_view(pinned)
    daily._today = dt.date(2026, 1, 15)  # noqa: SLF001

    window.resize(1280, 800)
    window.show()

    def shot(name: str) -> None:
        app.processEvents()
        window.grab().save(str(OUT / f"{name}.png"), "PNG")
        print("saved", name)

    window.navigate("discover")
    discover._show(pinned)  # noqa: SLF001 - navigate() may have refreshed the page
    shot("discover-dark")
    window.navigate("daily")
    shot("daily-dark")
    window.navigate("library")
    library = window.pages["library"]
    library.search.setText("bug")  # type: ignore[attr-defined]
    shot("library-dark")
    window.navigate("favourites")
    shot("favourites-dark")
    window.navigate("settings")
    shot("settings-dark")
    state.update_settings(theme="light")
    window.navigate("discover")
    discover._show(pinned)  # noqa: SLF001
    shot("discover-light")
    store.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
