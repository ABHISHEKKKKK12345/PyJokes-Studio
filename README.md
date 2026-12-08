<h1 align="center">PyJokes Studio</h1>
<p align="center"><em>A polished desktop companion for the <code>pyjokes</code> library: discover, search, collect and export programming humour.</em></p>

<p align="center">
  <img src="docs/screenshots/discover-dark.png" alt="PyJokes Studio: Discover page, dark theme" width="880">
</p>

> **Owner & maintainer:** [Abhishek Srivastava](https://www.linkedin.com/in/abhishek-srivastava-1538461b1) · **Licence:** MIT · **Repository:** [ABHISHEKKKKK12345/PyJokes-Studio](https://github.com/ABHISHEKKKKK12345/PyJokes-Studio)

---

## Overview

PyJokes Studio turns the command-line-flavoured [`pyjokes`](https://pypi.org/project/pyjokes/) package into a
proper desktop application built with Python and Qt (PySide6). It works fully offline, stores your data locally in
SQLite, and runs on Windows, Linux and macOS from the same source.

Each joke is presented as a small "editor window" with the exact `pyjokes.get_joke(...)` call that could have
produced it, because that is the audience.

## Features

| Area | What you get |
|---|---|
| **Discover** | Endless stream of jokes that avoids repeating the last 25 you saw, with back/forward navigation. |
| **Daily** | A deterministic *joke of the day* (same for everyone for a given date, language and category), plus your streak, jokes seen, favourites and library size. |
| **Library** | Instant multi-word search across every language `pyjokes` ships, filterable by language and category, with a master/detail view. |
| **Favourites** | One-click star. Snapshots the text, so favourites survive `pyjokes` upgrades. Export to **JSON, CSV, Markdown or plain text**. |
| **History** | Last 1,000 views with timestamps; searchable; clearable. |
| **Copy as code comment** | Copies a joke wrapped in `#`, `//`, `/* */`, `--`, `<!-- -->` or a Python docstring, ready to paste into source code. |
| **Themes** | Dark, light, or follow the operating system. |
| **Responsive window** | Opens at about 90 % of the available screen area (the taskbar is excluded), centred and fully on screen; the minimum size adapts to small displays; pages scroll only when they genuinely do not fit. Works at any display scaling (100 %, 125 %, 150 %, 200 %…). |
| **Languages** | Every `pyjokes` language that contains jokes (13 with `pyjokes` 0.8.3, 1,000 jokes: Čeština, Deutsch, English, Español, Euskara, Français, Galego, Magyar, Italiano, Lietuvių, Polski, Русский, Svenska). Categories: neutral and Chuck Norris; five languages (Euskara, Français, Galego, Lietuvių, Svenska) have no Chuck Norris jokes, so that filter shows an empty state for them. |
| **Keyboard** | `Ctrl+1…6` pages · `Ctrl+N` new joke · `Ctrl+D` favourite · `Ctrl+J` copy · `Ctrl+Shift+J` copy as comment. |

## Screenshots

All images below are real renders of the running application (captured headlessly by
[`scripts/capture_screenshots.py`](scripts/capture_screenshots.py) with a throw-away profile).

| | |
|---|---|
| ![Daily](docs/screenshots/daily-dark.png) | ![Library](docs/screenshots/library-dark.png) |
| ![Favourites](docs/screenshots/favourites-dark.png) | ![Settings](docs/screenshots/settings-dark.png) |

<p align="center"><img src="docs/screenshots/discover-light.png" alt="Light theme" width="720"></p>

## Installation

Requires **Python 3.10+**.

```bash
git clone https://github.com/ABHISHEKKKKK12345/PyJokes-Studio.git
cd PyJokes-Studio
python -m venv .venv
source .venv/bin/activate        # Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -e .
python -m pyjokes_studio         # or the launcher: pyjokes-studio
```

**Linux:** Qt's X11 plugin needs `libxcb-cursor0` (`sudo apt install libxcb-cursor0` on Debian/Ubuntu); without it the app aborts
at start-up. Details and other distributions: [docs/BUILDING.md](docs/BUILDING.md).

## Usage

* Launch the app and press **New joke** (`Ctrl+N`) on *Discover*.
* Change language or category at the top of *Discover*; the choice is remembered.
* Star a joke to keep it; open *Favourites* → **Export…** and choose a format by file extension.
* In *Library*, type several words to narrow results (all words must match).
* Command line: `python -m pyjokes_studio --version | --verbose | --self-test` (headless smoke test; on Windows prefer `python -m` because the `pyjokes-studio` launcher has no console).

## Standalone builds (`.exe`, Linux, macOS)

Short version (details, caveats and signing notes in [docs/BUILDING.md](docs/BUILDING.md)):

```bash
pip install -e ".[build]"
pyinstaller --noconfirm packaging/pyjokes-studio.spec
```

PyInstaller does not cross-compile, so build on each target OS. Output: `dist/PyJokesStudio/PyJokesStudio.exe`
(Windows, windowed: no console output), `dist/PyJokesStudio/PyJokesStudio` (Linux), `dist/PyJokes Studio.app` (macOS, unsigned).
Verify a build with `PyJokesStudio --self-test` (set `QT_QPA_PLATFORM=offscreen` on Linux/macOS).

## Architecture

```
src/pyjokes_studio/
├── core/                 # no Qt imports: fully unit-testable
│   ├── catalog.py        # adapter over pyjokes: caching, search, random, daily pick
│   ├── storage.py        # SQLite repository (favourites, history, stats); self-heals corrupt DBs
│   ├── models.py         # immutable Joke / Language / Stats dataclasses, stable joke ids
│   ├── settings.py       # validated JSON settings, atomic writes
│   ├── export.py         # JSON / CSV / Markdown / text
│   ├── comment.py        # joke → source-code comment
│   ├── paths.py          # platformdirs locations (+ PYJOKES_STUDIO_HOME override)
│   ├── logging_setup.py  # rotating file log with console fallback
│   └── errors.py         # StudioError hierarchy with user-presentable messages
├── gui/
│   ├── state.py          # AppState: services + Qt signals (pages never talk to each other)
│   ├── theme.py          # palettes, bundled font loading, stylesheet
│   ├── icons.py          # painter-drawn icons: no image assets, any theme colour
│   ├── widgets.py        # JokeView, StudioButton, Toast, StatTile, …
│   ├── main_window.py    # sidebar, shortcuts, toasts, theming, screen-aware placement
│   ├── geometry.py       # pure window-size/position maths (no Qt types), unit-tested for any screen
│   ├── scroll.py         # ScrollPage: scrolls a page or the sidebar only when it does not fit
│   └── pages/            # discover, daily, browser (library/favourites/history), settings
├── assets/fonts/         # Hanken Grotesk (SIL OFL 1.1) + OFL.txt + SHA256SUMS
├── app.py                # bootstrap, error boundary, CLI
└── __main__.py           # python -m pyjokes_studio
```

Design decisions: **PySide6** gives a genuinely native-feeling, themable, cross-platform GUI with no web runtime;
the **core/GUI split** keeps logic testable without a display; **SQLite** (standard library) is enough for local data;
the only runtime dependencies are `PySide6-Essentials`, `pyjokes` and `platformdirs`.

### Reliability

* Expected failures are `StudioError`s with a human message shown as a toast; details go to a rotating log file.
* A corrupt or foreign database is moved aside (`*.corrupt-<timestamp>`) and recreated instead of crashing the app.
* Settings and exports are written atomically (temp file + replace); unreadable settings fall back to defaults.
* Unhandled exceptions are logged and shown in a dialog rather than silently killing the window.
* Missing `PySide6` / `pyjokes` produce actionable messages.

## Development & testing

```bash
pip install -e ".[dev]"
pytest --cov                       # fails under 90 % coverage
ruff format src tests scripts && ruff check src tests scripts
mypy                               # strict
bandit -q -r src
python scripts/capture_screenshots.py   # regenerate docs/screenshots
```

### Verification status (honest report)

Full details, findings and residual risks: [PROJECT_STATUS.md](PROJECT_STATUS.md).

**Actually executed** on **Linux x86-64 (Ubuntu 24.04 container)** with Qt's `offscreen` platform, in fresh virtual environments
installed from `pyproject.toml` (PySide6-Essentials 6.12.1, pyjokes 0.8.3):

| Check | Result |
|---|---|
| `pytest` on **Python 3.10.20, 3.12.3 and 3.13.14** | 923 passed on each |
| Branch coverage (`--cov`, threshold 90 %) | 97.39 % (identical on all three) |
| `ruff format --check` / `ruff check` | clean (45 files) |
| `mypy` (strict) | no issues in 26 source files |
| `bandit -r src` | 0 issues |
| `python -m pyjokes_studio --self-test` | passed on 3.10, 3.12, 3.13 |
| PyInstaller build (3.12) + frozen `--self-test` and `--version` | passed; fonts, `OFL.txt`, `SHA256SUMS`, third-party notices and `pyjokes` confirmed inside the bundle |
| `python scripts/check_font_licence.py` (source tree, wheel, sdist and the PyInstaller bundle) | passed on all four |
| `python -m build` wheel + sdist | built; contents inspected; wheel installed in a pristine venv and smoke-tested |
| `actionlint` 1.7.12 on both workflows | passed (static check only) |

**Not executed (unverified):**

* Windows 10/11 and macOS, including Apple Silicon: no test run, no build. The code avoids OS-specific APIs and PySide6 supports these platforms, but that is an expectation, not a result.
* The GitHub Actions workflows have **never run** on GitHub; the matrix, runner images and package names are untested there.
* A real window on a real display (X11/Wayland/Windows/macOS). All GUI tests and screenshots use the offscreen renderer. In particular the Windows taskbar/title-bar behaviour is verified with simulated screen sizes, work areas and frame sizes (and real Qt scale factors 1, 1.25, 1.5 and 2 on the offscreen screen), **not on a real Windows machine**.
* PyInstaller bundles for Windows and macOS, signing/notarisation, `--onefile`, and other Linux distributions or glibc versions.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Bug reports and pull requests are welcome: [open an issue](https://github.com/ABHISHEKKKKK12345/PyJokes-Studio/issues).

## Licence & credits

* PyJokes Studio is released under the [MIT Licence](LICENSE), © 2026 Abhishek Srivastava.
* Jokes come from the third-party [`pyjokes`](https://pypi.org/project/pyjokes/) package (BSD-3-Clause), a separate project.
* Bundled font: **Hanken Grotesk**, Copyright (c) 2018, Alfredo Marco Pradil (hello@hanken.co), licensed under the
  [SIL Open Font License 1.1](src/pyjokes_studio/assets/fonts/OFL.txt). The font files are unmodified.
* Qt is used via PySide6 (LGPL-3.0 / GPL); see the PySide6 documentation for redistribution obligations when shipping binaries.
* Full inventory, provenance details and licences of all third-party material: [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
  `python scripts/check_font_licence.py` verifies that the bundled fonts, `OFL.txt` and these notices stay consistent.

## Maintainer

**Abhishek Srivastava**: project owner and maintainer
GitHub: <https://github.com/ABHISHEKKKKK12345>
LinkedIn: <https://www.linkedin.com/in/abhishek-srivastava-1538461b1>
