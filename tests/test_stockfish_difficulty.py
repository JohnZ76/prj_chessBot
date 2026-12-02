from pathlib import Path
from unittest.mock import MagicMock, patch

import chess
import chess.engine
import pytest

from app.services.stockfish_engine import StockfishEngine, StockfishUnavailableError


def info(uci, cp=0, rank=1, mate=None):
    return {
        "pv": [chess.Move.from_uci(uci)], "multipv": rank,
        "score": chess.engine.PovScore(
            chess.engine.Cp(cp) if mate is None else chess.engine.Mate(mate), chess.WHITE
        ),
    }


def run_candidates(infos, anchor="d2d4", fallback=None, board=None):
    engine = MagicMock()
    engine.play.return_value.move = chess.Move.from_uci(anchor) if anchor else None
    engine.analyse.side_effect = [infos, fallback]
    with patch.object(StockfishEngine, "is_available", return_value=True), patch(
        "chess.engine.SimpleEngine.popen_uci"
    ) as start:
        start.return_value.__enter__.return_value = engine
        candidates = StockfishEngine(Path("stockfish")).style_candidates(
            board or chess.Board(), time_limit=0.2, depth=12, count=5, skill_level=10
        )
    assert start.call_count == 1
    return candidates, engine


def test_difficulty_excludes_stronger_and_excessively_weaker_moves():
    candidates, engine = run_candidates([
        info("e2e4", 100), info("d2d4", 0, 2),
        info("g1f3", -20, 3), info("b1c3", -21, 4),
    ])
    assert [c.move.uci() for c in candidates] == ["d2d4", "g1f3"]
    assert engine.configure.call_args_list[0].args[0]["Skill Level"] == 10
    assert engine.configure.call_args_list[1].args[0]["Skill Level"] == 20
    assert engine.play.call_args.args[1].time == pytest.approx(0.08)
    assert engine.analyse.call_count == 1


def test_missing_anchor_is_preserved_instead_of_top_candidate():
    candidates, engine = run_candidates(
        [info("e2e4", 100)], fallback=info("d2d4", -100)
    )
    assert [c.move.uci() for c in candidates] == ["d2d4"]
    assert engine.analyse.call_args.kwargs["root_moves"] == [chess.Move.from_uci("d2d4")]
    total = engine.play.call_args.args[1].time + sum(
        call.args[1].time for call in engine.analyse.call_args_list
    )
    assert total == pytest.approx(0.2)


@pytest.mark.parametrize("mate", [-3, 2])
def test_mate_anchor_is_not_overridden(mate):
    candidates, _ = run_candidates([info("e2e4", 100), info("d2d4", mate=mate)])
    assert len(candidates) == 1
    assert candidates[0].mate_in == mate


def test_unknown_anchor_score_preserves_original_move():
    unknown = info("d2d4")
    del unknown["score"]
    candidates, _ = run_candidates([info("e2e4", 100), unknown])
    assert [c.move.uci() for c in candidates] == ["d2d4"]


def test_scores_use_bot_perspective_for_black():
    board = chess.Board()
    board.push_uci("e2e4")
    candidates, _ = run_candidates(
        [info("e7e5", -100), info("d7d5", 0), info("g8f6", 15)],
        anchor="d7d5", board=board,
    )
    assert [c.move.uci() for c in candidates] == ["d7d5", "g8f6"]


def test_missing_play_move_is_an_error_not_full_strength_fallback():
    with pytest.raises(StockfishUnavailableError):
        run_candidates([], anchor=None)


@pytest.mark.parametrize("level", [0, 5, 10, 12, 15, 20, None])
def test_api_final_scoring_cannot_undo_difficulty(level):
    from fastapi.testclient import TestClient
    from app.main import app

    engine = MagicMock()
    engine.play.return_value.move = chess.Move.from_uci("d2d4")
    engine.analyse.return_value = [info("e2e4", 100), info("d2d4", 0, 2)]
    data = {
        "pgn_text": '[Result "*"]\n\n1. e4 e5 *',
        "fen": "startpos", "engine_weight": "1", "style_weight": "0",
        "random_weight": "0",
    }
    if level is not None:
        data["skill_level"] = str(level)
    with patch.object(StockfishEngine, "is_available", return_value=True), patch(
        "chess.engine.SimpleEngine.popen_uci"
    ) as start:
        start.return_value.__enter__.return_value = engine
        response = TestClient(app).post("/engine/style-move/from-pgn", data=data)
    assert response.status_code == 200, response.text
    limited = level is not None and level < 20
    assert response.json()["selected_move"] == ("d2d4" if limited else "e2e4")
    assert engine.play.call_count == int(limited)
    if limited:
        assert engine.configure.call_args_list[0].args[0]["Skill Level"] == level
