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
* Fixed five languages being hidden: Euskara, Français, Galego, Lietuvių and Svenska (116 jokes) ship only "neutral" jokes in `pyjokes`, and a missing
  category was treated as a broken language. The app now offers all 13 languages / 1,000 jokes. Found by the final verification audit.
* **Responsive window sizing:** the window now opens at about 90 % of the screen's available area (taskbar excluded), centred and
  fully on screen, instead of a fixed 1240×800 that overflowed laptop screens (for example 1920×1080 at 125 % scaling). The minimum size
  adapts to the screen. Every page and the sidebar scroll only when their content genuinely does not fit, so nothing is clipped at any
  size or display scaling. Combo boxes can now shrink on narrow windows and ignore the mouse wheel unless focused.
* Fixed a stray, unstyled horizontal scrollbar in the Library/Favourites/History lists (rows were wider than the viewport).
* **Fixed the bundled font licence:** `OFL.txt` previously belonged to a different font. It now carries the Hanken Grotesk copyright notice
  embedded in the font files plus the official OFL 1.1 text. Added `SHA256SUMS`, `THIRD_PARTY_NOTICES.md`, README credit, and an automated
  font/licence consistency check (script, tests and CI step).
