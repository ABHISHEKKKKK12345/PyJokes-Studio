# Running from source and building standalone apps

PyJokes Studio is pure Python + [PySide6](https://doc.qt.io/qtforpython-6/). Requires **Python 3.10 or newer**.

## Run from source

```bash
git clone <your-fork-or-clone-url> pyjokes-studio
cd pyjokes-studio
python -m venv .venv
source .venv/bin/activate          # Windows (PowerShell): .venv\Scripts\Activate.ps1
pip install -e .
pyjokes-studio                     # or: python -m pyjokes_studio
```

Useful flags: `--version`, `--verbose`, and `--self-test` (starts the whole app headlessly in a throw-away
profile and exits `0` on success; handy for checking a build).

Linux needs the usual Qt runtime libraries. On Debian/Ubuntu:
`sudo apt install libegl1 libgl1 libxkbcommon0 libdbus-1-3 libfontconfig1 libglib2.0-0`
(plus `libxcb-cursor0` on Qt 6.5+ for the X11 platform plugin).

## Build a standalone bundle (PyInstaller)

PyInstaller does **not** cross-compile: build on the operating system you are targeting.
One spec file serves all three platforms.

```bash
pip install -e ".[build]"
pyinstaller --noconfirm packaging/pyjokes-studio.spec
```

| Platform | Output | Notes |
|---|---|---|
| Windows 10/11 | `dist/PyJokesStudio/PyJokesStudio.exe` | Folder build; zip the whole `PyJokesStudio` folder to distribute. It is a windowed app, so `--version` prints nothing in a console; use the GUI. |
| Linux | `dist/PyJokesStudio/PyJokesStudio` | Build on the oldest distro you want to support (glibc compatibility). |
| macOS | `dist/PyJokes Studio.app` | Unsigned. Gatekeeper will warn; sign and notarise with an Apple Developer ID for distribution. Apple Silicon builds run natively when built on an Apple Silicon Python. |

Verify a build headlessly (Linux/macOS shown):
```bash
QT_QPA_PLATFORM=offscreen dist/PyJokesStudio/PyJokesStudio --self-test
```

For a single-file executable, add `--onefile` equivalents by changing the spec to a one-file `EXE`; startup
is slower because the bundle unpacks to a temp folder on each launch.

A manual GitHub Actions workflow (`.github/workflows/build.yml`) builds all three bundles and uploads them as artifacts.

## Where your data lives

Resolved with `platformdirs`; override with the `PYJOKES_STUDIO_HOME` environment variable (portable installs).
You can also open both folders from **Settings**.
