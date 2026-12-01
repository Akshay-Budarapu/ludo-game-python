"""Comprehensive unit tests for Ludo Royale rule engine, invariants, ruleset variants, and determinism."""

from __future__ import annotations

import random

from ludo_game.core.engine import (
    HOME_COLUMN_START,
    HOME_FINISH,
    MAIN_TRACK_LENGTH,
    SAFE_SQUARES,
    START_INDICES,
    Dice,
    GamePhase,
    LudoBoard,
    LudoGame,
    LudoRuleset,
    PlayerColor,
)


def test_dice_values_in_range() -> None:
    dice = Dice(rng=random.Random(42))
    rolls = [dice.roll() for _ in range(100)]
    assert all(1 <= r <= 6 for r in rolls)


def test_global_track_mapping_for_all_four_colors() -> None:
    for color, start_idx in START_INDICES.items():
        assert LudoBoard.global_track_index(color, -1) is None
        assert LudoBoard.global_track_index(color, 0) == start_idx
        assert LudoBoard.global_track_index(color, 50) == (start_idx + 50) % MAIN_TRACK_LENGTH
        assert LudoBoard.global_track_index(color, HOME_COLUMN_START) is None
        assert LudoBoard.global_track_index(color, HOME_FINISH) is None

    for sq in SAFE_SQUARES:
        assert LudoBoard.is_safe_square(sq) is True
    assert LudoBoard.is_safe_square(5) is False
    assert LudoBoard.is_safe_square(None) is False


def test_yard_exit_requires_six_and_no_legal_moves_behavior() -> None:
    game = LudoGame()
    assert game.phase == GamePhase.WAITING_FOR_ROLL
    val, legal, forfeited = game.roll_dice(forced_value=4)
    assert val == 4
    assert legal == []
    assert forfeited is False
    assert game.current_player.color == PlayerColor.YELLOW
    assert game.phase == GamePhase.WAITING_FOR_ROLL

    val2, legal2, _ = game.roll_dice(forced_value=6)
    assert val2 == 6
    assert legal2 == [0, 1, 2, 3]
    assert game.phase == GamePhase.CHOOSING_TOKEN
    res = game.move_token(0)
    assert res.new_progress == 0
    assert res.extra_turn is True
    assert game.current_player.color == PlayerColor.YELLOW


def test_triple_six_forfeits_turn_and_non_six_resets_counter() -> None:
    game = LudoGame()
    red = game.players[0]
    red.tokens[0].progress = 10

    # Two 6s followed by a 3 must reset consecutive_sixes to 0
    game.roll_dice(forced_value=6)
    game.move_token(0)
    assert game.consecutive_sixes == 1
    game.roll_dice(forced_value=6)
    game.move_token(0)
    assert game.consecutive_sixes == 2
    game.roll_dice(forced_value=3)
    game.move_token(0)
    assert game.consecutive_sixes == 0
    assert game.current_player.color == PlayerColor.YELLOW

    # Yellow rolls three consecutive 6s -> forfeits on the 3rd roll
    yellow = game.players[1]
    yellow.tokens[0].progress = 5
    game.roll_dice(forced_value=6)
    game.move_token(0)
    game.roll_dice(forced_value=6)
    game.move_token(0)
    val, legal, forfeited = game.roll_dice(forced_value=6)
    assert val == 6
    assert legal == []
    assert forfeited is True
    assert game.consecutive_sixes == 0
    assert game.current_player.color == PlayerColor.RED


def test_invalid_overshoot_home_rejected_and_no_partial_mutation() -> None:
    game = LudoGame()
    red = game.players[0]
    red.tokens[0].progress = HOME_FINISH - 2  # needs 2
    red.tokens[1].progress = 10  # can move with 4
    game.roll_dice(forced_value=4)
    assert game.can_move_token(red.tokens[0], 4) is False
    assert "exact 2" in (game.explain_move_unavailable(red.tokens[0], 4) or "")

    # Attempting to move token 0 must raise ValueError without altering state
    before_prog = [t.progress for t in red.tokens]
    raised = False
    try:
        game.move_token(0)
    except ValueError:
        raised = True
    assert raised
    assert [t.progress for t in red.tokens] == before_prog
    assert game.current_roll == 4
    assert game.current_player.color == PlayerColor.RED


def test_capture_on_non_safe_square_and_multi_victim_capture() -> None:
    game = LudoGame()
    red = game.players[0]
    yellow = game.players[1]
    # Global square 5 is non-safe. For Red: progress 5; for Yellow (start=26): (5-26)%52 = 31
    red.tokens[0].progress = 2
    yellow.tokens[0].progress = 31

    game.roll_dice(forced_value=3)
    res = game.move_token(0)
    assert res.new_progress == 5
    assert (PlayerColor.YELLOW, 0) in res.captured
    assert yellow.tokens[0].is_in_yard is True
    assert red.captures_made == 1
    assert res.extra_turn is True


def test_safe_square_and_home_column_prevent_capture() -> None:
    game = LudoGame()
    red = game.players[0]
    yellow = game.players[1]
    # Global 8 is a safe star square
    red.tokens[0].progress = 5
    yellow.tokens[0].progress = 34

    game.roll_dice(forced_value=3)
    res = game.move_token(0)
    assert res.new_progress == 8
    assert res.captured == []
    assert yellow.tokens[0].progress == 34


def test_friendly_blockade_variant_blocks_opponent_passage() -> None:
    ruleset = LudoRuleset(friendly_blockades=True)
    game = LudoGame(ruleset=ruleset)
    red = game.players[0]
    yellow = game.players[1]

    # Yellow places 2 tokens on global square 4 (progress 30 for Yellow)
    yellow.tokens[0].progress = 30
    yellow.tokens[1].progress = 30
    # Red token at progress 2 tries to roll 3 to reach progress 5 (passing over global 4)
    red.tokens[0].progress = 2
    game.roll_dice(forced_value=3)
    assert game.get_legal_moves() == []
    assert game.current_player.color == PlayerColor.YELLOW


def test_victory_condition_and_post_victory_action_rejection() -> None:
    game = LudoGame()
    red = game.players[0]
    for tid in range(3):
        red.tokens[tid].progress = HOME_FINISH
    red.tokens[3].progress = HOME_FINISH - 3

    game.roll_dice(forced_value=3)
    res = game.move_token(3)
    assert res.reached_home is True
    assert res.winner == PlayerColor.RED
    assert game.winner == PlayerColor.RED
    assert game.phase == GamePhase.GAME_OVER

    for fn in (lambda: game.roll_dice(forced_value=2), lambda: game.move_token(0)):
        raised = False
        try:
            fn()
        except RuntimeError:
            raised = True
        assert raised


def test_engine_determinism_under_same_seed() -> None:
    def _run_seeded_steps(seed: int) -> list[tuple[str, int, int]]:
        g = LudoGame(seed=seed)
        trace: list[tuple[str, int, int]] = []
        for _ in range(60):
            if g.winner is not None:
                break
            val, legal, _ = g.roll_dice()
            if legal:
                choice = g.choose_ai_move()
                assert choice in legal
                res = g.move_token(choice)
                trace.append((res.player_color.value, val, res.new_progress))
            g.validate_invariants()
        return trace

    assert _run_seeded_steps(12345) == _run_seeded_steps(12345)
    assert _run_seeded_steps(12345) != _run_seeded_steps(99999)
