# Ludo Royale — Strategy Board Game (`ludo-game-python`)

> **Refined 2-to-4 player and multi-tier heuristic AI Ludo strategy board game with deterministic replay history, versioned save validation, and accessible Tkinter Canvas presentation.**

![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?style=flat-square&logo=python&logoColor=white)
![License](https://img.shields.io/badge/License-MIT-4ADE80?style=flat-square)
![Version](https://img.shields.io/badge/Version-2.0.0-E29B58?style=flat-square)
![Architecture](https://img.shields.io/badge/Engine-Pure%20Deterministic%20FSM-8B78D6?style=flat-square)

**Created and owned by [Akshay Budarapu](https://github.com/Akshay-Budarapu)**

## 1. Overview

**Ludo Royale — Strategy Board Game** (`ludo-game-python`) is a desktop digital board game engineered in Python 3.11+ with a strict boundary between its pure, deterministic rule engine (`ludo_game.core.engine`), its multi-tier heuristic AI evaluator (`ludo_game.core.ai`), its atomic JSON save and replay services (`ludo_game.services`), and its 15×15 Tkinter Canvas tabletop interface (`ludo_game.ui.app`).

It provides a complete four-view product experience:
1. **Board Arena**: 15×15 Canvas board with four corner yards, 8 star-marked safe squares, colored home stretches, center finish triangles, pip-rendered die, turn-phase indicator, tactical move hints, keyboard shortcuts (`Space`/`R` to roll, `1–4` to move tokens), and scrollable match event log.
2. **Match Setup & Rules**: Configure 2-player or 4-player seats (Human vs. AI or Local Hot-Seat), select AI heuristic difficulty (`beginner`, `standard`, `advanced`), toggle optional **Friendly Double-Token Blockades**, and set an optional integer RNG seed for reproducible debugging and replays.
3. **Match History & Replay**: Browse completed match summaries, track lifetime human vs. AI win statistics and capture totals, deterministically replay any recorded match from its event log (`replay_match_from_record`), and export match records to JSON.
4. **Rules Guide, Settings & About**: Switch between **Royal Indigo**, **Warm Parchment**, and **High Contrast Obsidian** tabletop themes, adjust AI thinking delay (`100–1000 ms`), toggle colorblind token shape/letter badges (`R▲`, `G■`, `Y●`, `B◆`), and inspect official rules and attribution.

## 2. Screenshots

Screenshots reside in [`screenshots/`](screenshots/) and are documented in [`docs/SCREENSHOTS.md`](docs/SCREENSHOTS.md):

| Target File | Captured View |
| :--- | :--- |
| `screenshots/01-board-arena-royal-indigo.png` | 15×15 Board Arena in Royal Indigo theme with active turn panel and tactical hint |
| `screenshots/02-legal-move-selection.png` | Active turn after rolling a 6 showing highlighted movable tokens and `1–4` token buttons |
| `screenshots/03-match-setup-rules.png` | Match Setup & Rules screen showing AI difficulty, RNG seed, and blockade variant toggle |
| `screenshots/04-match-history-replay.png` | Match History & Replay archive showing lifetime stats and recorded matches |
| `screenshots/05-warm-parchment-theme.png` | Board Arena rendered in Warm Parchment or High Contrast Obsidian theme |

*Note: Because automated build and test verification runs in a headless Linux container without an X11/Wayland display server, no fabricated or mocked screenshots are bundled. Follow [`docs/SCREENSHOTS.md`](docs/SCREENSHOTS.md) on a desktop session to capture live window screenshots.*

## 3. Feature Summary & Rule Engine Invariants

### Core Ludo Rules & Invariants
- **52-Square Circular Main Track**: Players enter at fixed start indices (`Red=0`, `Green=13`, `Yellow=26`, `Blue=39`). Relative progress `0..50` maps to `global_index = (START_INDICES[color] + progress) % 52`.
- **Token Progress Bounds (`-1 <= progress <= 56`)**:
  - `-1`: In home yard (requires rolling a `6` to deploy to relative progress `0`).
  - `0..50`: On the outer circular main track.
  - `51..55`: In the player's private 5-square home stretch (completely immune from opponent capture).
  - `56`: Inside the center finish triangle (requires an exact roll by default).
- **Safe Squares**: Global track indices `{0, 8, 13, 21, 26, 34, 39, 47}` (four start squares + four star squares) protect tokens of all colors from capture.
- **Captures & Bonus Turns**: Landing on one or more opponent tokens on a non-safe main-track square sends those opponent tokens back to `-1` (yard), increments the mover's `captures_made` counter, and awards a bonus roll. Rolling a `6` or reaching `56` (Home) also awards a bonus roll.
- **Triple-Six Forfeiture**: Rolling three consecutive `6`s within a single turn streak immediately forfeits the turn and advances to the next player.
- **Optional Friendly Blockades Variant (`LudoRuleset.friendly_blockades`)**: Disabled by default for smooth casual play; when enabled in Match Setup, two or more tokens of the same color on a non-safe main-track square form a blockade that opponents cannot land on or pass over.

### Multi-Tier Heuristic AI (`src/ludo_game/core/ai.py`)
- **Beginner**: Prioritizes immediate home finish, yard deployment on `6`, and forward advancement without threat lookahead.
- **Standard**: Adds opponent capture priority (`+680` per captured token), safe-square landing bonus (`+190`), home-stretch entry (`+260`), and penalty for abandoning a safe square (`-75`).
- **Advanced**: Adds full incoming-threat analysis (`1..6` squares behind current and target global positions), rewarding escaping active danger (`+90 + 2.5 * progress` per threat) and penalizing moves that expose high-progress tokens on vulnerable squares, plus friendly blockade formation scoring.

## 4. Technology Stack

| Layer | Technology |
| :--- | :--- |
| Language | Python 3.11+ (`3.11`, `3.12` verified in CI matrix) |
| GUI & Board Rendering | Tkinter Canvas / `ttk` (Python Standard Library) |
| State & History Storage | Versioned JSON (`schema_version = 2`) with `tempfile.mkstemp` atomic writes |
| Testing | `pytest` + built-in zero-dependency runner (`scripts/test.py`) |
| Linting & CI | Ruff (`pyproject.toml`) + GitHub Actions (`.github/workflows/ci.yml`) |

## 5. Architecture Overview

```text
ludo-game-python/
├── .github/workflows/ci.yml
├── main.py
├── pyproject.toml
├── src/ludo_game/
│   ├── config.py             # Portable/OS data dir resolution, atomic LudoSettings
│   ├── core/
│   │   ├── engine.py         # Pure LudoGame FSM, LudoRuleset, GameEvent, serialize/deserialize
│   │   └── ai.py             # Beginner/Standard/Advanced heuristic AI & get_move_hint()
│   ├── services/
│   │   ├── persistence.py    # Atomic JSON save/load, 1 MiB ceiling, .bak preservation
│   │   └── history.py        # MatchHistoryStore, lifetime stats, replay_match_from_record()
│   └── ui/
│       ├── theme.py          # Royal Indigo, Warm Parchment, High Contrast Obsidian palettes
│       ├── components.py     # Accessible CardFrame, ActionButton, StatusBanner, AppHeader
│       └── app.py            # 4-view LudoApp with generation-guarded AI callback scheduling
└── tests/
    ├── unit/
    │   ├── test_ludo_engine.py
    │   ├── test_ai_policy.py
    │   └── test_ui_lifecycle.py
    └── integration/
        └── test_persistence.py
```

See [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) for state invariants and callback race-safety documentation.

## 6. Installation & Launch Instructions

**Ludo Royale** runs entirely on the Python 3.11+ standard library (`tkinter`, `random`, `json`) with zero third-party runtime dependencies.

### Windows (PowerShell)

```powershell
git clone https://github.com/Akshay-Budarapu/ludo-game-python.git
cd ludo-game-python
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
python scripts/setup.py
python main.py
```

### Linux / macOS

```bash
# Ubuntu / Debian Linux: install system Tkinter support if needed
# sudo apt update && sudo apt install -y python3-tk

git clone https://github.com/Akshay-Budarapu/ludo-game-python.git
cd ludo-game-python
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev]"
python scripts/setup.py
python main.py
```

## 7. Controls & Accessibility

| Control / Shortcut | Action |
| :--- | :--- |
| `Space` or `R` | Roll the 6-sided die on a human player's turn |
| `1`, `2`, `3`, `4` | Move Token `#1`, `#2`, `#3`, or `#4` via keyboard without mouse clicking |
| `Left-Click Token` | Move clicked token (or display explanation in status banner if move is unavailable) |
| `Ctrl + S` | Save active match state atomically to `data/saved_match.json` |
| `Ctrl + L` | Load and resume saved match from `data/saved_match.json` |
| `Ctrl + N` | Start a new match (with confirmation if an active match is in progress) |

**Accessibility Features**:
- Colorblind token badges (`R▲`, `G■`, `Y●`, `B◆`) ensure player identity is never conveyed by color alone.
- High Contrast Obsidian and Warm Parchment themes alongside Royal Indigo.
- Reduced-motion toggle and configurable AI thinking delay (`100–1000 ms`).

## 8. Save-File Location & Compatibility Policy

- Active match saves are written atomically to `data/saved_match.json` (with automatic fallback to `%LOCALAPPDATA%/ludo-game-python` if installed in a read-only directory, or custom override via `LUDO_GAME_DATA_DIR`).
- Before overwriting an existing valid save, `save_match_to_file()` preserves the previous save at `data/saved_match.json.bak`.
- `deserialize_game()` supports both legacy Schema v1 saves and Schema v2 saves while rejecting malformed JSON, oversized files (`> 1 MiB`), duplicate colors, out-of-range token coordinates (`not in -1..56`), or impossible turn/dice combinations.

## 9. Testing & Verification

```bash
# Run with pytest (when dev dependencies are installed)
python -m pytest -v

# Run with the standalone standard-library test runner
python scripts/test.py

# Lint with Ruff
ruff check .
```

See [`docs/TESTING.md`](docs/TESTING.md) for the complete test matrix including 30-match seeded AI simulations.

## 10. Asset & Dependency License Inventory

- **Runtime Dependencies**: Python 3.11+ Standard Library only (`tkinter`, `random`, `json`, `dataclasses`, `enum`, `pathlib`, `tempfile`).
- **Bundled Icon (`assets/icons/ludo_game.png`)**: Original 64×64 RGBA PNG icon created for this repository and distributed under the repository's MIT License.
- **Fonts (`assets/fonts/README.md`)**: Uses OS-bundled system fonts (`Segoe UI`, `SF Pro Text`, `DejaVu Sans`, `Consolas`, `DejaVu Sans Mono`); no third-party font binaries are embedded.

## 11. Known Limitations & Roadmap

- **Known Limitations**: Interactive window rendering requires a local desktop display (`Windows`, `macOS`, or `Linux X11/Wayland`). Multiplayer is local hot-seat or vs. built-in heuristic AI (no online networking).
- **Roadmap**: Optional tournament clock timer per player and exportable SVG board diagrams.

## 12. License & Attribution

Distributed under the **MIT License**. See [`LICENSE`](LICENSE) for full license text.

- **Creator & Sole Owner**: **Akshay Budarapu**
- **Maintainer**: **Akshay Budarapu**
- **GitHub Profile**: [https://github.com/Akshay-Budarapu](https://github.com/Akshay-Budarapu)
- **Repository**: [https://github.com/Akshay-Budarapu/ludo-game-python](https://github.com/Akshay-Budarapu/ludo-game-python)
- **Copyright**: Copyright (c) 2026 Akshay Budarapu
