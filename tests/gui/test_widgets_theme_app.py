from __future__ import annotations

import sys

import pytest
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QApplication, QMessageBox

import pyjokes_studio.app as app_mod
from pyjokes_studio import __version__
from pyjokes_studio.gui.icons import ICON_NAMES, make_icon
from pyjokes_studio.gui.theme import (
    BUNDLED_SANS,
    DARK,
    FONT_DIR,
    LIGHT,
    build_stylesheet,
    load_fonts,
    mono_family,
    palette_for,
)
from pyjokes_studio.gui.widgets import StatTile, StudioButton, labelled


def test_all_icons_render_something(qapp):
    for name in ICON_NAMES:
        pm = make_icon(name, "#ffffff", 24).pixmap(24, 24)
        assert not pm.isNull()
        image = pm.toImage()
        assert any(image.pixelColor(x, y).alpha() > 0 for x in range(24) for y in range(24)), name


def test_unknown_icon_raises(qapp):
    with pytest.raises(KeyError):
        make_icon("nope", "#fff")


def test_palettes_and_stylesheet(qapp):
    assert palette_for("dark", False) is DARK
    assert palette_for("light", True) is LIGHT
    assert palette_for("system", True) is DARK
    assert palette_for("system", False) is LIGHT
    css = build_stylesheet(LIGHT, "Sans", "Mono")
    assert LIGHT.accent in css and "Mono" in css and "{{" not in css


def test_bundled_fonts_ship_and_load(qapp):
    assert len(list(FONT_DIR.glob("*.otf"))) == 4
    assert (FONT_DIR / "OFL.txt").is_file()
    assert load_fonts() == BUNDLED_SANS
    assert mono_family()


def test_button_icon_follows_variant(qapp):
    btn = StudioButton("x", "star", "primary")
    btn.refresh_icon()
    assert not btn.icon().isNull()
    btn.set_icon_name(None)
    assert btn.icon_color()
    assert isinstance(QPixmap(), QPixmap)


def test_stat_tile_and_label(qapp):
    tile = StatTile("Things")
    tile.set_value(7)
    assert tile.value.text() == "7"
    assert labelled("x", "Muted", wrap=True).wordWrap()


def test_cli_version(capsys):
    with pytest.raises(SystemExit) as exc:
        app_mod.build_parser().parse_args(["--version"])
    assert exc.value.code == 0
    assert __version__ in capsys.readouterr().out


def test_self_test_runs_full_app(qapp, capsys, monkeypatch):
    monkeypatch.setattr(QApplication, "setApplicationName", lambda *a: None, raising=False)
    assert app_mod.main(["--self-test"]) == 0
    assert "self-test passed" in capsys.readouterr().out


def test_main_converts_argparse_exit(capsys):
    assert app_mod.main(["--version"]) == 0
    assert app_mod.main(["--bogus"]) == 2


def test_missing_pyside_is_reported(monkeypatch, capsys):
    import builtins

    real = builtins.__import__

    def fake(name, *a, **k):
        if name.startswith("PySide6"):
            raise ImportError("no qt")
        return real(name, *a, **k)

    monkeypatch.setattr(builtins, "__import__", fake)
    assert app_mod.run([]) == 2
    assert "PySide6 is required" in capsys.readouterr().err


def test_catalog_failure_is_fatal_not_a_crash(qapp, monkeypatch, capsys):
    from pyjokes_studio.core.catalog import JokeCatalog
    from pyjokes_studio.core.errors import CatalogError

    monkeypatch.setattr(
        JokeCatalog, "languages", lambda self: (_ for _ in ()).throw(CatalogError("no jokes"))
    )
    shown = []
    monkeypatch.setattr(QMessageBox, "critical", lambda *a: shown.append(a[-1]))
    assert app_mod.run(["--self-test"]) == 1
    assert shown == ["no jokes"]
    assert "no jokes" in capsys.readouterr().err


def test_unwritable_profile_falls_back_to_console_logging(qapp, monkeypatch, tmp_path, capsys):
    from pyjokes_studio.core.paths import AppPaths

    monkeypatch.setattr(
        AppPaths, "ensure", lambda self: (_ for _ in ()).throw(OSError("read-only"))
    )
    assert app_mod.run(["--self-test"]) == 0
    assert "cannot create app folders" in capsys.readouterr().err


def test_excepthook_logs_and_informs(qapp, monkeypatch, caplog):
    shown = []
    monkeypatch.setattr(QMessageBox, "critical", lambda *a: shown.append(a[-1]))
    original = sys.excepthook
    try:
        app_mod._install_excepthook()
        import logging

        logging.getLogger("pyjokes_studio").propagate = True
        with caplog.at_level(logging.CRITICAL, logger="pyjokes_studio"):
            sys.excepthook(ValueError, ValueError("kaboom"), None)
        assert shown and "kaboom" in shown[0]
        assert any("Unhandled exception" in r.message for r in caplog.records)
    finally:
        sys.excepthook = original
        import logging

        logging.getLogger("pyjokes_studio").propagate = False
