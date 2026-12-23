import json
from pathlib import Path
from unittest.mock import patch

import chess
import chess.engine
import pytest

from app.api import engine as api
from app.services import decision_log
from app.services.stockfish_engine import CandidateMove, StockfishEngine
from app.services.style_selector import StyleWeights


def candidate(board, uci, cp, rank, mate=None):
    move = chess.Move.from_uci(uci)
    return CandidateMove(move, board.san(move), cp, mate, (move,), rank,
                         {"depth": 11, "nodes": 1234, "upperbound": True})


def run_selection(monkeypatch, tmp_path, *, skill=20, engine_style=True, items=None):
    monkeypatch.chdir(tmp_path)
    board = chess.Board()
    items = items or (candidate(board, "e2e4", 99, 1), candidate(board, "d2d4", 99, 2))
    profile, _ = api._profile_for_request("", engine_style=True)
    with patch.object(StockfishEngine, "candidate_moves", return_value=items), patch.object(
        StockfishEngine, "sampled_candidates", return_value=items
    ):
        result = api._score_style_move(
            board, profile, count=10, time_limit=0.5, depth=20, skill_level=skill,
            engine_style=engine_style, weights=StyleWeights(1, 0, 0),
            style_side="auto", random_seed=42, game_id="test-game",
        )
    return result


def test_actual_selection_tie_and_append_export(monkeypatch, tmp_path):
    first = run_selection(monkeypatch, tmp_path)
    second = run_selection(monkeypatch, tmp_path)
    rows = [json.loads(line) for line in decision_log.log_path("test-game").read_text(encoding="utf-8").splitlines()]
    assert len(rows) == 2
    assert rows[0]["decision_id"] != rows[1]["decision_id"]
    row = rows[0]
    assert row["selected_move"] == first.selected_move == second.selected_move == "e2e4"
    assert row["reason"] == "score_tie_lower_engine_rank"
    assert row["fen"] == chess.STARTING_FEN
    assert row["parameters"]["effective_weights"] == {"engine": 1, "style": 0, "randomness": 0}
    assert row["raw_candidates"][0]["search_info"]["upperbound"] is True
    assert row["scored_candidates"][0]["final_score"] == 1
    response = api.save_game(api.SaveGameRequest(
        moves_text="1. e4 *", player_side="black", game_id="test-game"))
    assert '[ChessBotGameId "test-game"]' in response.pgn_text
    assert Path(response.decision_log_path).read_bytes() == decision_log.log_path("test-game").read_bytes()


@pytest.mark.parametrize("skill,engine_style,reason", [
    (10, True, "first_native_reply"), (10, False, "style_tie_first_sampled"),
])
def test_limited_selection_modes(monkeypatch, tmp_path, skill, engine_style, reason):
    response = run_selection(monkeypatch, tmp_path, skill=skill, engine_style=engine_style)
    row = json.loads(decision_log.log_path("test-game").read_text(encoding="utf-8"))
    assert row["selected_move"] == response.selected_move
    assert row["reason"] == reason
    assert len(row["raw_candidates"]) == 2


def test_filtered_candidates_preserved(monkeypatch, tmp_path):
    board = chess.Board()
    items = (candidate(board, "e2e4", None, 1, -3), candidate(board, "d2d4", 0, 2))
    response = run_selection(monkeypatch, tmp_path, items=items)
    row = json.loads(decision_log.log_path("test-game").read_text(encoding="utf-8"))
    assert response.selected_move == "d2d4"
    assert row["excluded_moves"] == ["e2e4"]
    assert len(row["raw_candidates"]) == 2


def test_disk_failure_does_not_block_move(monkeypatch, tmp_path, caplog):
    with patch.object(Path, "open", side_effect=OSError("disk full")):
        response = run_selection(monkeypatch, tmp_path)
    assert response.selected_move == "e2e4"
    assert "Could not write move decision log" in caplog.text


def test_invalid_game_id():
    with pytest.raises(ValueError):
        api.BotTurnFromPgnRequest(pgn_text="*", game_id="../escape")


def test_engine_retains_actual_search_metadata():
    board = chess.Board()
    info = {"pv": [chess.Move.from_uci("e2e4")], "score": chess.engine.PovScore(chess.engine.Cp(25), chess.WHITE),
            "depth": 13, "nodes": 9876, "lowerbound": True, "multipv": 1}
    with patch.object(StockfishEngine, "is_available", return_value=True), patch(
        "chess.engine.SimpleEngine.popen_uci"
    ) as start:
        engine = start.return_value.__enter__.return_value
        engine.id = {"name": "test-engine"}
        engine.options = {}
        engine.analyse.return_value = [info]
        wrapper = StockfishEngine(Path("stockfish"))
        result = wrapper.candidate_moves(board, time_limit=0.5, depth=20, count=10, skill_level=20)
    assert result[0].search_info["depth"] == 13
    assert result[0].search_info["lowerbound"] is True
    assert wrapper.searches[0]["engine_id"]["name"] == "test-engine"
    assert wrapper.searches[0]["multipv"] == 10
    engine.analyse.assert_called_once()
