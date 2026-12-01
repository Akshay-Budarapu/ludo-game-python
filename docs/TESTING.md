# Testing & Verification Guide — Ludo Royale (`ludo-game-python`)

## Running Automated Tests

```bash
# Using pytest
python -m pytest -v

# Using the standalone standard-library test runner
python scripts/test.py

# Lint with Ruff
ruff check .
```

## Test Suite Matrix

| Test File | Verified Behaviors |
| :--- | :--- |
| `tests/unit/test_ludo_engine.py` | Global track mapping for all 4 colors, safe squares, captures, yard exit on 6, home stretch immunity, exact finish & overshoot rejection, extra turns (6, capture, finish), triple-six forfeit & non-six reset, friendly blockades variant, post-victory action lock, no partial mutation on invalid move, 25-match seeded invariant simulations, deterministic seed reproducibility |
| `tests/unit/test_ai_policy.py` | Legal-only move guarantee across all states, immediate win/finish priority, capture & safe-square scoring, Beginner vs. Standard vs. Advanced threat-escape differentiation, deterministic tie-breaking, 30-match full AI vs. AI simulation batch completing with zero invariant violations |
| `tests/integration/test_persistence.py` | Save/load round-trip across phases (waiting-for-roll, post-roll choosing-token, AI turn), `.bak` backup preservation, legacy Schema v1 migration, rejection of malformed JSON, empty/oversized files, unknown schema versions, duplicate colors, invalid token bounds, impossible turn/dice states, `MatchHistoryStore` recording, JSON export, and deterministic `replay_match_from_record()` |
| `tests/unit/test_ui_lifecycle.py` | Headless mock-Tkinter tests verifying generation-guarded AI callback cancellation on New Game/Restart/Load/Close, stale callback rejection, quadrant & stacked-token click hit-testing, keyboard token shortcuts (`1–4`), unavailable move explanation banner, and game-over control locking |
