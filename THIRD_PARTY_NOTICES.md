# Third-party notices

PyJokes Studio itself is MIT-licensed (see `LICENSE`). It bundles or depends on the following third-party material.

## Bundled font: Hanken Grotesk

> Copyright (c) 2018, Alfredo Marco Pradil (hello@hanken.co), with Font Name Hanken Grotesk.

| | |
|---|---|
| **Licence** | SIL Open Font License, Version 1.1. Full text: `src/pyjokes_studio/assets/fonts/OFL.txt` |
| **Files** | `HankenGrotesk-Regular.otf`, `-Medium.otf`, `-SemiBold.otf`, `-Bold.otf` (font version 1.031), unmodified. SHA-256 values: `src/pyjokes_studio/assets/fonts/SHA256SUMS` |
| **Upstream project** | <https://github.com/marcologous/hanken-grotesk> (led by Alfredo Marco Pradil) |
| **How the files were obtained** | From the PyPI package `font-hanken-grotesk` 0.0.2. That package shipped an `OFL.txt` belonging to a different font; it was **not** used. |

Why this copyright line: it is the notice embedded in the name table of each of the four bundled files (identical in all of
them) and it is reproduced verbatim at the top of `OFL.txt`. The upstream project's current releases (version 3.x; Google Fonts)
use a different notice, "The Hanken Grotesk Project Authors", because they are newer files; that notice belongs to those files,
not to the 2018 files bundled here. The licence text itself is the same official OFL 1.1 text in all cases.

Provenance limitation: the bundled files are **not byte-identical to any version in the upstream repository's git history**
(504 font blobs were compared), so they cannot be tied to a specific upstream commit. Their embedded notice, the upstream author list and
the upstream README all name the same author and the OFL 1.1.

OFL 1.1 conditions that apply to redistributors: keep the copyright notice and licence text with the font files; do not sell
the font files on their own; do not use a Reserved Font Name for a modified version. The fonts are not modified here.
`scripts/check_font_licence.py` (run by the test suite and CI) verifies that notice, licence text and files stay consistent.

## Runtime dependencies (installed by pip; not vendored in this repository)

Versions are those used in the verified builds; licences are taken from each package's own metadata.

| Package | Licence | Notes |
|---|---|---|
| [pyjokes](https://pypi.org/project/pyjokes/) 0.8.3 | BSD-3-Clause | Source of all jokes. Its `LICENCE.txt` travels in the package's `dist-info`, which PyInstaller bundles include. |
| [PySide6-Essentials](https://pypi.org/project/PySide6-Essentials/) / shiboken6 6.12.1 | LGPL-3.0-only OR GPL-2.0-only OR GPL-3.0-only | Qt for Python. Redistributing binaries bundling Qt carries LGPL obligations; see the Qt/PySide6 documentation. |
| [platformdirs](https://pypi.org/project/platformdirs/) 4.14.9 | MIT | Per-user data/log locations. |

This is an engineering inventory, not legal advice.
