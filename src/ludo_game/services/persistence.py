"""Hardened JSON match persistence with atomic writes, size limits, backup preservation, and schema validation.

Created and owned by Akshay Budarapu (https://github.com/Akshay-Budarapu).
"""

from __future__ import annotations

import json
import os
import shutil
import tempfile
from pathlib import Path

from ludo_game.core.engine import LudoGame, deserialize_game, serialize_game

MAX_SAVE_FILE_BYTES = 1_048_576  # 1 MiB safety ceiling against oversized/malicious files


def save_match_to_file(game: LudoGame, file_path: Path) -> Path:
    """Atomically write the current LudoGame state to a JSON file while preserving the last valid save."""
    target = Path(file_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    data = serialize_game(game)

    # Preserve previous valid save as .bak before replacing
    if target.is_file() and target.stat().st_size > 0:
        bak_path = target.with_suffix(target.suffix + ".bak")
        try:
            shutil.copy2(target, bak_path)
        except OSError:
            pass

    fd, tmp_name = tempfile.mkstemp(
        prefix=".ludo_save_",
        suffix=".tmp",
        dir=str(target.parent),
    )
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(data, fh, indent=2)
        tmp_path.replace(target)
    finally:
        if tmp_path.exists():
            tmp_path.unlink(missing_ok=True)
    return target


def load_match_from_file(file_path: Path) -> LudoGame:
    """Load and validate a saved LudoGame state from a JSON file."""
    target = Path(file_path)
    if not target.is_file():
        raise FileNotFoundError(f"Saved match file not found: {target}")
    size = target.stat().st_size
    if size == 0:
        raise ValueError(f"Saved match file is empty (0 bytes): {target.name}")
    if size > MAX_SAVE_FILE_BYTES:
        raise ValueError(
            f"Saved match file exceeds {MAX_SAVE_FILE_BYTES} bytes limit ({size} bytes)."
        )
    try:
        raw_text = target.read_text(encoding="utf-8")
        payload = json.loads(raw_text)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Corrupted or malformed JSON save file: {exc}") from exc

    return deserialize_game(payload)
