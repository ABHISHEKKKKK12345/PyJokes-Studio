"""Application bootstrap, error boundaries and command-line entry point."""

from __future__ import annotations

import argparse
import logging
import sys
import tempfile
import traceback
from collections.abc import Sequence
from pathlib import Path
from types import TracebackType

from pyjokes_studio import APP_NAME, __version__
from pyjokes_studio.core.errors import StudioError

log = logging.getLogger("pyjokes_studio.app")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="pyjokes-studio", description=f"{APP_NAME} desktop app")
    parser.add_argument("--version", action="version", version=f"{APP_NAME} {__version__}")
    parser.add_argument("-v", "--verbose", action="store_true", help="enable debug logging")
    parser.add_argument(
        "--self-test",
        action="store_true",
        help="start the full application headlessly in a temporary profile, then exit (0 = OK)",
    )
    return parser


def _fatal(message: str) -> int:
    """Show a fatal error dialog if possible; always print to stderr."""
    print(f"{APP_NAME}: {message}", file=sys.stderr)
    try:
        from PySide6.QtWidgets import QApplication, QMessageBox

        if QApplication.instance() is not None:
            QMessageBox.critical(None, APP_NAME, message)
    except Exception:  # noqa: BLE001 - last-resort path must never raise
        log.exception("Could not show fatal dialog")
    return 1


def _install_excepthook() -> None:
    """Log unexpected exceptions and tell the user instead of dying silently."""
    previous = sys.excepthook
    busy = False

    def hook(exc_type: type[BaseException], exc: BaseException, tb: TracebackType | None) -> None:
        nonlocal busy
        if issubclass(exc_type, KeyboardInterrupt):
            previous(exc_type, exc, tb)
            return
        log.critical("Unhandled exception", exc_info=(exc_type, exc, tb))
        if busy:
            return
        busy = True
        try:
            from PySide6.QtWidgets import QApplication, QMessageBox

            if QApplication.instance() is not None:
                detail = "".join(traceback.format_exception_only(exc_type, exc)).strip()
                QMessageBox.critical(
                    None,
                    APP_NAME,
                    "An unexpected error occurred. Details were written to the log.\n\n" + detail,
                )
        finally:
            busy = False

    sys.excepthook = hook


def run(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    try:
        from PySide6.QtWidgets import QApplication
    except ImportError:
        print(
            "PySide6 is required but not installed.\n"
            "Install it with: pip install PySide6-Essentials",
            file=sys.stderr,
        )
        return 2

    from pyjokes_studio.core.catalog import JokeCatalog
    from pyjokes_studio.core.logging_setup import configure_logging, shutdown_logging
    from pyjokes_studio.core.paths import AppPaths, resolve_paths
    from pyjokes_studio.core.settings import SettingsStore
    from pyjokes_studio.core.storage import Store
    from pyjokes_studio.gui.main_window import MainWindow
    from pyjokes_studio.gui.state import AppState
    from pyjokes_studio.gui.theme import BUNDLED_SANS, load_fonts, mono_family

    tmp: tempfile.TemporaryDirectory[str] | None = None
    if args.self_test:
        tmp = tempfile.TemporaryDirectory(prefix="pyjokes-selftest-", ignore_cleanup_errors=True)
        root = Path(tmp.name)
        paths = AppPaths(data_dir=root / "data", log_dir=root / "logs")
    else:
        paths = resolve_paths()

    try:
        paths.ensure()
        log_file: Path | None = paths.log_file
    except OSError as exc:
        print(
            f"warning: cannot create app folders ({exc}); logging to console only", file=sys.stderr
        )
        log_file = None
    configure_logging(log_file, verbose=args.verbose)
    log.info("Starting %s %s", APP_NAME, __version__)

    store: Store | None = None
    try:
        app = QApplication.instance() or QApplication(sys.argv[:1])
        if not isinstance(app, QApplication):  # pragma: no cover - defensive
            return _fatal("A non-widget Qt application is already running.")
        app.setApplicationName(APP_NAME)
        app.setApplicationVersion(__version__)
        app.setOrganizationName("Abhishek Srivastava")
        _install_excepthook()

        try:
            catalog = JokeCatalog()
            languages = catalog.languages()
            store = Store.open(paths.database)
        except StudioError as exc:
            return _fatal(exc.user_message)

        settings_store = SettingsStore(paths.settings_file)
        settings = settings_store.load({lang.code for lang in languages})
        state = AppState(catalog, store, settings_store, settings)
        sans = load_fonts()
        window = MainWindow(state, paths, sans, mono_family())

        if args.self_test:
            if sans != BUNDLED_SANS:
                # Catches packaging mistakes where assets/fonts was not included in a build.
                return _fatal(f"Bundled font '{BUNDLED_SANS}' failed to load (got '{sans}').")
            window.show()
            for key in window.pages:
                window.navigate(key)
            app.processEvents()
            print(
                f"{APP_NAME} {__version__} self-test passed "
                f"({len(languages)} languages, font {sans})."
            )
            return 0
        window.show()
        return app.exec()
    finally:
        if store is not None:
            store.close()
        shutdown_logging()  # release the log file before any temp-profile deletion (Windows)
        if tmp is not None:
            tmp.cleanup()


def main(argv: Sequence[str] | None = None) -> int:
    try:
        return run(argv)
    except SystemExit as exc:
        code = exc.code
        return code if isinstance(code, int) else (0 if code is None else 1)
