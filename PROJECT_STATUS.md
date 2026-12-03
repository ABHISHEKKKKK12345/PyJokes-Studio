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

**Do the regression tests really catch the bugs?** They were run against the pre-audit source (git `HEAD`, plus two empty stub helpers
so the new test modules could import): **60 failed, 1 error, 183 passed** of 244 regression cases. The passing ones cover behaviour
that already worked (valid settings, corruption quarantine, etc.); the log output of that run also showed the old code
actually moving a healthy locked database aside.

### Verification evidence (executed)

Environment: Linux x86-64 (Ubuntu 24.04 container, root), Qt `offscreen` platform, fresh venvs created with `uv` and installed from
`pyproject.toml` (`pip install -e ".[dev,build]"`; PySide6-Essentials 6.12.1, pyjokes 0.8.3).

| Check | Result |
|---|---|
| pytest, Python 3.12.3 / 3.10.20 / 3.13.14 | **330 passed** each (previously 87; +243 regression/edge tests) |
| Coverage (branch) | **97.20 %** on each version (gate: 90 %) |
| `ruff format --check`, `ruff check` | clean, 39 files |
| `mypy` strict | no issues, 24 source files |
| `bandit -r src` | 0 issues, 2256 lines scanned |
| Start-up / smoke test `python -m pyjokes_studio --self-test` | passed on 3.10, 3.12, 3.13 (8 languages, bundled font loaded) |
| PyInstaller (3.12, Essentials-only venv) | built (155 MB); `assets/fonts` (4 `.otf` + `OFL.txt`) and `pyjokes` present in bundle; frozen `--self-test` exit 0; frozen `--version` exit 0 |
| `actionlint` 1.7.12 | both workflows pass |
| `python -m build` (wheel + sdist) | built; wheel has 34 files incl. 4 fonts, `OFL.txt`, `LICENSE`, `gui_scripts` entry point; no caches/tests in wheel; no artifacts in sdist; wheel installed into a pristine venv: `pyjokes-studio --self-test` and `python -m pyjokes_studio --self-test` both exit 0 |

The 3.10/3.13 runs preceded the final documentation and workflow-only edits; no source file changed afterwards.

### Not verified

* **Windows 10/11, macOS (Intel and Apple Silicon):** nothing was run or built there.
* **GitHub Actions:** workflows have never executed on GitHub. Linux apt packages were cross-checked with `ldd` here, but runner behaviour is unproven.
* **Real display start-up:** only offscreen rendering was exercised. Screenshots come from the offscreen renderer.
* PyInstaller on Windows/macOS, signing/notarisation, `--onefile`, other Linux distributions/glibc versions.
* Windows-specific file-handle behaviour (finding 7) is fixed by reasoning and a Linux-verifiable proxy test.

### Residual risks and limitations (honest)

* Two copies of the app can run against the same data folder. SQLite serialises writes, so the worst case is an error toast, and (since finding 2) a locked database is never discarded. There is no single-instance lock.
* Coverage is 97 %, not 100 %. Lowest: `app.py` 89 % (last-resort dialog branches), `theme.py` 92 %, `state.py` 93 %. `__main__.py` is excluded from coverage (3 lines); two `# pragma: no cover` guards exist (no clipboard; non-widget `QApplication`).
* `Joke.create` would fail on text containing lone surrogates. That cannot come from `pyjokes` or from any text field in the app, so it was left alone.
* On Linux X11 the app needs `libxcb-cursor0`; the failure happens inside Qt, before Python, so the app cannot show a friendlier message.
* Only 8 of the 13 languages declared by `pyjokes` 0.8.3 contain jokes; the app offers those 8.
* Release builds are unsigned. Redistributing Qt binaries carries LGPL obligations (see README).
* Git commits use a placeholder author e-mail (`noreply@example.invalid`); set your own before publishing history.
