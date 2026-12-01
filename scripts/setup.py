"""Environment verification script for Ludo Game."""

from __future__ import annotations

import importlib.util
import platform


def main() -> int:
    print("Product        : Ludo Game")
    print(f"Python version : {platform.python_version()} (requires >= 3.11)")
    print(f"Platform       : {platform.system()} {platform.release()}")

    checks = [
        ("tkinter", "Required runtime module"), ("json", "Required runtime module"), ("random", "Required runtime module"),
        ("pytest", "Optional dev test runner (pip install -r requirements-dev.txt)"),
        ("ruff", "Optional linter (pip install -r requirements-dev.txt)"),
    ]
    missing_core = 0
    for mod, desc in checks:
        found = importlib.util.find_spec(mod) is not None
        status = "OK" if found else f"MISSING ({desc})"
        print(f"  - {mod:<10}: {status}")
        if not found and mod not in ("pytest", "ruff", "tkinter"):
            missing_core += 1

    if missing_core:
        print("\nInstall runtime dependencies with: pip install -r requirements.txt")
        return 1
    print("\nEnvironment check complete. Launch with: python main.py")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
