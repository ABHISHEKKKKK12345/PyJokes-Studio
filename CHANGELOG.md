# Changelog

## 1.0.0

Initial release: Discover, Daily, Library, Favourites, History and Settings; SQLite persistence;
JSON/CSV/Markdown/text export; "copy as code comment"; dark/light/system themes.

Hardening from the final audit (see PROJECT_STATUS.md):

* Fixed a start-up crash on malformed `settings.json` values (lists, dicts, null, wrong types, deep nesting).
* Fixed a data-loss bug: a locked/unopenable database is no longer treated as corrupt and moved aside.
* Invalid history rows no longer break History or statistics.
* Favourite markers in lists are cached instead of querying the database on every paint.
* Export honours the format chosen in the save dialog and handles encoding failures.
* `--self-test` now verifies bundled resources and releases the log file before cleanup (Windows-safe).
* CI: reliable Windows smoke test, least-privilege permissions, timeouts, tar.gz build artifacts.
* Documented the Linux `libxcb-cursor0` requirement.
* **Fixed the bundled font licence:** `OFL.txt` previously belonged to a different font. It now carries the Hanken Grotesk copyright notice
  embedded in the font files plus the official OFL 1.1 text. Added `SHA256SUMS`, `THIRD_PARTY_NOTICES.md`, README credit, and an automated
  font/licence consistency check (script, tests and CI step).
