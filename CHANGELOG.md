# Changelog

All notable changes to **Ludo Royale — Strategy Board Game** (`ludo-game-python`) are documented in this file.

## [2.0.0] - 2026-12-01

### Added
- **Multi-View Product Interface (`ui/app.py`)**: Expanded into 4 views: *Board Arena*, *Match Setup & Rules*, *Match History & Replay*, and *Rules Guide, Settings & About*.
- **Multi-Tier Heuristic AI (`core/ai.py`)**: Extracted AI decision policy into `core/ai.py` with `Beginner`, `Standard`, and `Advanced` (threat-exposure & escape analysis) tiers plus human tactical hints (`get_move_hint`).
- **Configurable Rulesets & Reproducible Seeds (`core/engine.py`)**: Added `LudoRuleset` (including optional `friendly_blockades`), `GamePhase`, `GameEvent` replay logging, `explain_move_unavailable()`, `validate_invariants()`, and integer RNG seed support.
- **Match History & Deterministic Replay (`services/history.py`)**: Added `MatchHistoryStore`, `AggregateMatchStats`, JSON match export, and `replay_match_from_record()`.
- **Hardened Atomic Persistence (`services/persistence.py`)**: Added Schema v2 versioning (backward-compatible with v1), 1 MiB file size ceiling, `.bak` backup preservation, atomic `tempfile.mkstemp` writes, and cross-field invariant validation.
- **Race-Safe AI Callback Lifecycle**: Generation-tagged (`_match_generation`) `after()` scheduling prevents stale AI callbacks from executing after New Game, Restart, Load Match, or window close.
- **Accessibility & Tabletop Themes (`ui/theme.py`)**: Added `Royal Indigo`, `Warm Parchment`, and `High Contrast Obsidian` palettes, colorblind shape+letter token badges (`R▲`, `G■`, `Y●`, `B◆`), and full keyboard controls (`Space`/`R`, `1–4`, `Ctrl+S`, `Ctrl+L`, `Ctrl+N`).
- **CI Workflow**: Added `.github/workflows/ci.yml` testing Python 3.11 and 3.12 on Ubuntu, Windows, and macOS.

### Fixed
- Corrected all creator, owner, copyright-holder, and maintainer metadata across `LICENSE`, `pyproject.toml`, `config.py`, `README.md`, `SECURITY.md`, and `docs/` to **Akshay Budarapu** (`https://github.com/Akshay-Budarapu`).
- Fixed `YARD_TOKEN_COORDS[PlayerColor.YELLOW]` token #4 coordinate typo and prevented human keyboard/button roll triggers during AI turns.

## [1.0.0] - 2026-12-01

### Added
- Initial standalone Ludo board game with 15×15 Tkinter Canvas board, 2–4 player modes, basic AI, and JSON save/load.
