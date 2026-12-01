"""Pure logical model for Ludo (board, tokens, players, dice, rulesets, captures, replay events, victory).

Created and owned by Akshay Budarapu (https://github.com/Akshay-Budarapu).

Rules & Formal State Invariants:
- 52-square outer circular track; each player enters at their color's start square:
  Red=0, Green=13, Yellow=26, Blue=39.
- Token progress invariant (`-1 <= progress <= 56`):
    -1       -> In home yard (requires rolling a 6 to exit to progress 0)
    0..50    -> On the 52-square main track (relative steps from player's start square)
    51..55   -> On the player's private 5-square home column (immune from capture)
    56       -> Reached center home finish (exact roll required when ruleset.exact_home_roll=True)
- Safe squares on main track: {0, 8, 13, 21, 26, 34, 39, 47} (4 start squares + 4 star squares).
- Landing on an opponent token on a non-safe main-track square captures it (sends it to -1)
  and grants an extra turn.
- Rolling a 6 or bringing a token home also grants an extra turn; rolling three consecutive 6s
  (when ruleset.triple_six_forfeit=True) forfeits the turn immediately.
- Optional Variant (`ruleset.friendly_blockades`): By default False (casual mode: multiple friendly
  tokens may share a square without blocking opponents). When enabled (True), two or more tokens of
  the same color on a non-safe main-track square form a blockade that opponent tokens cannot land on
  or pass over.
"""

from __future__ import annotations

import random
from dataclasses import asdict, dataclass, field
from enum import StrEnum

SAVE_SCHEMA_VERSION = 2


class PlayerColor(StrEnum):
    RED = "Red"
    GREEN = "Green"
    YELLOW = "Yellow"
    BLUE = "Blue"


class GamePhase(StrEnum):
    """Explicit game state machine phase."""

    WAITING_FOR_ROLL = "waiting_for_roll"
    CHOOSING_TOKEN = "choosing_token"
    GAME_OVER = "game_over"


class AIDifficulty(StrEnum):
    """Supported heuristic AI difficulty tiers."""

    BEGINNER = "beginner"
    STANDARD = "standard"
    ADVANCED = "advanced"


COLOR_ACCESSIBILITY_SYMBOLS: dict[PlayerColor, str] = {
    PlayerColor.RED: "R▲",
    PlayerColor.GREEN: "G■",
    PlayerColor.YELLOW: "Y●",
    PlayerColor.BLUE: "B◆",
}

MAIN_TRACK_LENGTH = 52
HOME_COLUMN_START = 51
HOME_FINISH = 56
START_INDICES: dict[PlayerColor, int] = {
    PlayerColor.RED: 0,
    PlayerColor.GREEN: 13,
    PlayerColor.YELLOW: 26,
    PlayerColor.BLUE: 39,
}
SAFE_SQUARES: frozenset[int] = frozenset({0, 8, 13, 21, 26, 34, 39, 47})


@dataclass(frozen=True)
class LudoRuleset:
    """Configurable rule parameters for standard and tournament Ludo variants."""

    exact_home_roll: bool = True
    triple_six_forfeit: bool = True
    friendly_blockades: bool = False
    extra_turn_on_six: bool = True
    extra_turn_on_capture: bool = True
    extra_turn_on_home: bool = True

    def to_dict(self) -> dict[str, bool]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, object] | None) -> LudoRuleset:
        if not data or not isinstance(data, dict):
            return cls()
        return cls(
            exact_home_roll=bool(data.get("exact_home_roll", True)),
            triple_six_forfeit=bool(data.get("triple_six_forfeit", True)),
            friendly_blockades=bool(data.get("friendly_blockades", False)),
            extra_turn_on_six=bool(data.get("extra_turn_on_six", True)),
            extra_turn_on_capture=bool(data.get("extra_turn_on_capture", True)),
            extra_turn_on_home=bool(data.get("extra_turn_on_home", True)),
        )


@dataclass
class Token:
    """Represents one Ludo token belonging to a player."""

    token_id: int
    color: PlayerColor
    progress: int = -1  # -1 = yard, 0..50 = main track, 51..55 = home stretch, 56 = finished

    @property
    def is_in_yard(self) -> bool:
        return self.progress == -1

    @property
    def is_on_main_track(self) -> bool:
        return 0 <= self.progress < HOME_COLUMN_START

    @property
    def is_in_home_column(self) -> bool:
        return HOME_COLUMN_START <= self.progress < HOME_FINISH

    @property
    def is_finished(self) -> bool:
        return self.progress == HOME_FINISH


@dataclass
class Player:
    """Represents a human or AI Ludo player with four tokens and match statistics."""

    color: PlayerColor
    name: str
    is_ai: bool = False
    ai_difficulty: AIDifficulty = AIDifficulty.STANDARD
    tokens: list[Token] = field(default_factory=list)
    captures_made: int = 0
    turns_taken: int = 0

    def __post_init__(self) -> None:
        if isinstance(self.ai_difficulty, str):
            self.ai_difficulty = AIDifficulty(self.ai_difficulty.lower())
        if not self.tokens:
            self.tokens = [Token(token_id=i, color=self.color) for i in range(4)]

    @property
    def finished_count(self) -> int:
        return sum(1 for t in self.tokens if t.is_finished)

    @property
    def active_track_count(self) -> int:
        return sum(1 for t in self.tokens if t.is_on_main_track or t.is_in_home_column)

    @property
    def yard_count(self) -> int:
        return sum(1 for t in self.tokens if t.is_in_yard)

    @property
    def has_won(self) -> bool:
        return self.finished_count == 4

    @property
    def total_progress(self) -> int:
        """Total advancement across all 4 tokens (0..224)."""
        return sum(max(0, t.progress) for t in self.tokens)


class Dice:
    """Standard 6-sided die backed by an injectable random.Random instance."""

    def __init__(self, rng: random.Random | None = None) -> None:
        self._rng = rng or random.Random()
        self.last_value: int | None = None

    def roll(self) -> int:
        self.last_value = self._rng.randint(1, 6)
        return self.last_value


class LudoBoard:
    """Coordinate mapping between relative token progress and global board squares."""

    @staticmethod
    def global_track_index(color: PlayerColor, progress: int) -> int | None:
        """Map a token's relative progress (0..50) to global square (0..51), else None."""
        if 0 <= progress < HOME_COLUMN_START:
            return (START_INDICES[color] + progress) % MAIN_TRACK_LENGTH
        return None

    @staticmethod
    def is_safe_square(global_index: int | None) -> bool:
        return global_index is not None and global_index in SAFE_SQUARES


@dataclass(frozen=True)
class MoveResult:
    """Immutable outcome returned after executing a token move."""

    player_color: PlayerColor
    token_id: int
    dice_roll: int
    old_progress: int
    new_progress: int
    captured: list[tuple[PlayerColor, int]]
    reached_home: bool
    extra_turn: bool
    winner: PlayerColor | None


@dataclass(frozen=True)
class GameEvent:
    """Structured event log item supporting match history and deterministic replay."""

    turn_number: int
    event_type: str  # "roll", "move", "forfeit", "no_moves", "win"
    player_color: str
    player_name: str
    dice_value: int
    token_id: int | None = None
    old_progress: int | None = None
    new_progress: int | None = None
    captured_tokens: list[tuple[str, int]] = field(default_factory=list)
    summary: str = ""

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


PlayerConfigTuple = (
    tuple[PlayerColor, str, bool]
    | tuple[PlayerColor, str, bool, AIDifficulty | str]
)


def _normalize_player_config(
    cfg: PlayerConfigTuple,
) -> tuple[PlayerColor, str, bool, AIDifficulty]:
    if len(cfg) == 3:
        c, n, ai = cfg
        return (PlayerColor(c), str(n).strip() or c.value, bool(ai), AIDifficulty.STANDARD)
    if len(cfg) == 4:
        c, n, ai, diff = cfg
        d_enum = AIDifficulty(str(diff).lower()) if not isinstance(diff, AIDifficulty) else diff
        return (PlayerColor(c), str(n).strip() or c.value, bool(ai), d_enum)
    raise ValueError("Invalid player configuration tuple.")


class LudoGame:
    """Complete Ludo game state machine independent of any GUI."""

    def __init__(
        self,
        player_configs: list[PlayerConfigTuple] | None = None,
        rng: random.Random | None = None,
        seed: int | None = None,
        ruleset: LudoRuleset | None = None,
    ) -> None:
        if player_configs is None:
            player_configs = [
                (PlayerColor.RED, "Red (You)", False, AIDifficulty.STANDARD),
                (PlayerColor.YELLOW, "Yellow (AI)", True, AIDifficulty.STANDARD),
            ]
        if not (2 <= len(player_configs) <= 4):
            raise ValueError("Ludo requires between 2 and 4 players.")

        normalized = [_normalize_player_config(c) for c in player_configs]
        colors = [c[0] for c in normalized]
        if len(set(colors)) != len(colors):
            raise ValueError("Each player in a Ludo match must have a distinct PlayerColor.")

        self._initial_configs = normalized
        self.seed = seed
        self._external_rng = rng
        self.ruleset = ruleset or LudoRuleset()
        self.board = LudoBoard()
        self.dice = Dice(rng=rng or (random.Random(seed) if seed is not None else random.Random()))
        self.players: list[Player] = []
        self.current_player_index: int = 0
        self.current_roll: int | None = None
        self.consecutive_sixes: int = 0
        self.winner: PlayerColor | None = None
        self.turn_counter: int = 0
        self.event_log: list[GameEvent] = []
        self.reset()

    def reset(self) -> None:
        """Reset the game to initial state with all tokens in their yards."""
        if self._external_rng is not None:
            active_rng = self._external_rng
        elif self.seed is not None:
            active_rng = random.Random(self.seed)
        else:
            active_rng = random.Random()
        self.dice = Dice(rng=active_rng)
        self.players = [
            Player(color=c, name=n, is_ai=ai, ai_difficulty=diff)
            for c, n, ai, diff in self._initial_configs
        ]
        self.current_player_index = 0
        self.current_roll = None
        self.consecutive_sixes = 0
        self.winner = None
        self.turn_counter = 0
        self.event_log.clear()

    @property
    def phase(self) -> GamePhase:
        if self.winner is not None:
            return GamePhase.GAME_OVER
        if self.current_roll is not None:
            return GamePhase.CHOOSING_TOKEN
        return GamePhase.WAITING_FOR_ROLL

    @property
    def current_player(self) -> Player:
        return self.players[self.current_player_index]

    def validate_invariants(self) -> bool:
        """Verify all formal state invariants of the Ludo engine."""
        if not (2 <= len(self.players) <= 4):
            raise ValueError("Invalid player count.")
        seen_colors: set[PlayerColor] = set()
        for p in self.players:
            if p.color in seen_colors:
                raise ValueError(f"Duplicate player color: {p.color}")
            seen_colors.add(p.color)
            if len(p.tokens) != 4:
                raise ValueError(f"Player {p.color} must have exactly 4 tokens.")
            ids = [t.token_id for t in p.tokens]
            if ids != [0, 1, 2, 3]:
                raise ValueError(f"Player {p.color} token IDs must be [0, 1, 2, 3].")
            for t in p.tokens:
                if t.color != p.color:
                    raise ValueError("Token color mismatch.")
                if not (-1 <= t.progress <= HOME_FINISH):
                    raise ValueError(f"Token progress out of bounds: {t.progress}")

        if not (0 <= self.current_player_index < len(self.players)):
            raise ValueError("current_player_index out of bounds.")
        if self.current_roll is not None and not (1 <= self.current_roll <= 6):
            raise ValueError(f"Invalid current_roll: {self.current_roll}")
        if not (0 <= self.consecutive_sixes <= 2):
            raise ValueError(f"Invalid consecutive_sixes: {self.consecutive_sixes}")
        if self.winner is not None and self.current_roll is not None:
            raise ValueError("Finished match cannot have an active pending dice roll.")
        return True

    def _opponent_blockade_squares(self, mover_color: PlayerColor) -> set[int]:
        """Return global track squares currently blocked by >=2 tokens of any single opponent."""
        if not self.ruleset.friendly_blockades:
            return set()
        blocked: set[int] = set()
        for other in self.players:
            if other.color == mover_color:
                continue
            counts: dict[int, int] = {}
            for tok in other.tokens:
                g_idx = self.board.global_track_index(other.color, tok.progress)
                if g_idx is not None and not self.board.is_safe_square(g_idx):
                    counts[g_idx] = counts.get(g_idx, 0) + 1
            for sq, cnt in counts.items():
                if cnt >= 2:
                    blocked.add(sq)
        return blocked

    def explain_move_unavailable(self, token: Token, dice_value: int) -> str | None:
        """Return None if token can move with dice_value, or a clear human explanation of why not."""
        if not (1 <= dice_value <= 6):
            return "Dice value must be between 1 and 6."
        if token.is_finished:
            return f"Token #{token.token_id + 1} has already reached Home."
        if token.is_in_yard:
            if dice_value != 6:
                return f"Token #{token.token_id + 1} is in the yard and requires a 6 to exit."
            start_sq = START_INDICES[token.color]
            if start_sq in self._opponent_blockade_squares(token.color):
                return f"Token #{token.token_id + 1} start square is blocked by an opponent blockade."
            return None

        target_prog = token.progress + dice_value
        if self.ruleset.exact_home_roll and target_prog > HOME_FINISH:
            needed = HOME_FINISH - token.progress
            return f"Token #{token.token_id + 1} needs an exact {needed} to finish (rolled {dice_value})."

        if self.ruleset.friendly_blockades:
            blocked = self._opponent_blockade_squares(token.color)
            if blocked:
                clamped_target = min(HOME_FINISH, target_prog)
                for step_prog in range(token.progress + 1, clamped_target + 1):
                    g_sq = self.board.global_track_index(token.color, step_prog)
                    if g_sq is not None and g_sq in blocked:
                        return f"Token #{token.token_id + 1} path is blocked by an opponent double-token blockade."
        return None

    def can_move_token(self, token: Token, dice_value: int) -> bool:
        """Return True if the token can legally move given dice_value."""
        return self.explain_move_unavailable(token, dice_value) is None

    def get_legal_moves(
        self,
        player: Player | None = None,
        dice_value: int | None = None,
    ) -> list[int]:
        """Return list of token_ids that can legally move for player on dice_value."""
        target_player = player or self.current_player
        roll = self.current_roll if dice_value is None else dice_value
        if roll is None or self.winner is not None:
            return []
        return [t.token_id for t in target_player.tokens if self.can_move_token(t, roll)]

    def roll_dice(self, forced_value: int | None = None) -> tuple[int, list[int], bool]:
        """Roll the die for the current player.

        Returns:
            (dice_value, legal_token_ids, forfeited_by_triple_six)
        """
        if self.winner is not None:
            raise RuntimeError("Game is already over.")
        if self.current_roll is not None:
            raise RuntimeError("Dice already rolled for this turn; move a token first.")

        if forced_value is not None:
            if isinstance(forced_value, bool) or not isinstance(forced_value, int) or not (1 <= forced_value <= 6):
                raise ValueError("Dice value must be an integer between 1 and 6.")
            value = forced_value
            self.dice.last_value = value
        else:
            value = self.dice.roll()

        player = self.current_player
        self.turn_counter += 1
        player.turns_taken += 1

        if value == 6 and self.ruleset.triple_six_forfeit:
            self.consecutive_sixes += 1
            if self.consecutive_sixes >= 3:
                self.consecutive_sixes = 0
                self.current_roll = None
                self.event_log.append(
                    GameEvent(
                        turn_number=self.turn_counter,
                        event_type="forfeit",
                        player_color=player.color.value,
                        player_name=player.name,
                        dice_value=value,
                        summary=f"{player.name} rolled three consecutive 6s — turn forfeited.",
                    )
                )
                self._advance_turn()
                return value, [], True
        elif value != 6:
            self.consecutive_sixes = 0

        self.current_roll = value
        legal = self.get_legal_moves(player, value)
        if not legal:
            self.current_roll = None
            self.consecutive_sixes = 0
            self.event_log.append(
                GameEvent(
                    turn_number=self.turn_counter,
                    event_type="no_moves",
                    player_color=player.color.value,
                    player_name=player.name,
                    dice_value=value,
                    summary=f"{player.name} rolled {value} — no legal moves available.",
                )
            )
            self._advance_turn()
        else:
            self.event_log.append(
                GameEvent(
                    turn_number=self.turn_counter,
                    event_type="roll",
                    player_color=player.color.value,
                    player_name=player.name,
                    dice_value=value,
                    summary=f"{player.name} rolled {value} (legal tokens: {[tid + 1 for tid in legal]}).",
                )
            )
        return value, legal, False

    def move_token(self, token_id: int) -> MoveResult:
        """Execute a legal move for current_player's token_id without partial mutation on error."""
        if self.winner is not None:
            raise RuntimeError("Game is already over.")
        if self.current_roll is None:
            raise RuntimeError("Roll the dice before moving a token.")

        player = self.current_player
        if isinstance(token_id, bool) or not isinstance(token_id, int) or not (0 <= token_id < len(player.tokens)):
            raise ValueError(f"Invalid token_id: {token_id}")
        token = player.tokens[token_id]
        roll = self.current_roll

        reason = self.explain_move_unavailable(token, roll)
        if reason is not None:
            raise ValueError(f"Token {token_id} cannot legally move with roll {roll}: {reason}")

        old_progress = token.progress
        if token.is_in_yard:
            new_progress = 0
        else:
            raw_target = token.progress + roll
            new_progress = min(HOME_FINISH, raw_target)

        token.progress = new_progress

        captured: list[tuple[PlayerColor, int]] = []
        landing_global = self.board.global_track_index(player.color, new_progress)
        if landing_global is not None and not self.board.is_safe_square(landing_global):
            for other in self.players:
                if other.color == player.color:
                    continue
                for opp_token in other.tokens:
                    opp_global = self.board.global_track_index(other.color, opp_token.progress)
                    if opp_global == landing_global:
                        opp_token.progress = -1
                        captured.append((other.color, opp_token.token_id))
                        player.captures_made += 1

        reached_home = new_progress == HOME_FINISH
        if player.has_won:
            self.winner = player.color

        extra_turn = (self.winner is None) and (
            (roll == 6 and self.ruleset.extra_turn_on_six)
            or (bool(captured) and self.ruleset.extra_turn_on_capture)
            or (reached_home and self.ruleset.extra_turn_on_home)
        )
        self.current_roll = None

        cap_summary = (
            f", captured {', '.join(f'{c.value}#{tid + 1}' for c, tid in captured)}"
            if captured
            else ""
        )
        home_summary = " [REACHED HOME]" if reached_home else ""
        win_summary = f" — {player.name} WINS THE MATCH!" if self.winner is not None else ""
        self.event_log.append(
            GameEvent(
                turn_number=self.turn_counter,
                event_type="win" if self.winner is not None else "move",
                player_color=player.color.value,
                player_name=player.name,
                dice_value=roll,
                token_id=token_id,
                old_progress=old_progress,
                new_progress=new_progress,
                captured_tokens=[(c.value, tid) for c, tid in captured],
                summary=(
                    f"{player.name} moved Token #{token_id + 1} "
                    f"({old_progress} -> {new_progress}){cap_summary}{home_summary}{win_summary}"
                ),
            )
        )

        if not extra_turn and self.winner is None:
            self.consecutive_sixes = 0
            self._advance_turn()

        return MoveResult(
            player_color=player.color,
            token_id=token_id,
            dice_roll=roll,
            old_progress=old_progress,
            new_progress=new_progress,
            captured=captured,
            reached_home=reached_home,
            extra_turn=extra_turn,
            winner=self.winner,
        )

    def choose_ai_move(self, difficulty: AIDifficulty | str | None = None) -> int | None:
        """Select a legal move for the current player using the multi-tier heuristic AI policy."""
        from ludo_game.core.ai import choose_best_move

        diff = difficulty or self.current_player.ai_difficulty
        return choose_best_move(self, difficulty=diff)

    def _advance_turn(self) -> None:
        self.current_player_index = (self.current_player_index + 1) % len(self.players)

    def get_standings(self) -> list[Player]:
        """Return players ordered by live match standing (finished tokens, total progress, captures)."""
        return sorted(
            self.players,
            key=lambda p: (p.color == self.winner, p.finished_count, p.total_progress, p.captures_made),
            reverse=True,
        )


def serialize_game(game: LudoGame) -> dict[str, object]:
    """Serialize LudoGame logical state to a versioned JSON-compatible dictionary."""
    game.validate_invariants()
    return {
        "application": "ludo-game-python",
        "schema_version": SAVE_SCHEMA_VERSION,
        "seed": game.seed,
        "turn_counter": game.turn_counter,
        "current_player_index": game.current_player_index,
        "current_roll": game.current_roll,
        "consecutive_sixes": game.consecutive_sixes,
        "winner": game.winner.value if game.winner else None,
        "ruleset": game.ruleset.to_dict(),
        "players": [
            {
                "color": p.color.value,
                "name": p.name,
                "is_ai": p.is_ai,
                "ai_difficulty": p.ai_difficulty.value,
                "captures_made": p.captures_made,
                "turns_taken": p.turns_taken,
                "tokens": [t.progress for t in p.tokens],
            }
            for p in game.players
        ],
        "event_log": [e.to_dict() for e in game.event_log[-200:]],
    }


def deserialize_game(payload: dict[str, object], rng: random.Random | None = None) -> LudoGame:
    """Reconstruct and strictly validate a LudoGame instance from a v1 or v2 serialized dictionary."""
    if not isinstance(payload, dict):
        raise ValueError("Invalid saved Ludo state: root payload must be a JSON object.")

    if "schema_version" in payload:
        ver = payload["schema_version"]
        if isinstance(ver, bool) or not isinstance(ver, int) or ver not in (1, SAVE_SCHEMA_VERSION):
            raise ValueError(f"Unsupported save schema_version: {ver}")

    if "application" in payload and payload["application"] != "ludo-game-python":
        raise ValueError(f"Incompatible application tag: {payload['application']}")

    raw_players = payload.get("players")
    if not isinstance(raw_players, list) or not (2 <= len(raw_players) <= 4):
        raise ValueError("Invalid saved Ludo state: expected between 2 and 4 players.")

    configs: list[tuple[PlayerColor, str, bool, AIDifficulty]] = []
    token_lists: list[list[int]] = []
    stats_list: list[tuple[int, int]] = []
    seen_colors: set[PlayerColor] = set()

    for item in raw_players:
        if not isinstance(item, dict):
            raise ValueError("Invalid player entry in saved match.")
        if "color" not in item or "name" not in item or "is_ai" not in item or "tokens" not in item:
            raise ValueError("Player entry missing required fields (color, name, is_ai, tokens).")
        try:
            color = PlayerColor(str(item["color"]))
        except ValueError as exc:
            raise ValueError(f"Invalid PlayerColor: {item.get('color')}") from exc
        if color in seen_colors:
            raise ValueError(f"Duplicate PlayerColor in save file: {color.value}")
        seen_colors.add(color)

        name = str(item["name"]).strip()
        if not name or len(name) > 60:
            raise ValueError("Player name must be between 1 and 60 characters.")
        if not isinstance(item["is_ai"], bool):
            raise ValueError("Player 'is_ai' field must be a boolean.")
        is_ai = item["is_ai"]

        raw_diff = str(item.get("ai_difficulty", "standard")).lower()
        try:
            ai_diff = AIDifficulty(raw_diff)
        except ValueError as exc:
            raise ValueError(f"Invalid AI difficulty '{raw_diff}'.") from exc

        raw_tokens = item.get("tokens")
        if not isinstance(raw_tokens, list) or len(raw_tokens) != 4:
            raise ValueError(f"Player {color.value} must have an array of exactly 4 token progress integers.")
        tokens: list[int] = []
        for tp in raw_tokens:
            if isinstance(tp, bool) or not isinstance(tp, int) or not (-1 <= tp <= HOME_FINISH):
                raise ValueError(f"Invalid token progress '{tp}' for {color.value}.")
            tokens.append(tp)

        captures_made = int(item.get("captures_made", 0))
        turns_taken = int(item.get("turns_taken", 0))
        if captures_made < 0 or turns_taken < 0:
            raise ValueError("Player statistics cannot be negative.")

        configs.append((color, name, is_ai, ai_diff))
        token_lists.append(tokens)
        stats_list.append((captures_made, turns_taken))

    ruleset = LudoRuleset.from_dict(payload.get("ruleset"))  # type: ignore[arg-type]
    seed_raw = payload.get("seed")
    seed = int(seed_raw) if isinstance(seed_raw, int) and not isinstance(seed_raw, bool) else None

    game = LudoGame(player_configs=configs, rng=rng, seed=seed, ruleset=ruleset)
    detected_winners: list[PlayerColor] = []
    for player, progresses, (caps, turns) in zip(game.players, token_lists, stats_list, strict=True):
        for tok, prog in zip(player.tokens, progresses, strict=True):
            tok.progress = prog
        player.captures_made = caps
        player.turns_taken = turns
        if player.has_won:
            detected_winners.append(player.color)

    if len(detected_winners) > 1:
        raise ValueError("Impossible game state: multiple players have all 4 tokens finished.")

    raw_winner = payload.get("winner")
    if raw_winner is not None:
        win_color = PlayerColor(str(raw_winner))
        if win_color not in seen_colors:
            raise ValueError("Saved winner color is not one of the match players.")
        if detected_winners and detected_winners[0] != win_color:
            raise ValueError("Saved winner conflicts with token finish counts.")
        game.winner = win_color
    elif detected_winners:
        game.winner = detected_winners[0]

    raw_idx = payload.get("current_player_index", 0)
    if isinstance(raw_idx, bool) or not isinstance(raw_idx, int) or not (0 <= raw_idx < len(game.players)):
        raise ValueError("Saved current_player_index out of bounds.")
    game.current_player_index = raw_idx

    raw_sixes = payload.get("consecutive_sixes", 0)
    if isinstance(raw_sixes, bool) or not isinstance(raw_sixes, int) or not (0 <= raw_sixes <= 2):
        raise ValueError("Saved consecutive_sixes must be an integer between 0 and 2.")
    game.consecutive_sixes = raw_sixes

    roll = payload.get("current_roll")
    if roll is not None:
        if isinstance(roll, bool) or not isinstance(roll, int) or not (1 <= roll <= 6):
            raise ValueError("Saved current_roll must be an integer 1..6 or None.")
        if game.winner is not None:
            raise ValueError("Completed match cannot have a pending current_roll.")
        game.current_roll = roll
        game.dice.last_value = roll
        if not game.get_legal_moves(game.current_player, roll):
            raise ValueError("Impossible saved state: pending current_roll has zero legal moves.")

    raw_turn_counter = payload.get("turn_counter", 0)
    if isinstance(raw_turn_counter, int) and not isinstance(raw_turn_counter, bool) and raw_turn_counter >= 0:
        game.turn_counter = raw_turn_counter

    raw_events = payload.get("event_log")
    if isinstance(raw_events, list):
        restored_events: list[GameEvent] = []
        for ev in raw_events:
            if not isinstance(ev, dict):
                continue
            try:
                raw_caps = ev.get("captured_tokens", [])
                caps = [
                    (str(c), int(tid))
                    for c, tid in raw_caps
                    if isinstance(c, str)
                ] if isinstance(raw_caps, list) else []
                restored_events.append(
                    GameEvent(
                        turn_number=int(ev.get("turn_number", 0)),
                        event_type=str(ev.get("event_type", "move")),
                        player_color=str(ev.get("player_color", "")),
                        player_name=str(ev.get("player_name", "")),
                        dice_value=int(ev.get("dice_value", 0)),
                        token_id=int(ev["token_id"]) if ev.get("token_id") is not None else None,
                        old_progress=int(ev["old_progress"]) if ev.get("old_progress") is not None else None,
                        new_progress=int(ev["new_progress"]) if ev.get("new_progress") is not None else None,
                        captured_tokens=caps,
                        summary=str(ev.get("summary", "")),
                    )
                )
            except (TypeError, ValueError):
                continue
        game.event_log = restored_events

    game.validate_invariants()
    return game
