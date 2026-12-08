# Running from source and building standalone apps

PyJokes Studio is pure Python + [PySide6](https://doc.qt.io/qtforpython-6/). It needs **Python 3.10 or newer**.
Its only runtime dependencies are `PySide6-Essentials`, `pyjokes` and `platformdirs` (installed automatically).

## Run from source

```bash
git clone https://github.com/ABHISHEKKKK12345/PyJokes-Studio.git
cd PyJokes-Studio
python -m venv .venv
source .venv/bin/activate          # Windows (PowerShell): .venv\Scripts\Activate.ps1
pip install -e .
python -m pyjokes_studio           # or the launcher: pyjokes-studio
```

Command-line flags: `--version`, `--verbose`, and `--self-test` (starts the whole application headlessly in a
throw-away profile and exits `0` on success; it also fails if the bundled font cannot be loaded).

> **Windows:** the `pyjokes-studio` launcher is a windowed (GUI-subsystem) program, so it prints nothing to a console.
> Use `python -m pyjokes_studio --version` / `--self-test` when you want console output or a reliable exit code.

### Linux system libraries

Qt's X11 platform plugin **requires `libxcb-cursor0`** (Qt 6.5 and later). Without it the app aborts at start-up with
*"Could not load the Qt platform plugin xcb"* before any Python code runs (observed while auditing this project).

```bash
# Debian / Ubuntu
sudo apt install libxcb-cursor0 libegl1 libgl1 libxkbcommon0 libdbus-1-3 libfontconfig1 libglib2.0-0
```

Headless runs (tests, `--self-test` with `QT_QPA_PLATFORM=offscreen`) do not need `libxcb-cursor0`. Package names on other
distributions differ (for example `xcb-util-cursor` on Fedora/Arch); install the equivalent of `libxcb-cursor0`.

## Build a standalone bundle (PyInstaller)

PyInstaller does **not** cross-compile: build on the operating system you are targeting. One spec file serves all
three platforms and includes the bundled fonts (`src/pyjokes_studio/assets`) and `pyjokes`.

```bash
pip install -e ".[build]"
pyinstaller --noconfirm packaging/pyjokes-studio.spec
```

| Platform | Output | Notes |
|---|---|---|
| Windows 10/11 | `dist/PyJokesStudio/PyJokesStudio.exe` | Folder build; zip the whole `PyJokesStudio` folder to distribute. Windowed app: no console output. |
| Linux | `dist/PyJokesStudio/PyJokesStudio` | Build on the oldest distribution you want to support (glibc compatibility). End users still need `libxcb-cursor0` on X11. |
| macOS | `dist/PyJokes Studio.app` | Unsigned: Gatekeeper will warn. Sign and notarise with an Apple Developer ID to distribute. Build on Apple Silicon for a native arm64 app. |

Verify a build headlessly (Linux shown; the font check inside `--self-test` confirms assets were bundled):

```bash
QT_QPA_PLATFORM=offscreen dist/PyJokesStudio/PyJokesStudio --self-test      # prints "self-test passed", exit 0
# macOS: "dist/PyJokes Studio.app/Contents/MacOS/PyJokesStudio" --self-test
```

### Single-file executables (untested)

The spec produces a folder ("onedir") build, which starts faster. A single file is possible but **has not been built or
tested** for this project. Starting point (use `;` instead of `:` as the data separator on Windows):

```bash
pyinstaller --onefile --windowed --name PyJokesStudio --paths src \
  --add-data "src/pyjokes_studio/assets:pyjokes_studio/assets" scripts/launcher.py
```

A manual GitHub Actions workflow (`.github/workflows/build.yml`) builds the bundles on all three operating systems,
smoke-tests the Linux and macOS ones, and uploads `.tar.gz` archives. It has not been run yet.

## Where your data lives

Resolved with `platformdirs`; set the `PYJOKES_STUDIO_HOME` environment variable for a portable install. Both folders can be
opened from **Settings**. Deleting `settings.json` resets preferences; the database is `studio.sqlite3`.
