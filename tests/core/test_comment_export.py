import csv
import json

import pytest

from pyjokes_studio.core.comment import STYLES, format_as_comment
from pyjokes_studio.core.errors import ExportError
from pyjokes_studio.core.export import export_jokes, render
from pyjokes_studio.core.models import Joke

JOKES = [
    Joke.create('First, with "quotes" and, commas', "en", "neutral"),
    Joke.create("Zweiter Witz: äöü", "de", "chuck"),
]


def test_comment_styles():
    assert format_as_comment("hello", "python") == "# hello"
    assert format_as_comment("hello", "c_line") == "// hello"
    assert format_as_comment("hello", "sql") == "-- hello"
    assert format_as_comment("hello", "c_block") == "/*\n * hello\n */"
    assert format_as_comment("hello", "html") == "<!--\n  hello\n-->"
    assert format_as_comment("hello", "docstring") == '"""\nhello\n"""'


def test_comment_wraps_and_keeps_every_line_commented():
    out = format_as_comment("word " * 40, "python", width=30)
    assert len(out.splitlines()) > 3
    assert all(line.startswith("#") for line in out.splitlines())
    assert all(len(line) <= 32 for line in out.splitlines())


def test_comment_handles_multiline_and_empty():
    assert format_as_comment("a\n\nb", "python") == "# a\n#\n# b"
    assert format_as_comment("", "python") == "#"


def test_comment_rejects_bad_input():
    with pytest.raises(ValueError):
        format_as_comment("x", "cobol")
    with pytest.raises(ValueError):
        format_as_comment("x", "python", width=5)
    assert set(STYLES) >= {"python", "sql"}


def test_json_roundtrip():
    data = json.loads(render(JOKES, ".json"))
    assert data["count"] == 2 and data["jokes"][1]["text"] == "Zweiter Witz: äöü"


def test_csv_roundtrip_handles_quotes_and_commas():
    rows = list(csv.reader(render(JOKES, ".csv").splitlines()))
    assert rows[0] == ["id", "language", "category", "text"]
    assert rows[1][3] == 'First, with "quotes" and, commas'


def test_markdown_and_text():
    assert "1. First" in render(JOKES, ".md")
    assert render(JOKES, ".txt").count("\n\n") == 1


def test_unsupported_format():
    with pytest.raises(ExportError):
        render(JOKES, ".pdf")


def test_export_writes_file_atomically(tmp_path):
    target = export_jokes(JOKES, tmp_path / "sub" / "out.md")
    assert target.read_text(encoding="utf-8").startswith("# My PyJokes")
    assert list(target.parent.glob("*.tmp")) == []


def test_export_defaults_to_json_when_no_suffix(tmp_path):
    assert export_jokes(JOKES, tmp_path / "noext").suffix == ".json"


def test_export_empty_and_unwritable(tmp_path):
    with pytest.raises(ExportError, match="nothing"):
        export_jokes([], tmp_path / "x.json")
    blocker = tmp_path / "file"
    blocker.write_text("x")
    with pytest.raises(ExportError):
        export_jokes(JOKES, blocker / "out.json")  # parent is a file
