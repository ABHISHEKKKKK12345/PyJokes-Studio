# Contributing

Thanks for helping improve PyJokes Studio.

1. Fork and clone, then create a virtual environment and install dev tools:
   ```bash
   python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
   pip install -e ".[dev]"
   ```
2. Create a feature branch.
3. Keep the quality gates green before opening a pull request:
   ```bash
   ruff format src tests scripts && ruff check src tests scripts
   mypy
   bandit -q -r src
   pytest --cov            # fails below 90 % coverage
   ```
4. Add tests for behaviour you add or change (including failure paths). Qt tests run headlessly via
   `QT_QPA_PLATFORM=offscreen`, which the test suite sets for you.
5. If you change visuals, regenerate screenshots with `python scripts/capture_screenshots.py`
   and commit the updated images.

Design rules: keep `core/` free of Qt imports, surface expected failures as `StudioError` subclasses
with a user-presentable message, and never swallow exceptions silently.
