from dataclasses import dataclass
from random import Random
from typing import Literal

import chess

from app.services.stockfish_engine import CandidateMove
from app.services.style_analyzer import SideStyleProfile, StyleProfile
from app.services.candidate_feature_analyzer import CandidateFeatureAnalyzer
from app.services.style_features import StyleFeatureProfile
from app.services.style_profile_v2 import StyleProfileV2
from app.services.style_scorer import StyleScoreReport, StyleScorer

StyleSide = Literal["auto", "white", "black"]


@dataclass(frozen=True)
class StyleWeights:
    engine: float = 0.65
    style: float = 0.30
    randomness: float = 0.05

    def normalized(self) -> "StyleWeights":
        total = self.engine + self.style + self.randomness
        if total <= 0:
            return StyleWeights()
        return StyleWeights(
            engine=self.engine / total,
            style=self.style / total,
            randomness=self.randomness / total,
        )


@dataclass(frozen=True)
class ScoredStyleMove:
    candidate: CandidateMove
    style_side: str
    engine_score: float
    style_score: float
    random_score: float
    final_score: float
    style_report: StyleScoreReport | None = None


def choose_style_move(
    board: chess.Board,
    candidates: tuple[CandidateMove, ...],
    profile: StyleProfile | StyleProfileV2,
    *,
    weights: StyleWeights = StyleWeights(),
    style_side: StyleSide = "auto",
    random_seed: int | None = None,
) -> ScoredStyleMove:
    scored = score_style_moves(
        board,
        candidates,
        profile,
        weights=weights,
        style_side=style_side,
        random_seed=random_seed,
    )
    if not scored:
        raise ValueError("At least one candidate move is required.")
    return scored[0]


def score_style_moves(
    board: chess.Board,
    candidates: tuple[CandidateMove, ...],
    profile: StyleProfile | StyleProfileV2,
    *,
    weights: StyleWeights = StyleWeights(),
    style_side: StyleSide = "auto",
    random_seed: int | None = None,
    style_only: bool = False,
) -> tuple[ScoredStyleMove, ...]:
    if not candidates:
        return ()

    style_profile = _as_style_profile(profile)
    normalized_weights = StyleWeights(0, 1, 0) if style_only else weights.normalized()
    rng = Random(random_seed)
    if not style_only:
        candidates = _tactically_safe_candidates(candidates)
    engine_scores = _engine_scores(candidates)
    side = _resolve_style_side(board, style_side)
    side_profile = _with_feature_profile(style_profile.by_side[side])
    feature_analyzer = CandidateFeatureAnalyzer()
    style_scorer = StyleScorer()

    scored: list[ScoredStyleMove] = []
    for index, candidate in enumerate(candidates):
        feature_report = feature_analyzer.analyze(board, candidate)
        style_report = style_scorer.score(side_profile, feature_report)
        style_score = style_report.style_score
        random_score = 0.0 if style_only else rng.random()
        scored.append(
            ScoredStyleMove(
                candidate=candidate,
                style_side=side,
                engine_score=engine_scores[index],
                style_score=style_score,
                random_score=random_score,
                final_score=(
                    normalized_weights.engine * engine_scores[index]
                    + normalized_weights.style * style_score
                    + normalized_weights.randomness * random_score
                ),
                style_report=style_report,
            )
        )

    if style_only:
        # Stable ties keep first-sampled order, never promote by engine score.
        return tuple(sorted(scored, key=lambda item: item.style_score, reverse=True))

    return tuple(
        sorted(
            scored,
            key=lambda item: (
                item.final_score,
                item.engine_score,
                -item.candidate.rank,
            ),
            reverse=True,
        )
    )


def _resolve_style_side(board: chess.Board, style_side: StyleSide) -> str:
    if style_side == "auto":
        return "white" if board.turn == chess.WHITE else "black"
    return style_side


def _as_style_profile(profile: StyleProfile | StyleProfileV2) -> StyleProfile:
    if isinstance(profile, StyleProfileV2):
        return profile.combined_profile
    return profile


def _engine_scores(candidates: tuple[CandidateMove, ...]) -> tuple[float, ...]:
    values = tuple(_engine_value(candidate) for candidate in candidates)
    highest = max(values)
    return tuple(max(0.0, 1.0 - (highest - value) / 200) for value in values)


def _tactically_safe_candidates(candidates: tuple[CandidateMove, ...]) -> tuple[CandidateMove, ...]:
    winning_mates = tuple(candidate for candidate in candidates if _is_winning_mate(candidate))
    if winning_mates:
        return winning_mates

    mate_avoiders = tuple(candidate for candidate in candidates if not _is_losing_mate(candidate))
    if mate_avoiders:
        return mate_avoiders

    return candidates


def _is_winning_mate(candidate: CandidateMove) -> bool:
    return candidate.mate_in is not None and candidate.mate_in > 0


def _is_losing_mate(candidate: CandidateMove) -> bool:
    return candidate.mate_in is not None and candidate.mate_in < 0


def _engine_value(candidate: CandidateMove) -> int:
    if candidate.mate_in is not None:
        if candidate.mate_in > 0:
            return 100_000 - abs(candidate.mate_in)
        return -100_000 + abs(candidate.mate_in)
    if candidate.score_cp is None:
        return 0
    return candidate.score_cp


def _style_score(
    board: chess.Board,
    candidate: CandidateMove,
    profile: SideStyleProfile,
) -> float:
    scores = [
        _opening_score(board, candidate, profile),
        _capture_score(board, candidate, profile),
        _queen_trade_score(board, candidate, profile),
        _castling_score(board, candidate, profile),
    ]
    return sum(scores) / len(scores)


def _with_feature_profile(profile: SideStyleProfile) -> SideStyleProfile:
    if profile.features:
        return profile

    return SideStyleProfile(
        games=profile.games,
        opening=profile.opening,
        castling=profile.castling,
        tendencies=profile.tendencies,
        features=_legacy_feature_profile(profile),
    )


def _legacy_feature_profile(
    profile: SideStyleProfile,
) -> dict[str, StyleFeatureProfile]:
    played = profile.tendencies.played_moves
    games = profile.games
    castle_total = profile.castling.kingside + profile.castling.queenside
    opening_samples = sum(profile.opening.first_moves.values())

    return {
        "opening_first_move": StyleFeatureProfile(
            profile_value=1.0 if opening_samples else 0.0,
            weight=0.35,
            confidence=_sample_confidence(opening_samples, games),
            samples=opening_samples,
        ),
        "capture_when_available": StyleFeatureProfile(
            profile_value=profile.tendencies.capture_when_available_rate,
            weight=0.8,
            confidence=_sample_confidence(profile.tendencies.capture_opportunities, played),
            samples=profile.tendencies.capture_opportunities,
        ),
        "queen_trade": StyleFeatureProfile(
            profile_value=profile.tendencies.queen_trade_rate,
            weight=0.7,
            confidence=_sample_confidence(profile.tendencies.queen_trades, played),
            samples=profile.tendencies.queen_trades,
        ),
        "castling": StyleFeatureProfile(
            profile_value=castle_total / games if games else 0.0,
            weight=0.45,
            confidence=_sample_confidence(games, games),
            samples=games,
        ),
    }


def _sample_confidence(samples: int, total: int) -> float:
    if total == 0:
        return 0.0
    return max(0.0, min(1.0, samples / min(total, 20)))


def _opening_score(
    board: chess.Board,
    candidate: CandidateMove,
    profile: SideStyleProfile,
) -> float:
    ply = (board.fullmove_number - 1) * 2 + (0 if board.turn == chess.WHITE else 1)
    if ply not in (0, 1) or not profile.opening.first_moves:
        return 0.5

    total = sum(profile.opening.first_moves.values())
    return profile.opening.first_moves.get(candidate.san, 0) / total


def _capture_score(
    board: chess.Board,
    candidate: CandidateMove,
    profile: SideStyleProfile,
) -> float:
    if not any(board.is_capture(move) for move in board.legal_moves):
        return 0.5

    actual = 1.0 if board.is_capture(candidate.move) else 0.0
    expected = profile.tendencies.capture_when_available_rate
    return 1.0 - abs(actual - expected)


def _queen_trade_score(
    board: chess.Board,
    candidate: CandidateMove,
    profile: SideStyleProfile,
) -> float:
    actual = 1.0 if _is_queen_trade(board, candidate.move) else 0.0
    expected = profile.tendencies.queen_trade_rate
    return 1.0 - abs(actual - expected)


def _castling_score(
    board: chess.Board,
    candidate: CandidateMove,
    profile: SideStyleProfile,
) -> float:
    if not any(board.is_castling(move) for move in board.legal_moves):
        return 0.5

    if not board.is_castling(candidate.move):
        castle_rate = _castle_rate(profile)
        return 1.0 - castle_rate

    castle_total = profile.castling.kingside + profile.castling.queenside
    if castle_total == 0:
        return 0.0

    to_file = chess.square_file(candidate.move.to_square)
    if to_file == 6:
        direction_score = profile.castling.kingside / castle_total
    elif to_file == 2:
        direction_score = profile.castling.queenside / castle_total
    else:
        direction_score = 0.5

    timing_score = _castle_timing_score(board, profile)
    return (direction_score + timing_score) / 2


def _castle_rate(profile: SideStyleProfile) -> float:
    if profile.games == 0:
        return 0.0
    return (profile.castling.kingside + profile.castling.queenside) / profile.games


def _castle_timing_score(board: chess.Board, profile: SideStyleProfile) -> float:
    if profile.castling.average_castle_ply <= 0:
        return 0.5

    ply = (board.fullmove_number - 1) * 2 + (0 if board.turn == chess.WHITE else 1) + 1
    distance = abs(ply - profile.castling.average_castle_ply)
    return max(0.0, 1.0 - distance / 12)


def _is_queen_trade(board: chess.Board, move: chess.Move) -> bool:
    captured_piece = board.piece_at(move.to_square)
    moving_piece = board.piece_at(move.from_square)
    return (
        captured_piece is not None
        and captured_piece.piece_type == chess.QUEEN
        and moving_piece is not None
        and moving_piece.piece_type == chess.QUEEN
    )
