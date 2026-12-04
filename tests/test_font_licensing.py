"""Guards against shipping a font together with the wrong licence or attribution.

Regression for a real defect: the bundled Hanken Grotesk files were once accompanied by the
OFL.txt of a different font (Press Start 2P), so the copyright holder was misattributed.
"""

from __future__ import annotations

import hashlib
import importlib.util
import shutil
from pathlib import Path

import pytest
from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location(
    "check_font_licence", ROOT / "scripts" / "check_font_licence.py"
)
assert _spec and _spec.loader
chk = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(chk)

NOTICES = ROOT / "THIRD_PARTY_NOTICES.md"
README = ROOT / "README.md"
HOLDER = "Alfredo Marco Pradil"


@pytest.fixture
def fonts(tmp_path: Path) -> Path:
    """A private copy of the real font directory that tests may damage."""
    dest = tmp_path / "fonts"
    shutil.copytree(chk.DEFAULT_FONT_DIR, dest)
    return dest


def run(fonts: Path, notices: Path | None = NOTICES, readme: Path | None = README) -> list[str]:
    return chk.validate(fonts, notices, readme)


def has(problems: list[str], fragment: str) -> bool:
    return any(fragment in p for p in problems)


# ------------------------------------------------------------------ the real repository
def test_repository_is_consistent():
    assert chk.validate(chk.DEFAULT_FONT_DIR, NOTICES, README) == []


def test_ofl_names_the_real_author_not_another_font():
    text = (chk.DEFAULT_FONT_DIR / "OFL.txt").read_text(encoding="utf-8")
    assert text.startswith(f"Copyright (c) 2018, {HOLDER} (hello@hanken.co)")
    assert "Press Start" not in text and "Reserved Font Name" not in text.split("-----")[0]


def test_every_font_embeds_the_same_notice_as_ofl():
    fonts = sorted(chk.DEFAULT_FONT_DIR.glob("*.otf"))
    assert len(fonts) == 4
    first_lines = {chk.embedded_notice(f).splitlines()[0] for f in fonts}
    assert len(first_lines) == 1
    ofl_first = (chk.DEFAULT_FONT_DIR / "OFL.txt").read_text(encoding="utf-8").splitlines()[0]
    assert first_lines == {ofl_first}


def test_documents_carry_the_attribution():
    for doc in (README, NOTICES):
        text = doc.read_text(encoding="utf-8")
        assert "Hanken Grotesk" in text and HOLDER in text
        assert "Press Start" not in text
    assert "Copyright (c) 2018, Alfredo Marco Pradil" in NOTICES.read_text(encoding="utf-8")


def test_manifest_lists_exactly_the_bundled_fonts():
    listed = [
        ln.split("  ")[1] for ln in (chk.DEFAULT_FONT_DIR / "SHA256SUMS").read_text().splitlines()
    ]
    assert sorted(listed) == sorted(p.name for p in chk.DEFAULT_FONT_DIR.glob("*.otf"))


# ------------------------------------------------------- the original defect, reproduced
def test_detects_another_fonts_licence_header(fonts):
    """Exact shape of the original bug: official OFL body under a different font's copyright."""
    ofl = fonts / "OFL.txt"
    body = ofl.read_text(encoding="utf-8").split(
        "-----------------------------------------------------------", 1
    )[1]
    wrong_header = (
        "Copyright 2012 The Press Start 2P Project Authors (cody@zone38.net), "
        'with Reserved Font Name "Press Start 2P".\n\n'
        "This Font Software is licensed under the SIL Open Font License, Version 1.1.\n\n"
    )
    ofl.write_text(
        wrong_header + "-----------------------------------------------------------" + body,
        encoding="utf-8",
    )
    problems = run(fonts)
    assert has(problems, "copyright line does not match")
    assert has(problems, "reserves font name 'Press Start 2P'")
    # the licence *body* is still the genuine OFL, so only attribution is flagged:
    assert not has(problems, "differs from the official")


def test_detects_edited_licence_text(fonts):
    ofl = fonts / "OFL.txt"
    ofl.write_text(
        ofl.read_text(encoding="utf-8").replace("PERMISSION & CONDITIONS", "PERMISSIONS"),
        encoding="utf-8",
    )
    assert has(run(fonts), "differs from the official OFL 1.1 text")


def test_detects_truncated_or_missing_licence_text(fonts):
    ofl = fonts / "OFL.txt"
    first_line = ofl.read_text(encoding="utf-8").splitlines()[0]
    ofl.write_text(first_line + "\nSee the internet.\n", encoding="utf-8")
    assert has(run(fonts), "does not contain the SIL OFL 1.1 licence text")
    ofl.unlink()
    assert has(run(fonts), "OFL.txt is missing")


# ------------------------------------------------------------------ the fonts themselves
def test_detects_modified_font_file(fonts):
    target = fonts / "HankenGrotesk-Bold.otf"
    target.write_bytes(target.read_bytes() + b"\x00")
    assert has(run(fonts), "HankenGrotesk-Bold.otf: content differs from SHA256SUMS")


def test_detects_font_without_licence_review(fonts):
    shutil.copy(fonts / "HankenGrotesk-Bold.otf", fonts / "SomeOtherFont-Regular.otf")
    problems = run(fonts)
    assert has(problems, "'SomeOtherFont-Regular.otf' is not in SHA256SUMS")


def test_detects_manifest_entry_for_missing_font(fonts):
    (fonts / "HankenGrotesk-Medium.otf").unlink()
    assert has(run(fonts), "lists 'HankenGrotesk-Medium.otf' which is not bundled")


def test_detects_missing_manifest(fonts):
    (fonts / "SHA256SUMS").unlink()
    assert has(run(fonts), "SHA256SUMS is missing")


def test_detects_inconsistent_embedded_notices(fonts):
    target = fonts / "HankenGrotesk-Regular.otf"
    font = TTFont(target)
    for rec in font["name"].names:
        if rec.nameID == 13:
            rec.string = "Copyright (c) 1999, Somebody Else (x@y.z), with Font Name Hanken Grotesk."
    font.save(target)
    problems = run(fonts)
    assert has(problems, "different embedded notices")
    assert has(problems, "content differs from SHA256SUMS")


def test_detects_font_family_mixup(fonts):
    target = fonts / "HankenGrotesk-Regular.otf"
    font = TTFont(target)
    for rec in font["name"].names:
        if rec.nameID == 1:
            rec.string = "Press Start 2P"
    font.save(target)
    assert has(run(fonts), "does not belong to")


def test_empty_directory_is_reported(tmp_path):
    assert chk.validate(tmp_path) == [f"no .otf fonts found in {tmp_path}"]


# --------------------------------------------------------------------- the documents
def test_detects_readme_without_attribution(fonts, tmp_path):
    readme = tmp_path / "README.md"
    readme.write_text("# App\nUses the Hanken Grotesk font.\n", encoding="utf-8")
    assert has(run(fonts, readme=readme), f"does not credit '{HOLDER}'")
    readme.write_text("# App\nUses a nice font.\n" + HOLDER, encoding="utf-8")
    assert has(run(fonts, readme=readme), "does not mention the font 'Hanken Grotesk'")


def test_detects_notices_without_copyright_line(fonts, tmp_path):
    notices = tmp_path / "N.md"
    notices.write_text(f"Hanken Grotesk by {HOLDER}, OFL 1.1\n", encoding="utf-8")
    assert has(run(fonts, notices=notices), "does not reproduce the font copyright notice")


def test_detects_missing_documents(fonts, tmp_path):
    assert has(run(fonts, notices=tmp_path / "nope.md"), "notices file not found")


# --------------------------------------------------------------- helper + CLI behaviour
def test_licence_body_hash_ignores_header_and_line_endings():
    text = (chk.DEFAULT_FONT_DIR / "OFL.txt").read_text(encoding="utf-8")
    assert chk.licence_body_sha256(text) == chk.OFL_BODY_SHA256
    assert chk.licence_body_sha256(text.replace("\n", "\r\n")) == chk.OFL_BODY_SHA256  # CRLF
    assert chk.licence_body_sha256("Copyright X\nno licence here") is None
    different_header = "Copyright 1999 Someone\n\n" + text[text.index("-----") :]
    assert chk.licence_body_sha256(different_header) == chk.OFL_BODY_SHA256


def test_pinned_hash_is_a_real_sha256():
    assert len(chk.OFL_BODY_SHA256) == 64 and int(chk.OFL_BODY_SHA256, 16) >= 0
    assert hashlib.sha256(b"").hexdigest() != chk.OFL_BODY_SHA256


def test_cli_exit_codes(fonts, capsys):
    assert chk.main([str(fonts)]) == 0
    assert "passed" in capsys.readouterr().out
    (fonts / "OFL.txt").unlink()
    assert chk.main([str(fonts)]) == 1
    out = capsys.readouterr().out
    assert "FAILED" in out and "OFL.txt is missing" in out
    assert chk.main([]) == 0  # the repository itself
