import json
import logging
from pathlib import Path

import pytest

from pyjokes_studio.core.errors import SettingsError, StudioError
from pyjokes_studio.core.logging_setup import configure_logging
from pyjokes_studio.core.paths import HOME_ENV, resolve_paths
from pyjokes_studio.core.settings import Settings, SettingsStore


def test_defaults_and_category_filter():
    s = Settings()
    assert s.category_filter is None
    assert s.with_changes(category="chuck").category_filter == "chuck"


def test_validation_resets_bad_fields():
    bad = Settings(theme="neon", language="zz", category="x", comment_style="cobol")
    fixed = bad.validated({"en", "de"})
    assert fixed == Settings()
    assert Settings(language="de").validated({"en", "de"}).language == "de"
    assert Settings(language="de").validated({"en"}).language == "en"


def test_save_load_roundtrip(tmp_path):
    store = SettingsStore(tmp_path / "x" / "s.json")
    store.save(Settings(theme="light", language="de"))
    assert store.load({"en", "de"}) == Settings(theme="light", language="de")
    assert list((tmp_path / "x").glob("*.tmp")) == []


def test_missing_corrupt_and_wrong_shape_files_give_defaults(tmp_path):
    p = tmp_path / "s.json"
    store = SettingsStore(p)
    assert store.load() == Settings()
    p.write_text("{not json")
    assert store.load() == Settings()
    p.write_text("[1,2]")
    assert store.load() == Settings()


def test_unknown_keys_ignored_and_bad_values_repaired(tmp_path):
    p = tmp_path / "s.json"
    p.write_text(json.dumps({"theme": "light", "mystery": 1, "category": "nope"}))
    s = SettingsStore(p).load()
    assert s.theme == "light" and s.category == "all"


def test_save_failure_raises(tmp_path):
    blocker = tmp_path / "f"
    blocker.write_text("x")
    with pytest.raises(SettingsError):
        SettingsStore(blocker / "s.json").save(Settings())


def test_paths_env_override(tmp_path, monkeypatch):
    monkeypatch.setenv(HOME_ENV, str(tmp_path / "h"))
    p = resolve_paths()
    p.ensure()
    assert p.database == tmp_path / "h" / "data" / "studio.sqlite3"
    assert p.settings_file.parent.is_dir() and p.log_dir.is_dir()
    assert p.log_file.name.endswith(".log")


def test_paths_default_uses_platform_dirs(monkeypatch):
    monkeypatch.delenv(HOME_ENV)
    p = resolve_paths()
    assert "PyJokesStudio" in str(p.data_dir)


def test_logging_writes_file(tmp_path):
    log_file = tmp_path / "logs" / "a.log"
    logger = configure_logging(log_file)
    logger.info("hello-log")
    for h in logger.handlers:
        h.flush()
    assert "hello-log" in log_file.read_text()
    configure_logging(None)  # reconfigure closes previous handlers


def test_logging_falls_back_when_file_unusable(tmp_path, capsys):
    blocker = tmp_path / "f"
    blocker.write_text("x")
    logger = configure_logging(blocker / "x.log", verbose=True)
    logger.debug("still works")
    assert "file logging disabled" in capsys.readouterr().err
    assert logger.level == logging.DEBUG


def test_studio_error_messages():
    assert StudioError().user_message
    assert StudioError("custom").user_message == "custom"
    assert isinstance(Path(), Path)
