"""Exception hierarchy. Every expected failure maps to a :class:`StudioError`."""

from __future__ import annotations


class StudioError(Exception):
    """Base class for all expected, user-presentable failures."""

    #: Short message safe to show to end users.
    user_message: str = "Something went wrong."

    def __init__(self, message: str | None = None) -> None:
        super().__init__(message or self.user_message)
        if message:
            self.user_message = message


class CatalogError(StudioError):
    """The joke catalogue could not be loaded or queried."""

    user_message = "The joke catalogue is unavailable."


class StorageError(StudioError):
    """The local database could not be read or written."""

    user_message = "Your local data could not be saved or loaded."


class SettingsError(StudioError):
    """Settings could not be persisted."""

    user_message = "Settings could not be saved."


class ExportError(StudioError):
    """An export operation failed."""

    user_message = "The export could not be completed."
