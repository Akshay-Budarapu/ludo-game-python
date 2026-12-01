"""Deterministic multi-tier heuristic AI policy and move hint evaluator for Ludo Royale.

Created and owned by Akshay Budarapu (https://github.com/Akshay-Budarapu).

Heuristic Scoring Model (transparent, bounded O(P * T) evaluation per candidate move):
- Beginner (`AIDifficulty.BEGINNER`):
  Prioritizes immediate home finish (+800), leaving the yard (+350), and basic forward progress.
  Does not evaluate opponent threat zones behind or ahead of the landing square.
- Standard (`AIDifficulty.STANDARD`):
  Adds opponent capture priority (+680), safe-square landing bonus (+200), home-column entry (+240),
  and penalty for leaving a safe square without capturing (-75).
- Advanced (`AIDifficulty.ADVANCED`):
  Adds full threat-exposure analysis: computes the danger of being captured within 1..6 steps by
  trailing opponents before moving (escaping danger bonus +280) vs. after moving onto an exposed
  non-safe square (exposure penalty up to -340, scaled by token progress at risk), plus friendly
  blockade formation bonus when blockades are enabled.
"""

from __future__ import annotations

from dataclasses import dataclass

from ludo_game.core.engine import (
    HOME_COLUMN_START,
    HOME_FINISH,
    MAIN_TRACK_LENGTH,
    AIDifficulty,
    LudoBoard,
    LudoGame,
    Player,
    PlayerColor,
    Token,
)


@dataclass(frozen=True)
class MoveEvaluation:
    """Detailed tactical score and explanation for one candidate token move."""

    token_id: int
    score: float
    headline_reason: str
    captures_opponent: bool
    reaches_home: bool
    exits_yard: bool
    lands_on_safe: bool
    threat_delta: int


def _count_incoming_threats(
    game: LudoGame,
    player_color: PlayerColor,
    global_square: int | None,
) -> int:
    """Count how many opponent tokens lie 1..6 squares behind `global_square` on the main track."""
    if global_square is None or LudoBoard.is_safe_square(global_square):
        return 0
    threats = 0
    for other in game.players:
        if other.color == player_color:
            continue
        for opp_tok in other.tokens:
            opp_sq = LudoBoard.global_track_index(other.color, opp_tok.progress)
            if opp_sq is not None:
                dist = (global_square - opp_sq) % MAIN_TRACK_LENGTH
                if 1 <= dist <= 6:
                    threats += 1
        # If opponent still has tokens in yard and their start square is 0..6 behind global_square
        if any(t.is_in_yard for t in other.tokens):
            from ludo_game.core.engine import START_INDICES

            if START_INDICES[other.color] == global_square:
                threats += 1
    return threats


def _count_capturable_at_square(
    game: LudoGame,
    player_color: PlayerColor,
    global_square: int | None,
) -> int:
    if global_square is None or LudoBoard.is_safe_square(global_square):
        return 0
    victim_count = 0
    for other in game.players:
        if other.color == player_color:
            continue
        for opp_tok in other.tokens:
            if LudoBoard.global_track_index(other.color, opp_tok.progress) == global_square:
                victim_count += 1
    return victim_count


def evaluate_token_move(
    game: LudoGame,
    player: Player,
    token: Token,
    roll: int,
    difficulty: AIDifficulty = AIDifficulty.STANDARD,
) -> MoveEvaluation:
    """Compute a deterministic heuristic score and human-readable rationale for moving `token`."""
    target_progress = 0 if token.is_in_yard else min(HOME_FINISH, token.progress + roll)
    current_global = LudoBoard.global_track_index(player.color, token.progress)
    landing_global = LudoBoard.global_track_index(player.color, target_progress)

    reaches_home = target_progress == HOME_FINISH
    exits_yard = token.is_in_yard
    lands_on_safe = LudoBoard.is_safe_square(landing_global) or (
        HOME_COLUMN_START <= target_progress < HOME_FINISH
    )
    victims = _count_capturable_at_square(game, player.color, landing_global)
    captures_opponent = victims > 0

    score = 0.0
    reasons: list[str] = []

    # 1. Immediate win or home finish
    if reaches_home:
        is_winning_move = player.finished_count == 3
        score += 2000.0 if is_winning_move else 1000.0
        reasons.append("Wins the match immediately" if is_winning_move else "Brings token home (+extra turn)")

    # 2. Capturing opponent token(s)
    if captures_opponent and difficulty != AIDifficulty.BEGINNER:
        score += 680.0 * victims
        reasons.append(f"Captures {victims} opponent token(s) (+extra turn)")
    elif captures_opponent:
        score += 320.0 * victims
        reasons.append("Captures opponent token")

    # 3. Exiting yard on a 6
    if exits_yard:
        score += 450.0
        reasons.append("Deploys token from yard onto start square")
    else:
        score += target_progress * 4.0

    # 4. Safe squares and home column entry
    if difficulty != AIDifficulty.BEGINNER:
        if target_progress >= HOME_COLUMN_START and token.progress < HOME_COLUMN_START:
            score += 260.0
            reasons.append("Enters protected home stretch")
        elif LudoBoard.is_safe_square(landing_global):
            score += 190.0
            reasons.append("Lands on star safe square")

        if LudoBoard.is_safe_square(current_global) and not lands_on_safe and not captures_opponent:
            score -= 75.0

    # 5. Advanced tactical threat exposure & escape analysis
    threats_before = _count_incoming_threats(game, player.color, current_global)
    threats_after = _count_incoming_threats(game, player.color, landing_global)
    threat_delta = threats_before - threats_after

    if difficulty == AIDifficulty.ADVANCED:
        if threats_before > 0 and not token.is_in_yard:
            # Escaping an active threat is more valuable the further along the token is
            escape_bonus = threats_before * (90.0 + token.progress * 2.5)
            score += escape_bonus
            if threats_after == 0:
                reasons.append(f"Escapes {threats_before} trailing opponent threat(s)")

        if threats_after > 0 and not lands_on_safe:
            risk_penalty = threats_after * (80.0 + target_progress * 2.8)
            score -= risk_penalty

        if game.ruleset.friendly_blockades and landing_global is not None:
            friendly_on_target = sum(
                1
                for t in player.tokens
                if t.token_id != token.token_id
                and LudoBoard.global_track_index(player.color, t.progress) == landing_global
            )
            if friendly_on_target >= 1:
                score += 85.0
                reasons.append("Forms friendly blockade")

    # Small deterministic tie-breaker by token_id so ties never behave non-deterministically
    score -= token.token_id * 0.01

    if not reasons:
        reasons.append(f"Advances Token #{token.token_id + 1} to step {target_progress}/56")

    return MoveEvaluation(
        token_id=token.token_id,
        score=round(score, 2),
        headline_reason="; ".join(reasons),
        captures_opponent=captures_opponent,
        reaches_home=reaches_home,
        exits_yard=exits_yard,
        lands_on_safe=lands_on_safe,
        threat_delta=threat_delta,
    )


def rank_legal_moves(
    game: LudoGame,
    difficulty: AIDifficulty | str = AIDifficulty.STANDARD,
) -> list[MoveEvaluation]:
    """Return all legal moves for `game.current_player` sorted best-first."""
    legal_ids = game.get_legal_moves()
    if not legal_ids or game.current_roll is None:
        return []
    diff_enum = (
        AIDifficulty(str(difficulty).lower())
        if not isinstance(difficulty, AIDifficulty)
        else difficulty
    )
    player = game.current_player
    roll = game.current_roll
    evaluations = [
        evaluate_token_move(game, player, player.tokens[tid], roll, difficulty=diff_enum)
        for tid in legal_ids
    ]
    evaluations.sort(key=lambda ev: (-ev.score, ev.token_id))
    return evaluations


def choose_best_move(
    game: LudoGame,
    difficulty: AIDifficulty | str = AIDifficulty.STANDARD,
) -> int | None:
    """Return the highest-scoring legal token_id for the current player, or None if no moves exist."""
    ranked = rank_legal_moves(game, difficulty=difficulty)
    if not ranked:
        return None
    return ranked[0].token_id


def get_move_hint(game: LudoGame) -> MoveEvaluation | None:
    """Return an Advanced tactical hint for a human player choosing among legal tokens."""
    ranked = rank_legal_moves(game, difficulty=AIDifficulty.ADVANCED)
    return ranked[0] if ranked else None
