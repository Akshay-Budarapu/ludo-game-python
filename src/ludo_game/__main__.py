"""Standalone entry point for Ludo Royale — Strategy Board Game.

Created and owned by Akshay Budarapu (https://github.com/Akshay-Budarapu).
"""

from __future__ import annotations

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent
SRC_DIR = REPO_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))


def main() -> None:
    try:
        import tkinter as tk
    except ImportError:
        print("Error: Tkinter is required to run Ludo Royale — Strategy Board Game.")
        print("On Ubuntu/Debian Linux, install it with: sudo apt install python3-tk")
        sys.exit(1)

    from ludo_game.ui.app import LudoApp

    root = tk.Tk()
    LudoApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
