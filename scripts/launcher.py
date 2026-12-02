"""PyInstaller entry point (kept outside the package so imports resolve normally)."""

from pyjokes_studio.app import main

if __name__ == "__main__":
    raise SystemExit(main())
