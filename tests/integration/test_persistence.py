"""Integration tests for Ludo Royale atomic JSON persistence, untrusted input rejection, and match replay."""

from __future__ import annotations

from pathlib import Path

from ludo_game.config import (
    ICON_PATH,
    LudoSettings,
    load_settings,
    resolve_data_dir,
    save_settings,
)
from ludo_game.core.engine import (
    AIDifficulty,
    GamePhase,
    LudoGame,
    PlayerColor,
    deserialize_game,
    serialize_game,
)
from ludo_game.services.history import (
    MatchHistoryStore,
    replay_match_from_record,
)
from ludo_game.services.persistence import (
    MAX_SAVE_FILE_BYTES,
    load_match_from_file,
    save_match_to_file,
)


def test_save_and_resume_across_game_phases_and_backup_preservation(tmp_path: Path) -> None:
    game = LudoGame(seed=77)
    game.players[0].tokens[0].progress = 14
    game.players[1].tokens[2].progress = 52
    game.current_player_index = 1

    save_file = tmp_path / "ludo_save.json"
    save_match_to_file(game, save_file)
    assert save_file.is_file()

    restored = load_match_from_file(save_file)
    assert restored.current_player.color == PlayerColor.YELLOW
    assert restored.players[0].tokens[0].progress == 14
    assert restored.players[1].tokens[2].progress == 52
    assert restored.phase == GamePhase.WAITING_FOR_ROLL

    # Save immediately after rolling a 6 (CHOOSING_TOKEN phase)
    restored.roll_dice(forced_value=6)
    assert restored.phase == GamePhase.CHOOSING_TOKEN
    save_match_to_file(restored, save_file)

    # Previous valid save must be preserved at .json.bak
    bak_file = tmp_path / "ludo_save.json.bak"
    assert bak_file.is_file()

    restored_mid_turn = load_match_from_file(save_file)
    assert restored_mid_turn.phase == GamePhase.CHOOSING_TOKEN
    assert restored_mid_turn.current_roll == 6
    res = restored_mid_turn.move_token(0)
    assert res.new_progress == 0


def test_backward_compatible_v1_save_loading() -> None:
    v1_payload = {
        "current_player_index": 0,
        "current_roll": None,
        "consecutive_sixes": 1,
        "winner": None,
        "players": [
            {"color": "Red", "name": "Red", "is_ai": False, "tokens": [0, -1, -1, -1]},
            {"color": "Yellow", "name": "Yellow", "is_ai": True, "tokens": [-1, -1, -1, -1]},
        ],
    }
    game = deserialize_game(v1_payload)
    assert game.players[0].tokens[0].progress == 0
    assert game.consecutive_sixes == 1


def test_untrusted_and_corrupted_saves_rejected(tmp_path: Path) -> None:
    base = serialize_game(LudoGame())

    # 1. Unknown schema version
    bad_ver = dict(base, schema_version=99)
    # 2. Invalid PlayerColor enum
    bad_color = dict(base, players=[dict(base["players"][0], color="Purple"), base["players"][1]])  # type: ignore[index]
    # 3. Duplicate player colors
    dup_color = dict(base, players=[base["players"][0], base["players"][0]])  # type: ignore[index]
    # 4. Out-of-bounds token coordinate
    bad_tok = dict(
        base,
        players=[dict(base["players"][0], tokens=[99, -1, -1, -1]), base["players"][1]],  # type: ignore[index]
    )
    # 5. Wrong token count (only 3 tokens)
    short_tok = dict(
        base,
        players=[dict(base["players"][0], tokens=[0, 0, 0]), base["players"][1]],  # type: ignore[index]
    )
    # 6. Impossible pending roll when all tokens are in yard and roll is 3 (0 legal moves)
    impossible_roll = dict(base, current_roll=3)
    # 7. Out-of-bounds turn index
    bad_turn = dict(base, current_player_index=5)

    for idx, invalid_payload in enumerate(
        (bad_ver, bad_color, dup_color, bad_tok, short_tok, impossible_roll, bad_turn)
    ):
        raised = False
        try:
            deserialize_game(invalid_payload)
        except ValueError:
            raised = True
        assert raised, f"Case #{idx} did not raise ValueError"

    # Empty file and oversized file checks
    empty_f = tmp_path / "empty.json"
    empty_f.write_text("", encoding="utf-8")
    oversized_f = tmp_path / "huge.json"
    oversized_f.write_bytes(b"x" * (MAX_SAVE_FILE_BYTES + 10))
    truncated_f = tmp_path / "trunc.json"
    truncated_f.write_text('{"players": [', encoding="utf-8")

    for bad_path in (empty_f, oversized_f, truncated_f):
        raised = False
        try:
            load_match_from_file(bad_path)
        except ValueError:
            raised = True
        assert raised


def test_match_history_export_and_deterministic_replay(tmp_path: Path) -> None:
    store = MatchHistoryStore(tmp_path / "history.json")
    configs = [
        (PlayerColor.RED, "Red AI", True, AIDifficulty.STANDARD),
        (PlayerColor.YELLOW, "Yellow AI", True, AIDifficulty.BEGINNER),
    ]
    game = LudoGame(player_configs=configs, seed=101)
    while game.winner is None:
        _, legal, _ = game.roll_dice()
        if legal:
            choice = game.choose_ai_move()
            assert choice is not None
            game.move_token(choice)

    rec = store.record_completed_match(game, duration_seconds=12.4)
    assert rec.winner_color == game.winner.value
    assert len(store.list_matches()) == 1

    stats = store.get_aggregate_stats()
    assert stats.total_matches == 1
    assert stats.ai_wins == 1

    exported_file = tmp_path / "exported_match.json"
    store.export_match_record(rec.match_id, exported_file)
    assert exported_file.is_file()

    # Replaying from recorded events must deterministically reach the exact same winner and final token states
    replayed = replay_match_from_record(rec)
    assert replayed.winner == game.winner
    assert replayed.turn_counter == game.turn_counter
    for p_orig, p_rep in zip(game.players, replayed.players, strict=True):
        assert [t.progress for t in p_orig.tokens] == [t.progress for t in p_rep.tokens]

    # Saving and reloading preserves event_log entries
    save_with_log = tmp_path / "with_log.json"
    save_match_to_file(replayed, save_with_log)
    loaded_with_log = load_match_from_file(save_with_log)
    assert len(loaded_with_log.event_log) == min(200, len(replayed.event_log))
    assert loaded_with_log.get_standings()[0].color == game.winner

    cfg_path = tmp_path / "settings.json"
    save_settings(LudoSettings(theme_name="Warm Parchment", ai_delay_ms=250), cfg_path)
    loaded_cfg = load_settings(cfg_path)
    assert loaded_cfg.theme_name == "Warm Parchment"
    assert loaded_cfg.ai_delay_ms == 250
    assert resolve_data_dir(tmp_path / "custom_dir").is_dir()
    assert ICON_PATH.is_file()
