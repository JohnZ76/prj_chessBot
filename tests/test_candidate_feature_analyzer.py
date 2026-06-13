import chess
import pytest

from app.services.candidate_feature_analyzer import CandidateFeatureAnalyzer
from app.services.stockfish_engine import CandidateMove


def test_candidate_feature_analyzer_reports_capture_and_check_features() -> None:
    board = chess.Board()
    for move_text in ("e2e4", "f7f5", "d1h5", "g7g6"):
        board.push(chess.Move.from_uci(move_text))

    move = chess.Move.from_uci("h5g6")
    candidate = CandidateMove(
        rank=1,
        move=move,
        san=board.san(move),
        score_cp=20,
        mate_in=None,
        pv=(move,),
    )

    report = CandidateFeatureAnalyzer().analyze(board, candidate)

    assert report.move == "h5g6"
    assert report.features["capture_when_available"].candidate_value == 1.0
    assert report.features["checking_move"].candidate_value == 1.0
    assert report.features["king_attack"].candidate_value > 0
    assert report.features["piece_activity"].confidence == 1.0


def test_candidate_feature_analyzer_reports_opening_and_center_control() -> None:
    board = chess.Board()
    move = chess.Move.from_uci("e2e4")
    candidate = CandidateMove(
        rank=1,
        move=move,
        san=board.san(move),
        score_cp=10,
        mate_in=None,
        pv=(move,),
    )

    report = CandidateFeatureAnalyzer().analyze(board, candidate)

    assert report.features["opening_first_move"].confidence == 1.0
    assert report.features["center_control"].candidate_value > 0
    assert report.features["castling"].confidence == 0.0


def test_candidate_feature_analyzer_rejects_illegal_candidate() -> None:
    board = chess.Board()
    move = chess.Move.from_uci("e2e5")
    candidate = CandidateMove(
        rank=1,
        move=move,
        san="e5",
        score_cp=None,
        mate_in=None,
        pv=(move,),
    )

    with pytest.raises(ValueError, match="Illegal candidate move"):
        CandidateFeatureAnalyzer().analyze(board, candidate)
