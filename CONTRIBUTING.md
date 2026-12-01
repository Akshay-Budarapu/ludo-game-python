# Contributing to Ludo Royale — Strategy Board Game

Thank you for your interest in contributing to **Ludo Royale** (`ludo-game-python`), created and maintained by **Akshay Budarapu** ([https://github.com/Akshay-Budarapu](https://github.com/Akshay-Budarapu)).

## Guidelines

1. **Pure Rule Engine**: Keep `src/ludo_game/core/engine.py` and `src/ludo_game/core/ai.py` 100% free of Tkinter imports so all game rules and AI simulations run deterministically in headless environments.
2. **State Invariants**: Any rule addition must maintain `game.validate_invariants()` across seeded multi-match simulations.
3. **Testing & Linting**: Run `ruff check .`, `python -m pytest -v`, and `python scripts/test.py` before opening a pull request.
