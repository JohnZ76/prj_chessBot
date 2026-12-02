from unittest.mock import MagicMock
import json
import shutil
import subprocess

import chess
import chess.engine
import pytest
from fastapi.testclient import TestClient

from app.main import app, home
from app.services.opening_report import aggregate_quality, generate_report, move_quality, observations, score_details
from app.services.stockfish_engine import StockfishUnavailableError


def board_after(sans):
    board = chess.Board()
    for san in sans.split():
        board.push_san(san)
    return board


@pytest.fixture
def engine_stub(monkeypatch, tmp_path):
    engine = MagicMock()
    def analyse(board, limit, **kwargs):
        move = kwargs.get("root_moves", [next(iter(board.legal_moves))])[0]
        value = -150 if "root_moves" in kwargs else 50
        return {"score": chess.engine.PovScore(chess.engine.Cp(value), board.turn), "pv": [move]}
    engine.analyse.side_effect = analyse
    engine.__enter__.return_value = engine
    monkeypatch.setattr(chess.engine.SimpleEngine, "popen_uci", lambda _: engine)
    path = tmp_path / "stockfish.exe"
    path.touch()
    return engine, path


@pytest.mark.parametrize("player,preset,count", [(True, 0, 2), (True, 2, 1), (False, 0, 2), (False, 4, 0)])
def test_scores_only_actual_human_moves_and_uses_full_strength(engine_stub, player, preset, count):
    engine, path = engine_stub
    board = board_after("e4 c5 Nf3 d6")
    result = generate_report(board, preset, player, path)
    assert result["evaluated_moves"] == count
    assert result["preset_plies"] == preset
    assert (result["score"] is None) == (count == 0)
    assert all(item["ply"] > preset for item in result["moves"])
    assert all(item["cp_loss"] == 200 for item in result["moves"])
    assert result["current_evaluation"]["cp"] == (50 if player else -50)
    assert len(result["hints"]) <= 2
    assert len(result["mistakes"]) <= 3
    engine.configure.assert_called_once_with({"Threads": 1, "Hash": 32, "Skill Level": 20, "UCI_LimitStrength": False})


def test_mate_scores_and_quality():
    assert move_quality(chess.engine.Cp(20), chess.engine.Cp(20)) == (100, 0)
    assert move_quality(chess.engine.Cp(20), chess.engine.Cp(30)) == (100, 0)
    quality, loss = move_quality(chess.engine.Cp(0), chess.engine.Mate(-2))
    assert quality == 0 and loss is None
    assert "对方" in score_details(chess.engine.Mate(0))["text"]
    assert "你方" in score_details(-chess.engine.Mate(0))["text"]


@pytest.mark.parametrize("best,actual", [(0, -150), (-600, -750), (750, 600)])
def test_equal_cp_losses_cost_equally_regardless_of_position(best, actual):
    score, loss = move_quality(chess.engine.Cp(best), chess.engine.Cp(actual))
    assert loss == 150
    assert score == pytest.approx(22.313, abs=0.001)


def test_training_aggregate_and_mate_exceptions():
    assert aggregate_quality([]) == (None, None, None)
    assert aggregate_quality([100, 100]) == (100, 100, 100)
    assert aggregate_quality([100, 0]) == (40, 50, 0)
    assert aggregate_quality([100] * 9 + [0])[0] == 72
    assert move_quality(chess.engine.Mate(3), chess.engine.Cp(500)) == (40, None)
    assert move_quality(chess.engine.Mate(3), chess.engine.Mate(-3)) == (0, None)
    assert move_quality(chess.engine.Mate(-3), chess.engine.Mate(-1)) == (100, None)
    assert move_quality(chess.engine.Cp(-700), chess.engine.Mate(-3)) == (0, None)


def test_reported_sicilian_losses_do_not_receive_inflated_training_score():
    losses = [147, 123, 162, 50, 213, 194]
    qualities = [move_quality(chess.engine.Cp(-600), chess.engine.Cp(-600 - loss))[0] for loss in losses]
    score, mean, worst = aggregate_quality(qualities)
    assert score == 24
    assert mean == pytest.approx(26.5)
    assert worst == pytest.approx(11.9)


def test_terminal_game_does_not_offer_live_move_hint(engine_stub):
    _, path = engine_stub
    board = board_after("f3 e5 g4 Qh4#")
    result = generate_report(board, 0, True, path)
    assert result["current_evaluation"]["mate"] == 0
    assert "棋局已结束" in result["hints"][0]


def test_captured_developed_piece_is_not_counted_as_undeveloped():
    board = board_after("e4 e5 Nf3 Nc6 Bb5 a6 Bxc6 dxc6")
    rows, undeveloped = observations(board, True)
    assert "f1" not in undeveloped
    assert "曾出动 2 个" in rows[1]["text"]


def test_missing_engine():
    with pytest.raises(StockfishUnavailableError):
        generate_report(chess.Board(), 0, True, None)


def test_report_api_validates_history_and_preset(monkeypatch):
    from app.api import engine
    client = TestClient(app)
    payload = {"fen": board_after("e4 c5 Nf3").fen(), "played_pgn_text": "1. e4 c5 2. Nf3",
               "preset_pgn_text": "1. e4 c5", "player_side": "white"}
    seen = []
    def report(board, preset, player, path):
        seen.append((len(board.move_stack), preset, player))
        return {"score": 90}
    monkeypatch.setattr(engine, "generate_report", report)
    assert client.post("/engine/opening-report", json=payload).json() == {"score": 90}
    assert seen == [(3, 2, True)]
    assert client.post("/engine/opening-report", json={**payload, "preset_pgn_text": "1. d4"}).status_code == 422
    assert client.post("/engine/opening-report", json={**payload, "fen": "startpos"}).status_code == 422
    assert client.post("/engine/opening-report", json={**payload, "played_pgn_text": "1. e4 junk"}).status_code == 422
    assert len(seen) == 1


def test_report_api_engine_failure_is_visible(monkeypatch):
    from app.api import engine
    def fail(*args):
        raise StockfishUnavailableError("engine offline")
    monkeypatch.setattr(engine, "generate_report", fail)
    response = TestClient(app).post("/engine/opening-report", json={"fen": "startpos", "player_side": "white"})
    assert response.status_code == 503


@pytest.mark.parametrize("sans,preset", [("e4 c5 Nf3 d6", 0), ("e4 c5 Nf3 d6", 4),
    ("f3 e5 g4 Qh4#", 0)])
def test_report_contains_matching_english_for_all_sections(engine_stub, sans, preset):
    _, path = engine_stub
    report = generate_report(board_after(sans), preset, True, path)
    assert report["start_evaluation"]["text_en"]
    assert report["current_evaluation"]["text_en"]
    assert len(report["warnings_en"]) == len(report["warnings"])
    assert len(report["hints_en"]) == len(report["hints"])
    assert all(item["title_en"] and item["text_en"] for item in report["observations"])
    assert all(item["reason_en"] for item in report["moves"])
    assert "80%" in report["method_en"] and "20%" in report["method_en"]
    if report["moves"]:
        assert report["score"] == aggregate_quality([item["quality"] for item in report["moves"]])[0]
    if shutil.which("node"):
        source = home()
        formatter = source[source.index("    function formatOpeningReport("):source.index("    async function analyzeOpeningReport(")]
        script = formatter + "\nconsole.log(formatOpeningReport(" + json.dumps(report) + "));"
        result = subprocess.run([shutil.which("node"), "-e", script], capture_output=True, text=True, encoding="utf-8")
        assert result.returncode == 0, result.stderr
        assert "本次走子质量 / Move quality" in result.stdout
        assert "1. Significant mistakes" in result.stdout
        assert "2. Current position" in result.stdout
        assert "3. Focused tips" in result.stdout
        assert "King safety" in result.stdout
        assert "undefined" not in result.stdout
