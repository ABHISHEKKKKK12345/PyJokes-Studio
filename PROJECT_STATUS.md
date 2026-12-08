# Project status

**PyJokes Studio 1.0.0**: feature-complete, audited, ready to publish. Windows and macOS are **unverified** (see below).

## Final engineering audit

Scope: the whole repository. GUI design, features and architecture were deliberately left unchanged; fixes are targeted.

### Defects found and fixed

| # | Severity | Defect | Fix | Regression tests |
|---|---|---|---|---|
| 1 | **High** | A list or dict as `comment_style` in `settings.json` raised `TypeError: unhashable type` while loading, so the app **could not start**. Reproduced before fixing. | `Settings.validated()` accepts a value only if it is a `str` contained in the allowed set (type check first). Also catches `RecursionError` from absurdly nested JSON. | `core/test_regressions.py`: 20 bad values × 4 fields × 2 language modes, all-fields-bad, 14 malformed documents, binary/invalid UTF-8, directory-as-file; `gui/test_regressions.py`: full start-up path with malformed files |
| 2 | **High** | **Data loss:** a *locked*, read-only or otherwise unopenable (but healthy) database was treated as corrupt and **moved aside as `*.corrupt-*`**, silently discarding a user's favourites. Reproduced before fixing. | Only genuine corruption (`DatabaseError` that is not `OperationalError`, or missing tables) is quarantined; "locked/unopenable" now raises `StorageError`, leaving the file untouched. | locked DB keeps file and data; directory path not moved; incomplete schema still quarantined |
| 3 | Medium | A history row with an invalid timestamp/day made `history()` and `stats()` raise `ValueError` (uncaught in the UI). | Bad rows are skipped with a logged warning. | bad-rows test |
| 4 | Medium | The list delegate queried SQLite for **every painted row** (and reported errors on every paint); `BrowserPage.reload` had an unguarded `favourite_ids()` call. | Favourite ids are cached per page, refreshed on reload/toggle, guarded by `StudioError` handling. | paint-never-queries-DB, star follows toggles, failing lookup is reported |
| 5 | Low | `AppState.update_settings` crashed if the catalogue failed while saving a preference. | Falls back to validating without a language list; error is reported. | broken-catalogue test |
| 6 | Low | Export: `UnicodeError` was not handled; choosing a format in the save dialog was ignored if the typed name had no extension (always wrote JSON). | `UnicodeError` → `ExportError` with temp-file cleanup; dialog filter now decides the extension (`extension_from_filter`). | export + dialog tests |
| 7 | Medium (Windows, by reasoning) | `--self-test` deleted its temp profile while the log file was still open; Windows refuses to delete open files. **Not reproducible on Linux or Windows here**; the fix removes the cause. | `shutdown_logging()` runs before cleanup; cleanup ignores errors; every exit path (including fatal start-up errors) now cleans up. | log handles released + temp profile removed (verified on Linux) |
| 8 | Medium | `--self-test` did not detect a bundle that forgot its assets. | Self-test fails if the bundled font cannot be loaded. | missing-font test |
| 9 | Medium | CI used the GUI-subsystem launcher for the Windows smoke test (unreliable exit code/stdout); no `permissions`, timeouts or concurrency control; build artifacts were zipped (loses executable bits and macOS symlinks). | `python -m pyjokes_studio --self-test`; least-privilege permissions; timeouts; `tar.gz` artifacts; Linux/macOS bundle smoke tests. A YAML error I introduced in the new macOS step was caught by `actionlint` and fixed. | `actionlint` clean (static only) |
| 10 | Medium (docs) | README/BUILDING called `libxcb-cursor0` "commonly required". **Measured:** without it the Linux app aborts at start-up (`ldd` shows the unresolved dependency; Qt prints a platform-plugin error). Also: Windows launcher has no console; `--onefile` text was vague. | Docs corrected; one-file command provided and clearly marked untested. | n/a (documentation) |
| 11 | Low | Housekeeping: stray empty directories literally named `{core,gui,assets/` and `tests/{core,gui}` (from an early shell brace-expansion mistake); dead `_star_cache` attribute; two over-broad `except Exception` handlers. | Removed / narrowed (`PackageNotFoundError`). The remaining broad handlers are the logged last-resort crash dialog and `pyjokes` loading (wrapped as `CatalogError`). | n/a |
| 12 | **High (legal/attribution)** | **Wrong font licence file.** `assets/fonts/OFL.txt` was the licence of a *different* font (Press Start 2P, "Copyright 2012 The Press Start 2P Project Authors") next to the four Hanken Grotesk files. It came byte-for-byte from the PyPI package `font-hanken-grotesk` 0.0.2, which I copied without reading; my earlier checks only confirmed the file *existed* in the wheel. Found by the project owner after the first audit. | Replaced with the official SIL OFL 1.1 text under the copyright line embedded in the font files themselves (`Copyright (c) 2018, Alfredo Marco Pradil (hello@hanken.co), with Font Name Hanken Grotesk.`). Added `SHA256SUMS`, `THIRD_PARTY_NOTICES.md` and a README credit. See "Font licensing correction" below. | `scripts/check_font_licence.py` + `tests/test_font_licensing.py` (21 tests) |
| 13 | **High (usability)** | **Window clipped at the bottom.** Fixed 1240×800 window ignored the screen (839 px with title bar vs 824 px usable on 1920×1080 at 125 %); minimum size smaller than the pages need; nothing scrolled. Also a pre-existing stray horizontal scrollbar in the joke lists. | Screen-aware sizing (~90 %, centred, taskbar-aware, adaptive minimum), scroll containers for all pages and the sidebar, shrinkable combo boxes, list scrollbar off. See "Window sizing and responsive layout" below. | 521 geometry tests + 47 widget/scroll tests incl. negative controls |
| 14 | **Medium (functional, found by the final verification audit)** | **Five languages silently hidden.** `pyjokes` ships Euskara (5 jokes), Français (26), Galego (14), Lietuvių (30) and Svenska (41) with only a `neutral` category. The loader turned the missing `chuck` category into a hard error, so each whole language was dropped: 116 real jokes unreachable, while the README promised "every language that contains jokes". Found by comparing Library results with `pyjokes` read directly (app 884 jokes vs 1,000). | `_pyjokes_loader` returns an empty list for `CategoryNotFoundError` only; unknown languages and all other errors still raise `CatalogError`. The app now offers 13 languages / 1,000 jokes. All six README screenshots stay pixel-identical (0 differing pixels). | 3 tests (fail without the fix, pass with it) |

**Do the regression tests really catch the bugs?** They were run against the pre-audit source (git `HEAD`, plus two empty stub helpers
so the new test modules could import): **60 failed, 1 error, 183 passed** of 244 regression cases. The passing ones cover behaviour
that already worked (valid settings, corruption quarantine, etc.); the log output of that run also showed the old code
actually moving a healthy locked database aside.

### Verification evidence (executed)

Environment: Linux x86-64 (Ubuntu 24.04 container, root), Qt `offscreen` platform, fresh venvs created with `uv` and installed from
`pyproject.toml` (`pip install -e ".[dev,build]"`; PySide6-Essentials 6.12.1, pyjokes 0.8.3).

| Check | Result |
|---|---|
| pytest, Python 3.12.3 / 3.10.20 / 3.13.14 | **923 passed** each (original delivery: 87) |
| Coverage (branch) | **97.39 %** on each version (gate: 90 %) |
| `ruff format --check`, `ruff check` | clean, 45 files |
| `mypy` strict | no issues, 26 source files |
| `bandit -r src` | 0 issues, 2256 lines scanned |
| Start-up / smoke test `python -m pyjokes_studio --self-test` | passed on 3.10, 3.12, 3.13 (13 languages, bundled font loaded) |
| PyInstaller (3.12, Essentials-only venv) | built (155 MB); `assets/fonts` (4 `.otf`, `OFL.txt`, `SHA256SUMS`), `THIRD_PARTY_NOTICES.md` and `pyjokes` present in bundle; font-licence validator passes on the bundle's own copy; frozen `--self-test` exit 0 and `--version` exit 0 |
| `actionlint` 1.7.12 | both workflows pass |
| `python -m build` (wheel + sdist), rebuilt after the correction | built; wheel (36 files) and sdist (68 files) contain the corrected `OFL.txt` (line 1 = Alfredo Marco Pradil notice, 0 mentions of the other font), `SHA256SUMS`, `THIRD_PARTY_NOTICES.md`, 4 fonts byte-identical to the repository; validator passes on both extracted packages; wheel `dist-info` has `LICENSE`; no caches/tests in wheel; wheel installed into a pristine venv: launcher and `python -m` `--self-test` both exit 0 |
| `python scripts/check_font_licence.py` | passes on source tree, extracted wheel, extracted sdist and PyInstaller bundle; **fails (exit 1) on the original defective `OFL.txt` restored from git history**, naming both the copyright mismatch and the reserved name `Press Start 2P` |

All three Python versions were re-run after the font-licence correction, so every figure above reflects the final tree (documentation edits after the runs were re-checked with the font tests and validator).

### Font licensing correction (finding 12)

**What was wrong.** The licence file next to the fonts named another font's authors. The four font files are Hanken Grotesk; the copy of
`OFL.txt` that came with the PyPI package they were taken from was the Press Start 2P licence.

**How the correct text was established (all executed):**

* *Licence body:* the SIL OFL 1.1 body in Hanken Grotesk's upstream repository (`marcologous/hanken-grotesk`), in `google/fonts` (`ofl/hankengrotesk/OFL.txt`) and in the faulty file is identical after whitespace normalisation (the two official sources verified by SHA-256). Only the copyright header of the faulty file was wrong.
* *Copyright line for these exact files:* each of the four `.otf` files embeds the same notice in its name table (ID 13): `Copyright (c) 2018, Alfredo Marco Pradil (hello@hanken.co), with Font Name Hanken Grotesk.` The new `OFL.txt` begins with that line, copied programmatically from the fonts. The upstream project's `AUTHORS.txt` lists the same author and its README states OFL 1.1.
* *Why not Google Fonts' header:* upstream and Google Fonts now carry "Copyright 2021/2023 The Hanken Grotesk Project Authors", which belongs to newer font versions (3.x). The bundled files are version 1.031 (2018), so their own notice is used.

**Residual provenance limitation (not hidden):** the four bundled files are **not byte-identical to any of the 504 font blobs in upstream's git history**, so they cannot be tied to a specific upstream commit. Their authorship and licence rest on their embedded notice, the PyPI package's metadata (`SIL OFL 1.1`) and the upstream author list. If you want fully hash-verifiable provenance, the alternative is to switch to the official upstream v3.x files and their `OFL.txt`; that was **not** done here because it would change the rendered typography and the screenshots.

**Safeguards added:** `SHA256SUMS` (a font cannot be swapped or edited unnoticed), `scripts/check_font_licence.py` (embedded notice ↔ `OFL.txt` ↔ pinned official OFL text ↔ manifest ↔ README/notices), 21 regression tests, and a CI step in the `quality` job.

### Window sizing and responsive layout (finding 13)

**Reported symptom:** on a Windows laptop the bottom of the window was cut off at launch.

**Root causes, measured (not guessed):**

1. `MainWindow` used a hard-coded 1240×800 client size, ignoring the screen. With the title bar and borders (about 39 px) that needs 839 px of height. The usable height (taskbar already removed) is 824 px on a 1920×1080 laptop at 125 % scaling, 728 px on 1366×768 and 680 px on 1280×720 or 1920×1080 at 150 %, so the bottom was cut off by 15 px, 111 px and 159 px respectively.
2. The explicit minimum size (980×640) was smaller than what the layouts need: the Settings page needs 699 px of height and the widest page (Library) needed 830 px of width (1058 px with the sidebar). Below that, Qt squeezes or clips instead of scrolling.
3. Nothing could scroll, so any shortfall became clipping.

**What changed (design, fonts and features untouched):**

* `gui/geometry.py`: pure geometry maths. Initial size is about 90 % of the *available* area (capped at 1920×1200), centred, with the real title-bar/border margins subtracted so the whole frame stays on screen. The minimum adapts to the screen (never below 760×480 unless the screen itself is smaller) and is raised to the width the layout needs, measured when the window is built, if the screen can hold it (see the limitation below: that measurement is about 46 px optimistic for the Library, Favourites and History pages).
* `gui/scroll.py` and `MainWindow`: every page and the sidebar live in a scroll area that keeps expanding to fill the viewport. A scrollbar appears only when the content's minimum size exceeds the viewport.
* `MainWindow` follows screen changes, taskbar changes (`availableGeometryChanged`) and DPI changes. Dragging a window that already fits is never snapped back. Maximised windows are left alone.
* Combo boxes keep their preferred width but can shrink on narrow windows, and ignore the mouse wheel unless focused (so scrolling a page cannot change a setting). Page minimum widths dropped from 770–830 px to 627–695 px.
* A pre-existing bug found during verification: the Library/Favourites/History lists showed a stray horizontal scrollbar (white and unstyled in the original app), because rows were sized to the full width and ignored the vertical scrollbar. It is switched off, and a regression test fails without the fix.

**Evidence (all executed on Linux with the offscreen renderer):**

* 521 pure geometry tests (11 displays × 5 taskbar positions × 3 window-frame sizes, plus a ~3,000-size brute-force sweep): the frame is always inside the available area, centred, about 90 % when there is room, and the minimum never exceeds the screen.
* Per-display window tests for 1280×720, 1366×768, 1920×1080 (100/125/150/200 %), 2560×1440 and top/left taskbars: every page and the sidebar at the initial size *and* at the smallest size are not squeezed, show a scrollbar exactly when they overflow, and the bottom is reachable. Plus maximise/restore, resize sweeps, moving to a smaller screen, taskbar changes, and four real Qt scale factors (1, 1.25, 1.5, 2) in subprocesses.
* The detectors can fail: negative controls reproduce the original 1240×800 behaviour, a squeezed page, a hidden scrollbar, a needless scrollbar and a clipped sidebar, and each is reported.
* Design preservation: the old code (git `33bba67`) and the new code were rendered under identical conditions at 1280×800. Discover (dark and light), Daily, Library and Settings are **pixel-identical (0 differing pixels)**. Favourites differs only by the removal of the stray scrollbar and the rows now fitting their column. All six committed README screenshots regenerate pixel-identical, and the capture script is now genuinely deterministic.
* Honest note: my first "byte-identical across two runs" claim for the screenshot script was luck, not determinism. The script now seeds the RNG and pins the Discover joke.
* Bandit caught two `assert` statements I introduced (stripped under `python -O`); replaced by an explicit check with a test.

**Limits of this verification:** the Windows taskbar, title-bar size and display scaling were simulated (work areas, frame margins and Qt scale factors), not observed on a real Windows machine. The real frame margins come from `QWindow.frameMargins()`, which the code reads after creating the native window and re-checks after the first show; that call returns zeros on the offscreen platform used here, so its real-Windows values are untested.

### Final verification audit (functional end-to-end, finding 14)

Run against an extracted copy of the release ZIP, driving the **real** `pyjokes_studio.app.main()` start-up path with Qt test events (offscreen), in a fresh profile and then two restarts of the same profile:

* 65 checks, 0 failed, 0 unhandled exceptions, and a log with 0 warnings/criticals. Covered: all navigation buttons, Discover (new/previous/forward, favourite star, copy, copy-as-comment and style change, every language × category combination), Library search compared with a brute-force search over `pyjokes` read directly (10 query/filter cases), Daily (determinism, date changes, stat tiles), Favourites (add/remove, all four export formats re-parsed, dialog filter picks the extension), History (order, count, filter, clear), Settings (written immediately, applied live, folder/LinkedIn buttons).
* Restart persistence: settings, favourites and history survived two restarts; cleared history and removed favourites stayed cleared. Direct SQLite inspection: `integrity_check` = `ok`, `user_version` = 1, no stray or quarantined files.
* Eight broken-environment scenarios (corrupt and binary settings, corrupt database, locked database, empty catalogue, `pyjokes` missing, partial catalogue, unusable log folder) each ended gracefully: defaults restored, database quarantined and recreated, **a locked database left byte-for-byte untouched**, clear error message and exit code 1 where the app cannot start.
* The comparison with `pyjokes` ground truth is what exposed finding 14 (884 vs 1,000 jokes). All ten keyboard shortcuts are verified to be registered; delivery through Qt key events was exercised for one of them (Ctrl+3 navigated to Library on the offscreen platform), not individually for the rest.
* Not testable here: a read-only data folder (the sandbox runs as root, which ignores file permissions) and real mouse/keyboard interaction on a real display.

### Not verified

* **Windows 10/11, macOS (Intel and Apple Silicon):** nothing was run or built there.
* **GitHub Actions:** workflows have never executed on GitHub. Linux apt packages were cross-checked with `ldd` here, but runner behaviour is unproven.
* **Real display start-up:** only offscreen rendering was exercised. Screenshots come from the offscreen renderer.
* PyInstaller on Windows/macOS, signing/notarisation, `--onefile`, other Linux distributions/glibc versions.
* Windows-specific file-handle behaviour (finding 7) is fixed by reasoning and a Linux-verifiable proxy test.
* **Window placement on a real Windows desktop** (finding 13): taskbar, title-bar thickness and 100/125/150/200 % scaling were simulated with injected work areas, frame margins and Qt scale factors on the offscreen platform. Nothing was observed on a real Windows machine.

### Residual risks and limitations (honest)

* **Horizontal scrollbar on very small work areas.** At start-up the window measures page minimum widths before the Library/Favourites/History lists are populated (649 px); afterwards those pages need 695 px. On work areas narrower than about 953 logical px (for example 1920×1080 at 200 % or 1366×768 at 150 %) those three pages therefore show a horizontal scrollbar (about 46 px of overflow). Nothing is clipped and everything stays reachable; there is no horizontal scrolling at 100 %, 125 % or 1920×1080 at 150 %.
* **Binary releases need extra licence files.** The PyInstaller bundle ships `pyjokes`' licence and the Hanken Grotesk OFL, and `THIRD_PARTY_NOTICES.md` names the other licences, but the bundle does not contain the full licence texts of `platformdirs` (MIT) or PySide6/Qt (LGPL). Add them before distributing binaries. The source release is unaffected.
* Package metadata now carries the `Project-URL` entries for the public repository (<https://github.com/ABHISHEKKKK12345/PyJokes-Studio>); the classifier says `Development Status :: 4 - Beta` for version 1.0.0; change either if you wish.
* Two copies of the app can run against the same data folder. SQLite serialises writes, so the worst case is an error toast, and (since finding 2) a locked database is never discarded. There is no single-instance lock.
* Coverage is 97 %, not 100 %. Lowest: `app.py` 89 % (last-resort dialog branches), `theme.py` 92 %, `state.py` 93 %. `__main__.py` is excluded from coverage (3 lines); two `# pragma: no cover` guards exist (no clipboard; non-widget `QApplication`).
* `Joke.create` would fail on text containing lone surrogates. That cannot come from `pyjokes` or from any text field in the app, so it was left alone.
* On Linux X11 the app needs `libxcb-cursor0`; the failure happens inside Qt, before Python, so the app cannot show a friendlier message.
* Five of the 13 `pyjokes` 0.8.3 languages (Euskara, Français, Galego, Lietuvių, Svenska) have no Chuck Norris jokes; choosing that filter for them shows the normal empty state: a clear message in the card plus a red "No jokes match the current filters." toast, and an `ERROR` entry with traceback in the log. Graceful, but blunt wording/severity for what is a normal filter choice.
* Release builds are unsigned. Redistributing Qt binaries carries LGPL obligations (see README).
* Git history was rewritten before publication to replace the placeholder author/committer e-mail with the maintainer's real one; commit messages, file contents and tree hashes are unchanged.
