"""Export collections of jokes to JSON, CSV, Markdown or plain text."""

from __future__ import annotations

import csv
import io
import json
import tempfile
from collections.abc import Sequence
from pathlib import Path

from pyjokes_studio import __version__
from pyjokes_studio.core.errors import ExportError
from pyjokes_studio.core.models import Joke

FORMATS: dict[str, str] = {
    ".json": "JSON",
    ".csv": "CSV (spreadsheet)",
    ".md": "Markdown",
    ".txt": "Plain text",
}


def extension_from_filter(selected_filter: str) -> str:
    """``"CSV (spreadsheet) (*.csv)"`` -> ``".csv"``; unknown/empty input -> ``".json"``."""
    for ext in FORMATS:
        if f"*{ext}" in selected_filter:
            return ext
    return ".json"


def render(jokes: Sequence[Joke], fmt: str) -> str:
    """Render jokes in ``fmt`` (a key of :data:`FORMATS`, e.g. ``".md"``)."""
    if fmt == ".json":
        payload = {
            "generator": f"PyJokes Studio {__version__}",
            "count": len(jokes),
            "jokes": [
                {"id": j.id, "language": j.language, "category": j.category, "text": j.text}
                for j in jokes
            ],
        }
        return json.dumps(payload, indent=2, ensure_ascii=False) + "\n"
    if fmt == ".csv":
        buf = io.StringIO()
        writer = csv.writer(buf, lineterminator="\n")
        writer.writerow(["id", "language", "category", "text"])
        for j in jokes:
            writer.writerow([j.id, j.language, j.category, j.text])
        return buf.getvalue()
    if fmt == ".md":
        lines = ["# My PyJokes Collection", ""]
        lines += [
            f"{i}. {j.text}  \n   *({j.language}, {j.category})*" for i, j in enumerate(jokes, 1)
        ]
        return "\n".join(lines) + "\n"
    if fmt == ".txt":
        return "\n\n".join(j.text for j in jokes) + "\n"
    raise ExportError(f"Unsupported export format: {fmt}")


def export_jokes(jokes: Sequence[Joke], path: Path) -> Path:
    """Write ``jokes`` to ``path`` (format chosen by suffix; defaults to JSON when absent)."""
    if not jokes:
        raise ExportError("There is nothing to export yet.")
    if not path.suffix:
        path = path.with_suffix(".json")
    content = render(jokes, path.suffix.lower())
    tmp_name: str | None = None
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(
            "w", encoding="utf-8", newline="", dir=path.parent, delete=False, suffix=".tmp"
        ) as tmp:
            tmp_name = tmp.name
            tmp.write(content)
        Path(tmp_name).replace(path)
    except (OSError, UnicodeError) as exc:
        if tmp_name:
            Path(tmp_name).unlink(missing_ok=True)
        reason = exc.strerror if isinstance(exc, OSError) and exc.strerror else exc
        raise ExportError(f"Could not write {path.name}: {reason}") from exc
    return path
