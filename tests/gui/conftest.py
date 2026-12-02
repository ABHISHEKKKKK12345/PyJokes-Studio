from __future__ import annotations

import random

import pytest

from pyjokes_studio.core.paths import resolve_paths
from pyjokes_studio.core.settings import Settings, SettingsStore
from pyjokes_studio.gui.main_window import MainWindow
from pyjokes_studio.gui.state import AppState
from pyjokes_studio.gui.theme import load_fonts, mono_family


@pytest.fixture
def paths():
    p = resolve_paths()
    p.ensure()
    return p


@pytest.fixture
def state(qapp, catalog, store, paths):
    return AppState(catalog, store, SettingsStore(paths.settings_file), Settings())


@pytest.fixture
def messages(state):
    seen: list[tuple[str, str]] = []
    state.notify.connect(lambda m, lvl: seen.append((m, lvl)))
    return seen


@pytest.fixture
def window(qtbot, state, paths):
    w = MainWindow(state, paths, load_fonts(), mono_family())
    qtbot.addWidget(w)
    w.show()
    w.pages["discover"]._rng = random.Random(1)
    return w
