# Architecture & Invariants Guide — Ludo Royale (`ludo-game-python`)

**Creator & Maintainer**: Akshay Budarapu ([https://github.com/Akshay-Budarapu](https://github.com/Akshay-Budarapu))

## 1. Layered Package Separation

- **`ludo_game.config`**: Portable/OS data directory resolution (`resolve_data_dir`) and atomic `LudoSettings` JSON persistence.
- **`ludo_game.core.engine`**: Pure deterministic finite-state machine (`LudoGame`, `LudoRuleset`, `Player`, `Token`, `Dice`, `LudoBoard`, `MoveResult`, `GameEvent`). Zero GUI imports.
- **`ludo_game.core.ai`**: Multi-tier heuristic AI evaluator (`Beginner`, `Standard`, `Advanced`) and tactical hint generator (`get_move_hint`).
- **`ludo_game.services.persistence`**: Atomic JSON save/load with `.bak` preservation and 1 MiB ceiling.
- **`ludo_game.services.history`**: `MatchHistoryStore` and deterministic `replay_match_from_record()`.
- **`ludo_game.ui`**: Multi-theme tabletop palettes (`theme.py`), accessible widgets (`components.py`), and 4-view `LudoApp` (`app.py`).

## 2. Formal Engine Invariants (`validate_invariants`)

1. **Player Count & Distinct Colors**: `2 <= len(game.players) <= 4`, and every player has a unique `PlayerColor`.
2. **Token Cardinality & Bounds**: Every player owns exactly 4 tokens with `token_id == [0, 1, 2, 3]` and `-1 <= token.progress <= 56`.
3. **Turn & Dice Bounds**: `0 <= current_player_index < len(players)`, `current_roll is None or 1 <= current_roll <= 6`, and `0 <= consecutive_sixes <= 2`.
4. **Post-Victory Lock**: When `game.winner is not None`, `game.phase == GamePhase.GAME_OVER`, `game.current_roll is None`, and both `roll_dice()` and `move_token()` raise `RuntimeError` without mutating state.
5. **No Partial Mutation on Invalid Move**: `move_token()` validates token index and `explain_move_unavailable()` *before* mutating any token progress, capture count, or turn index.

## 3. Race-Safe AI Callback Lifecycle

In Tkinter event-driven applications, scheduling an AI step via `root.after(delay_ms, callback)` creates a hazard if the user clicks **New Game**, **Restart**, or **Load Match** before the timer fires. `LudoApp` eliminates this race condition using a monotonically incrementing `self._match_generation` integer:
- `_cancel_ai()` increments `self._match_generation` and calls `root.after_cancel(self.ai_job)`.
- Each scheduled callback captures `(expected_generation, expected_player_index)` at scheduling time and aborts immediately if either value no longer matches the active state.
