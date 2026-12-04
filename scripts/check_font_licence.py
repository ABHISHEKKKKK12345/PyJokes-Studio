"""Repository check: bundled fonts must match their licence and attribution.

Usage:  python scripts/check_font_licence.py [FONT_DIR] [--notices FILE] [--readme FILE]

It guards against shipping a licence file that belongs to a *different* font (a real defect
that once slipped into this repository: the Hanken Grotesk files were accompanied by the
licence of another font). Checks, for every ``*.otf`` in FONT_DIR:

1. every font embeds the same copyright/licence notice (name table ID 13);
2. ``OFL.txt`` starts with exactly that copyright line and does not claim any other
   "Reserved Font Name";
3. the licence body is the unmodified, official SIL OFL 1.1 text (pinned SHA-256);
4. ``SHA256SUMS`` lists exactly these font files with matching hashes, so a swapped or edited
   font cannot go unnoticed (a new font must come with a licence review and a new manifest);
5. optionally, the third-party notices and README name the font and its copyright holder.

Exit status 0 when everything is consistent, 1 otherwise. Requires ``fonttools`` (dev extra).
"""

from __future__ import annotations

import argparse
import hashlib
import re
import sys
from pathlib import Path

from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_FONT_DIR = ROOT / "src" / "pyjokes_studio" / "assets" / "fonts"

#: SHA-256 of the whitespace-normalised official OFL 1.1 text (from the licence marker onwards).
#: Verified identical in the Hanken Grotesk upstream repository and in google/fonts.
OFL_BODY_SHA256 = "0339f4642e8741dea4841c236d258f360ffbe6e2cd3d032fbd0c10d1de8f58d1"
_MARKER = "SIL OPEN FONT LICENSE Version 1.1 - 26 February 2007"
_NOTICE_ID = 13  # OpenType name table: "License Description"


def _normalise(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def licence_body_sha256(ofl_text: str) -> str | None:
    """Hash of the licence body, or ``None`` if the OFL 1.1 marker is absent."""
    start = ofl_text.find(_MARKER)
    if start < 0:
        return None
    return hashlib.sha256(_normalise(ofl_text[start:]).encode()).hexdigest()


def embedded_notice(font: Path) -> str:
    """The licence notice stored inside the font file itself ('' if absent)."""
    return TTFont(font)["name"].getDebugName(_NOTICE_ID) or ""


def _family(font: Path) -> str:
    return TTFont(font)["name"].getDebugName(1) or ""


def validate(
    font_dir: Path = DEFAULT_FONT_DIR,
    notices: Path | None = None,
    readme: Path | None = None,
) -> list[str]:
    """Return a list of human-readable problems (empty list = consistent)."""
    problems: list[str] = []
    fonts = sorted(font_dir.glob("*.otf"))
    if not fonts:
        return [f"no .otf fonts found in {font_dir}"]

    # 1. embedded notices -----------------------------------------------------------
    notice_by_font = {f.name: embedded_notice(f) for f in fonts}
    distinct = set(notice_by_font.values())
    if "" in distinct:
        problems.append("a font has no embedded licence notice (name ID 13)")
    if len(distinct) != 1:
        problems.append(f"fonts carry {len(distinct)} different embedded notices (expected 1)")
    notice = next(iter(sorted(distinct)), "")
    notice_line = notice.splitlines()[0].strip() if notice else ""
    family = min((_family(f) for f in fonts), key=len)  # e.g. "Hanken Grotesk"
    for f in fonts:
        if not _family(f).startswith(family):
            problems.append(f"{f.name}: family '{_family(f)}' does not belong to '{family}'")

    # 2./3. OFL.txt -------------------------------------------------------------------
    ofl = font_dir / "OFL.txt"
    if not ofl.is_file():
        problems.append("OFL.txt is missing")
    else:
        text = ofl.read_text(encoding="utf-8", errors="replace").replace("\r", "")
        first = next((ln.strip() for ln in text.splitlines() if ln.strip()), "")
        if first != notice_line:
            problems.append(
                f"OFL.txt copyright line does not match the fonts' embedded notice:\n"
                f"      OFL.txt : {first!r}\n      fonts   : {notice_line!r}"
            )
        for reserved in re.findall(r'Reserved Font Name\s+"([^"]+)"', text):
            if not reserved.startswith(family):
                problems.append(f"OFL.txt reserves font name '{reserved}', not '{family}'")
        body_hash = licence_body_sha256(text)
        if body_hash is None:
            problems.append("OFL.txt does not contain the SIL OFL 1.1 licence text")
        elif body_hash != OFL_BODY_SHA256:
            problems.append("OFL.txt licence text differs from the official OFL 1.1 text")

    # 4. hash manifest ----------------------------------------------------------------
    sums = font_dir / "SHA256SUMS"
    if not sums.is_file():
        problems.append("SHA256SUMS is missing")
    else:
        listed: dict[str, str] = {}
        for line in sums.read_text(encoding="utf-8").splitlines():
            if line.strip():
                digest, _, name = line.partition("  ")
                listed[name.strip()] = digest.strip().lower()
        actual = {f.name: hashlib.sha256(f.read_bytes()).hexdigest() for f in fonts}
        for name in sorted(set(listed) - set(actual)):
            problems.append(f"SHA256SUMS lists '{name}' which is not bundled")
        for name in sorted(set(actual) - set(listed)):
            problems.append(f"bundled font '{name}' is not in SHA256SUMS (licence review needed)")
        for name in sorted(set(actual) & set(listed)):
            if actual[name] != listed[name]:
                problems.append(f"{name}: content differs from SHA256SUMS (font was modified)")

    # 5. documents that must carry the attribution ------------------------------------
    holder_match = re.search(r"Copyright \(c\) \d{4}, ([^(]+?) \(", notice_line)
    holder = holder_match.group(1) if holder_match else ""
    if not holder:
        problems.append("could not read the copyright holder from the embedded notice")
    for label, path, need_line in (("notices", notices, True), ("README", readme, False)):
        if path is None:
            continue
        if not path.is_file():
            problems.append(f"{label} file not found: {path}")
            continue
        doc = path.read_text(encoding="utf-8")
        if family not in doc:
            problems.append(f"{path.name} does not mention the font '{family}'")
        if holder and holder not in doc:
            problems.append(f"{path.name} does not credit '{holder}'")
        if need_line and notice_line and notice_line not in doc:
            problems.append(f"{path.name} does not reproduce the font copyright notice")
    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate bundled font licensing.")
    parser.add_argument("font_dir", nargs="?", type=Path, default=DEFAULT_FONT_DIR)
    parser.add_argument("--notices", type=Path, default=None)
    parser.add_argument("--readme", type=Path, default=None)
    args = parser.parse_args(argv)
    is_repo = args.font_dir == DEFAULT_FONT_DIR
    notices = args.notices or (ROOT / "THIRD_PARTY_NOTICES.md" if is_repo else None)
    readme = args.readme or (ROOT / "README.md" if is_repo else None)
    problems = validate(args.font_dir, notices, readme)
    if problems:
        print("FONT LICENCE CHECK FAILED:")
        for p in problems:
            print(f"  - {p}")
        return 1
    count = len(list(args.font_dir.glob("*.otf")))
    print(f"font licence check passed ({count} fonts, OFL 1.1 text verified, manifest verified).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
