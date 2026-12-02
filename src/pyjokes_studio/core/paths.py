"""Platform-independent locations for data, configuration and logs."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from platformdirs import user_data_path, user_log_path

HOME_ENV = "PYJOKES_STUDIO_HOME"
_APP_DIR = "PyJokesStudio"


@dataclass(frozen=True, slots=True)
class AppPaths:
    """Resolved on-disk locations used by the application."""

    data_dir: Path
    log_dir: Path

    @property
    def database(self) -> Path:
        return self.data_dir / "studio.sqlite3"

    @property
    def settings_file(self) -> Path:
        return self.data_dir / "settings.json"

    @property
    def log_file(self) -> Path:
        return self.log_dir / "pyjokes-studio.log"

    def ensure(self) -> None:
        """Create directories. Raises :class:`OSError` if impossible."""
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.log_dir.mkdir(parents=True, exist_ok=True)


def resolve_paths() -> AppPaths:
    """Return locations, honouring ``PYJOKES_STUDIO_HOME`` for portable installs/tests."""
    override = os.environ.get(HOME_ENV)
    if override:
        base = Path(override).expanduser()
        return AppPaths(data_dir=base / "data", log_dir=base / "logs")
    return AppPaths(
        data_dir=user_data_path(_APP_DIR, appauthor=False),
        log_dir=user_log_path(_APP_DIR, appauthor=False),
    )


__all__ = ["HOME_ENV", "AppPaths", "resolve_paths"]
