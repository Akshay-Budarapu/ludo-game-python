"""Unit and multi-match simulation tests for Ludo Royale heuristic AI tiers (Beginner, Standard, Advanced)."""

from __future__ import annotations

import time

from ludo_game.core.ai import choose_best_move, get_move_hint, rank_legal_moves
from ludo_game.core.engine import (
    HOME_FINISH,
    AIDifficulty,
    LudoGame,
    PlayerColor,
)


def test_ai_prioritizes_immediate_finish_and_capture() -> None:
    game = LudoGame()
    red = game.players[0]
    red.tokens[0].progress = HOME_FINISH - 2
    red.tokens[1].progress = 4
    game.roll_dice(forced_value=2)
    for diff in (AIDifficulty.BEGINNER, AIDifficulty.STANDARD, AIDifficulty.ADVANCED):
        assert choose_best_move(game, difficulty=diff) == 0

    # Capture priority test: token 1 can capture Yellow at global square 7 (Yellow progress 33)
    game2 = LudoGame()
    r2 = game2.players[0]
    y2 = game2.players[1]
    r2.tokens[0].progress = 10  # moves to 13 (safe start square)
    r2.tokens[1].progress = 4   # moves to 7 (captures Yellow)
    y2.tokens[0].progress = 33  # global 7
    game2.roll_dice(forced_value=3)
    assert choose_best_move(game2, difficulty=AIDifficulty.STANDARD) == 1
    hint = get_move_hint(game2)
    assert hint is not None and hint.token_id == 1 and hint.captures_opponent is True


def test_advanced_ai_threat_escape_differentiation() -> None:
    game = LudoGame()
    red = game.players[0]
    yellow = game.players[1]

    # Red token 0 is at progress 15 (low progress, no trailing threat)
    # Red token 1 is at progress 40 (high progress, chased 2 squares behind at global 38 by Yellow at progress 12)
    red.tokens[0].progress = 15
    red.tokens[1].progress = 40
    yellow.tokens[0].progress = 12  # Yellow start 26 + 12 = global 38 (2 behind Red token 1 at global 40)

    game.roll_dice(forced_value=5)
    ranked_adv = rank_legal_moves(game, difficulty=AIDifficulty.ADVANCED)
    assert ranked_adv[0].token_id == 1
    assert "Escapes" in ranked_adv[0].headline_reason


def test_thirty_seeded_full_ai_matches_complete_cleanly_within_time_budget() -> None:
    configs = [
        (PlayerColor.RED, "Red AI", True, AIDifficulty.ADVANCED),
        (PlayerColor.GREEN, "Green AI", True, AIDifficulty.STANDARD),
        (PlayerColor.YELLOW, "Yellow AI", True, AIDifficulty.BEGINNER),
        (PlayerColor.BLUE, "Blue AI", True, AIDifficulty.ADVANCED),
    ]
    t0 = time.monotonic()
    completed_winners: list[PlayerColor] = []

    for seed in range(1, 31):
        game = LudoGame(player_configs=configs, seed=seed)
        steps = 0
        while game.winner is None and steps < 2500:
            steps += 1
            _, legal, _ = game.roll_dice()
            if legal:
                move = game.choose_ai_move()
                assert move in legal
                game.move_token(move)
            game.validate_invariants()
        assert game.winner is not None, f"Seed {seed} did not finish within 2500 turns"
        completed_winners.append(game.winner)

    elapsed = time.monotonic() - t0
    assert len(completed_winners) == 30
    assert elapsed < 5.0, f"30 AI simulations took too long: {elapsed:.2f}s"
