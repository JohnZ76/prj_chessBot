import chess

from app.services.stockfish_engine import CandidateMove
from app.services.style_analyzer import (
    CastlingProfile,
    MoveTendencyProfile,
    OpeningProfile,
    SideStyleProfile,
    StyleProfile,
)
from app.services.style_selector import StyleWeights, score_style_moves


def test_score_style_moves_can_prefer_similar_opening_over_small_engine_edge() -> None:
    board = chess.Board()
    candidates = (
        CandidateMove(
            rank=1,
            move=chess.Move.from_uci("d2d4"),
            san="d4",
            score_cp=30,
            mate_in=None,
            pv=(chess.Move.from_uci("d2d4"),),
        ),
        CandidateMove(
            rank=2,
            move=chess.Move.from_uci("e2e4"),
            san="e4",
            score_cp=20,
            mate_in=None,
            pv=(chess.Move.from_uci("e2e4"),),
        ),
    )

    scored = score_style_moves(
        board,
        candidates,
        _style_profile(first_moves={"e4": 8, "d4": 2}),
        weights=StyleWeights(engine=0.25, style=0.75, randomness=0),
        random_seed=1,
    )

    assert scored[0].candidate.move == chess.Move.from_uci("e2e4")
    assert scored[0].style_score > scored[1].style_score
    assert scored[0].style_report is not None
    assert scored[0].style_report.feature_scores


def test_score_style_moves_is_reproducible_with_seed() -> None:
    board = chess.Board()
    candidates = (
        CandidateMove(
            rank=1,
            move=chess.Move.from_uci("e2e4"),
            san="e4",
            score_cp=10,
            mate_in=None,
            pv=(chess.Move.from_uci("e2e4"),),
        ),
        CandidateMove(
            rank=2,
            move=chess.Move.from_uci("d2d4"),
            san="d4",
            score_cp=10,
            mate_in=None,
            pv=(chess.Move.from_uci("d2d4"),),
        ),
    )
    profile = _style_profile(first_moves={"e4": 1, "d4": 1})

    first = score_style_moves(board, candidates, profile, random_seed=7)
    second = score_style_moves(board, candidates, profile, random_seed=7)

    assert [move.final_score for move in first] == [move.final_score for move in second]


def test_score_style_moves_can_force_white_profile_for_black_to_move() -> None:
    board = chess.Board()
    board.push(chess.Move.from_uci("g1f3"))
    candidates = (
        CandidateMove(
            rank=1,
            move=chess.Move.from_uci("e7e5"),
            san="e5",
            score_cp=10,
            mate_in=None,
            pv=(chess.Move.from_uci("e7e5"),),
        ),
        CandidateMove(
            rank=2,
            move=chess.Move.from_uci("c7c5"),
            san="c5",
            score_cp=10,
            mate_in=None,
            pv=(chess.Move.from_uci("c7c5"),),
        ),
    )
    profile = StyleProfile(
        games=2,
        positions=4,
        by_side={
            "white": _side_profile({"c5": 1}),
            "black": _side_profile({"e5": 1}),
        },
    )

    auto = score_style_moves(
        board,
        candidates,
        profile,
        weights=StyleWeights(engine=0, style=1, randomness=0),
        style_side="auto",
    )
    forced_white = score_style_moves(
        board,
        candidates,
        profile,
        weights=StyleWeights(engine=0, style=1, randomness=0),
        style_side="white",
    )

    assert auto[0].candidate.move == chess.Move.from_uci("e7e5")
    assert auto[0].style_side == "black"
    assert forced_white[0].candidate.move == chess.Move.from_uci("c7c5")
    assert forced_white[0].style_side == "white"


def test_score_style_moves_does_not_abandon_winning_mate() -> None:
    board = chess.Board()
    candidates = (
        CandidateMove(
            rank=1,
            move=chess.Move.from_uci("d2d4"),
            san="d4",
            score_cp=None,
            mate_in=2,
            pv=(chess.Move.from_uci("d2d4"),),
        ),
        CandidateMove(
            rank=2,
            move=chess.Move.from_uci("e2e4"),
            san="e4",
            score_cp=900,
            mate_in=None,
            pv=(chess.Move.from_uci("e2e4"),),
        ),
    )

    scored = score_style_moves(
        board,
        candidates,
        _style_profile(first_moves={"e4": 10}),
        weights=StyleWeights(engine=0, style=1, randomness=0),
    )

    assert [item.candidate.move for item in scored] == [chess.Move.from_uci("d2d4")]


def test_score_style_moves_avoids_losing_mate_when_possible() -> None:
    board = chess.Board()
    candidates = (
        CandidateMove(
            rank=1,
            move=chess.Move.from_uci("d2d4"),
            san="d4",
            score_cp=None,
            mate_in=-2,
            pv=(chess.Move.from_uci("d2d4"),),
        ),
        CandidateMove(
            rank=2,
            move=chess.Move.from_uci("e2e4"),
            san="e4",
            score_cp=-500,
            mate_in=None,
            pv=(chess.Move.from_uci("e2e4"),),
        ),
    )

    scored = score_style_moves(
        board,
        candidates,
        _style_profile(first_moves={"d4": 10}),
        weights=StyleWeights(engine=0, style=1, randomness=0),
    )

    assert [item.candidate.move for item in scored] == [chess.Move.from_uci("e2e4")]


def _style_profile(first_moves: dict[str, int]) -> StyleProfile:
    side = _side_profile(first_moves)
    return StyleProfile(
        games=10,
        positions=40,
        by_side={"white": side, "black": side},
    )


def _side_profile(first_moves: dict[str, int]) -> SideStyleProfile:
    side = SideStyleProfile(
        games=10,
        opening=OpeningProfile(first_moves=first_moves, lines={}),
        castling=CastlingProfile(kingside=5, queenside=0, uncastled=5, average_castle_ply=8),
        tendencies=MoveTendencyProfile(
            played_moves=20,
            captures=6,
            capture_opportunities=10,
            captures_when_available=6,
            queen_trades=1,
        ),
    )
    return side
