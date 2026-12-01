"""Package Ludo Game into a clean standalone distribution ZIP archive."""

from __future__ import annotations

import zipfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
ARCHIVE_NAME = "ludo-game-python.zip"
EXCLUDED_DIRS = {
    "__pycache__",
    ".pytest_cache",
    ".ruff_cache",
    ".mypy_cache",
    ".venv",
    "venv",
    ".git",
    "dist",
    "build",
}
EXCLUDED_SUFFIXES = {".pyc", ".pyo", ".db", ".sqlite", ".sqlite3", ".log", ".tmp", ".zip"}


def should_include(path: Path) -> bool:
    rel = path.relative_to(REPO_ROOT)
    for part in rel.parts:
        if part in EXCLUDED_DIRS:
            return False
    if path.suffix.lower() in EXCLUDED_SUFFIXES:
        return False
    if path.name in (".DS_Store", "Thumbs.db", "high_score.json"):
        return False
    return True


def build_zip(output_zip: Path | None = None) -> Path:
    dest = output_zip or (REPO_ROOT / "output" / ARCHIVE_NAME)
    dest.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(dest, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for item in sorted(REPO_ROOT.rglob("*")):
            if not item.is_file() or not should_include(item):
                continue
            arcname = Path("ludo-game-python") / item.relative_to(REPO_ROOT)
            zf.write(item, arcname=str(arcname))
    return dest


if __name__ == "__main__":
    out = build_zip()
    print(f"Created archive: {out}")
