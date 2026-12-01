"""Application configuration, portable data directory resolution, and user settings for Ludo Royale.

Created and owned by Akshay Budarapu (https://github.com/Akshay-Budarapu).
"""

from __future__ import annotations

import json
import os
import platform
import tempfile
from dataclasses import asdict, dataclass
from pathlib import Path

APP_TITLE = "Ludo Royale — Strategy Board Game"
APP_SHORT_TITLE = "Ludo Game"
APP_VERSION = "2.0.0"
AUTHOR = "Akshay Budarapu"
MAINTAINER = "Akshay Budarapu"
GITHUB_USERNAME = "Akshay-Budarapu"
GITHUB_URL = "https://github.com/Akshay-Budarapu"
REPO_URL = "https://github.com/Akshay-Budarapu/ludo-game-python"
COPYRIGHT_LINE = "Copyright (c) 2026 Akshay Budarapu"

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
ASSETS_DIR = REPO_ROOT / "assets"
ICON_PATH = ASSETS_DIR / "icons" / "ludo_game.png"


def resolve_data_dir(custom_dir: Path | str | None = None) -> Path:
    """Resolve a writable application data directory for saves, match history, and settings.

    Order of precedence:
    1. Explicit `custom_dir` argument.
    2. `LUDO_GAME_DATA_DIR` environment variable.
    3. Repository-local `data/` folder if writable (portable mode).
    4. OS-standard per-user data directory (`%LOCALAPPDATA%`, `~/Library/Application Support`, or `$XDG_DATA_HOME`).
    """
    if custom_dir is not None:
        target = Path(custom_dir).expanduser().resolve()
        target.mkdir(parents=True, exist_ok=True)
        return target

    env_override = os.environ.get("LUDO_GAME_DATA_DIR", "").strip()
    if env_override:
        target = Path(env_override).expanduser().resolve()
        target.mkdir(parents=True, exist_ok=True)
        return target

    local_data = REPO_ROOT / "data"
    try:
        local_data.mkdir(parents=True, exist_ok=True)
        probe = local_data / ".write_probe"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink()
        return local_data
    except OSError:
        pass

    system = platform.system()
    if system == "Windows":
        base = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local"))
    elif system == "Darwin":
        base = Path.home() / "Library" / "Application Support"
    else:
        base = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share"))

    user_dir = base / "ludo-game-python"
    user_dir.mkdir(parents=True, exist_ok=True)
    return user_dir


DATA_DIR = resolve_data_dir()
DEFAULT_SAVE_PATH = DATA_DIR / "saved_match.json"
DEFAULT_HISTORY_PATH = DATA_DIR / "match_history.json"
DEFAULT_SETTINGS_PATH = DATA_DIR / "settings.json"


@dataclass
class LudoSettings:
    """Persisted user preferences for board theme, AI timing, accessibility, and rules."""

    theme_name: str = "Royal Indigo"
    ai_delay_ms: int = 420
    show_move_hints: bool = True
    show_colorblind_badges: bool = True
    reduced_motion: bool = False
    confirm_before_new_game: bool = True
    default_ai_difficulty: str = "standard"

    def to_dict(self) -> dict[str, object]:
        return asdict(self)

    @classmethod
    def from_dict(cls, payload: dict[str, object]) -> LudoSettings:
        valid_themes = ("Royal Indigo", "Warm Parchment", "High Contrast Obsidian")
        theme = str(payload.get("theme_name", "Royal Indigo"))
        if theme not in valid_themes:
            theme = "Royal Indigo"
        try:
            delay = max(50, min(2000, int(payload.get("ai_delay_ms", 420))))
        except (TypeError, ValueError):
            delay = 420
        diff = str(payload.get("default_ai_difficulty", "standard")).lower()
        if diff not in ("beginner", "standard", "advanced"):
            diff = "standard"
        return cls(
            theme_name=theme,
            ai_delay_ms=delay,
            show_move_hints=bool(payload.get("show_move_hints", True)),
            show_colorblind_badges=bool(payload.get("show_colorblind_badges", True)),
            reduced_motion=bool(payload.get("reduced_motion", False)),
            confirm_before_new_game=bool(payload.get("confirm_before_new_game", True)),
            default_ai_difficulty=diff,
        )


def load_settings(settings_path: Path = DEFAULT_SETTINGS_PATH) -> LudoSettings:
    """Load LudoSettings from JSON, returning safe defaults if missing or malformed."""
    path = Path(settings_path)
    if not path.is_file():
        return LudoSettings()
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(raw, dict):
            return LudoSettings.from_dict(raw)
    except (OSError, json.JSONDecodeError, ValueError):
        pass
    return LudoSettings()


def save_settings(
    settings: LudoSettings,
    settings_path: Path = DEFAULT_SETTINGS_PATH,
) -> Path:
    """Atomically save user settings to JSON."""
    path = Path(settings_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(
        prefix=".ludo_settings_",
        suffix=".tmp",
        dir=str(path.parent),
    )
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(settings.to_dict(), fh, indent=2)
        tmp_path.replace(path)
    finally:
        if tmp_path.exists():
            tmp_path.unlink(missing_ok=True)
    return path
