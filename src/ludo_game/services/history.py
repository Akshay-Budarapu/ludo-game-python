"""Match history store, lifetime statistics, and deterministic replay engine for Ludo Royale.

Created and owned by Akshay Budarapu (https://github.com/Akshay-Budarapu).
"""

from __future__ import annotations

import json
import os
import tempfile
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from pathlib import Path

from ludo_game.core.engine import (
    LudoGame,
    LudoRuleset,
    PlayerColor,
)


@dataclass(frozen=True)
class CompletedMatchRecord:
    """Summary and replay action log for a completed Ludo match."""

    match_id: str
    completed_at: str
    winner_color: str
    winner_name: str
    winner_is_ai: bool
    total_turns: int
    total_captures: int
    duration_seconds: float
    seed: int | None
    ruleset: dict[str, bool]
    players: list[dict[str, object]]
    replay_events: list[dict[str, object]] = field(default_factory=list)

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


@dataclass(frozen=True)
class AggregateMatchStats:
    """Lifetime statistics computed across completed matches."""

    total_matches: int
    human_wins: int
    ai_wins: int
    total_captures: int
    avg_turns_per_match: float
    fastest_win_turns: int


class MatchHistoryStore:
    """Persists completed Ludo matches and exports shareable match records."""

    MAX_STORED_MATCHES = 100

    def __init__(self, history_path: Path) -> None:
        self.history_path = Path(history_path)

    def list_matches(self) -> list[CompletedMatchRecord]:
        if not self.history_path.is_file():
            return []
        try:
            raw = json.loads(self.history_path.read_text(encoding="utf-8"))
            if not isinstance(raw, list):
                return []
            records: list[CompletedMatchRecord] = []
            for item in raw:
                if not isinstance(item, dict):
                    continue
                records.append(
                    CompletedMatchRecord(
                        match_id=str(item.get("match_id", f"match-{len(records)+1:03d}")),
                        completed_at=str(item.get("completed_at", "")),
                        winner_color=str(item.get("winner_color", "Red")),
                        winner_name=str(item.get("winner_name", "Red")),
                        winner_is_ai=bool(item.get("winner_is_ai", False)),
                        total_turns=int(item.get("total_turns", 0)),
                        total_captures=int(item.get("total_captures", 0)),
                        duration_seconds=float(item.get("duration_seconds", 0.0)),
                        seed=item.get("seed") if isinstance(item.get("seed"), int) else None,
                        ruleset=dict(item.get("ruleset", {})),
                        players=list(item.get("players", [])),
                        replay_events=list(item.get("replay_events", [])),
                    )
                )
            return records
        except (OSError, json.JSONDecodeError, ValueError, TypeError):
            return []

    def _save_all(self, records: list[CompletedMatchRecord]) -> None:
        self.history_path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp_name = tempfile.mkstemp(
            prefix=".ludo_history_",
            suffix=".tmp",
            dir=str(self.history_path.parent),
        )
        tmp_path = Path(tmp_name)
        try:
            payload = [r.to_dict() for r in records[: self.MAX_STORED_MATCHES]]
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                json.dump(payload, fh, indent=2)
            tmp_path.replace(self.history_path)
        finally:
            if tmp_path.exists():
                tmp_path.unlink(missing_ok=True)

    def record_completed_match(
        self,
        game: LudoGame,
        duration_seconds: float = 0.0,
    ) -> CompletedMatchRecord:
        """Create and persist a CompletedMatchRecord from a finished LudoGame."""
        if game.winner is None:
            raise ValueError("Cannot record an unfinished match.")
        winner_player = next(p for p in game.players if p.color == game.winner)
        existing = self.list_matches()
        max_num = 0
        for rec in existing:
            if rec.match_id.startswith("match-"):
                suffix = rec.match_id[6:]
                if suffix.isdigit():
                    max_num = max(max_num, int(suffix))
        match_id = f"match-{max(len(existing), max_num) + 1:04d}"
        total_caps = sum(p.captures_made for p in game.players)

        record = CompletedMatchRecord(
            match_id=match_id,
            completed_at=datetime.now(UTC).astimezone().isoformat(timespec="seconds"),
            winner_color=winner_player.color.value,
            winner_name=winner_player.name,
            winner_is_ai=winner_player.is_ai,
            total_turns=game.turn_counter,
            total_captures=total_caps,
            duration_seconds=round(max(0.0, float(duration_seconds)), 2),
            seed=game.seed,
            ruleset=game.ruleset.to_dict(),
            players=[
                {
                    "color": p.color.value,
                    "name": p.name,
                    "is_ai": p.is_ai,
                    "ai_difficulty": p.ai_difficulty.value,
                    "finished_count": p.finished_count,
                    "captures_made": p.captures_made,
                    "turns_taken": p.turns_taken,
                }
                for p in game.players
            ],
            replay_events=[e.to_dict() for e in game.event_log],
        )
        existing.insert(0, record)
        self._save_all(existing)
        return record

    def get_aggregate_stats(self) -> AggregateMatchStats:
        records = self.list_matches()
        if not records:
            return AggregateMatchStats(
                total_matches=0,
                human_wins=0,
                ai_wins=0,
                total_captures=0,
                avg_turns_per_match=0.0,
                fastest_win_turns=0,
            )
        h_wins = sum(1 for r in records if not r.winner_is_ai)
        a_wins = sum(1 for r in records if r.winner_is_ai)
        t_caps = sum(r.total_captures for r in records)
        turns = [r.total_turns for r in records if r.total_turns > 0]
        avg_t = round(sum(turns) / len(turns), 1) if turns else 0.0
        fast_t = min(turns) if turns else 0
        return AggregateMatchStats(
            total_matches=len(records),
            human_wins=h_wins,
            ai_wins=a_wins,
            total_captures=t_caps,
            avg_turns_per_match=avg_t,
            fastest_win_turns=fast_t,
        )

    def export_match_record(self, match_id: str, output_path: Path) -> Path:
        records = self.list_matches()
        target_rec = next((r for r in records if r.match_id == match_id), None)
        if target_rec is None:
            raise KeyError(f"Match ID not found: {match_id}")
        out = Path(output_path)
        out.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp_name = tempfile.mkstemp(
            prefix=".ludo_export_",
            suffix=".tmp",
            dir=str(out.parent),
        )
        tmp_path = Path(tmp_name)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                json.dump(target_rec.to_dict(), fh, indent=2)
            tmp_path.replace(out)
        finally:
            if tmp_path.exists():
                tmp_path.unlink(missing_ok=True)
        return out

    def clear_history(self) -> int:
        count = len(self.list_matches())
        if self.history_path.is_file():
            self.history_path.unlink(missing_ok=True)
        return count


def replay_match_from_record(record: CompletedMatchRecord) -> LudoGame:
    """Deterministically reconstruct and verify a finished LudoGame from its recorded events."""
    configs = [
        (
            PlayerColor(str(p["color"])),
            str(p["name"]),
            bool(p["is_ai"]),
            str(p.get("ai_difficulty", "standard")),
        )
        for p in record.players
    ]
    ruleset = LudoRuleset.from_dict(record.ruleset)
    game = LudoGame(player_configs=configs, seed=record.seed, ruleset=ruleset)

    for ev in record.replay_events:
        etype = str(ev.get("event_type", ""))
        dice_val = int(ev.get("dice_value", 0))
        if etype in ("roll", "forfeit", "no_moves"):
            game.roll_dice(forced_value=dice_val)
        elif etype in ("move", "win"):
            tid = ev.get("token_id")
            if tid is not None:
                game.move_token(int(tid))

    return game
