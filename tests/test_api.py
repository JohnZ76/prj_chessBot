import chess
from fastapi.testclient import TestClient

from app.main import app
from app.services.stockfish_engine import CandidateMove, StockfishEngine


client = TestClient(app)


def test_health() -> None:
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_home_page_has_pgn_text_form() -> None:
    response = client.get("/")

    assert response.status_code == 200
    assert 'id="board"' in response.text
    assert 'name="pgn_text"' in response.text
    assert 'name="style_side"' in response.text
    assert "<textarea" in response.text
    assert "/engine/play-turn/from-pgn" in response.text
    assert "PGN 风格来源 / PGN style source" in response.text
    assert "思考时间 / Time limit (0.01 ~ 10 秒 / sec)" in response.text
    assert "引擎权重 / Engine weight (0 ~ 1)" in response.text
    assert "title=" in response.text
    assert 'id="bot-feature-log"' in response.text
    assert "readonly" in response.text
    assert "Current bot move feature fields" in response.text
    assert "Bot feature fields" in response.text
    assert "Opening first move" in response.text
    assert "Candidate value" in response.text


def test_invalid_fen_returns_422() -> None:
    response = client.post("/engine/best-move", json={"fen": "not-a-fen"})

    assert response.status_code == 422
    assert "Invalid FEN" in response.json()["detail"]


def test_candidate_count_must_be_between_5_and_10() -> None:
    response = client.post("/engine/candidates", json={"fen": "startpos", "count": 4})

    assert response.status_code == 422


def test_candidate_moves_returns_ranked_lines(monkeypatch) -> None:
    def fake_candidates(
        self: StockfishEngine,
        board: chess.Board,
        *,
        time_limit: float,
        depth: int,
        count: int,
    ) -> tuple[CandidateMove, ...]:
        assert board.fen() == chess.Board().fen()
        assert count == 5
        return (
            CandidateMove(
                rank=1,
                move=chess.Move.from_uci("e2e4"),
                san="e4",
                score_cp=34,
                mate_in=None,
                pv=(chess.Move.from_uci("e2e4"), chess.Move.from_uci("e7e5")),
            ),
            CandidateMove(
                rank=2,
                move=chess.Move.from_uci("d2d4"),
                san="d4",
                score_cp=21,
                mate_in=None,
                pv=(chess.Move.from_uci("d2d4"), chess.Move.from_uci("d7d5")),
            ),
        )

    monkeypatch.setattr(StockfishEngine, "candidate_moves", fake_candidates)

    response = client.post("/engine/candidates", json={"fen": "startpos"})

    assert response.status_code == 200
    assert response.json() == {
        "fen": chess.Board().fen(),
        "candidates": [
            {
                "rank": 1,
                "move": "e2e4",
                "san": "e4",
                "score_cp": 34,
                "mate_in": None,
                "pv": ["e2e4", "e7e5"],
            },
            {
                "rank": 2,
                "move": "d2d4",
                "san": "d4",
                "score_cp": 21,
                "mate_in": None,
                "pv": ["d2d4", "d7d5"],
            },
        ],
    }


def test_style_move_returns_selected_move_and_scored_candidates(monkeypatch) -> None:
    def fake_candidates(
        self: StockfishEngine,
        board: chess.Board,
        *,
        time_limit: float,
        depth: int,
        count: int,
    ) -> tuple[CandidateMove, ...]:
        return (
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

    monkeypatch.setattr(StockfishEngine, "candidate_moves", fake_candidates)

    response = client.post(
        "/engine/style-move",
        json={
            "fen": "startpos",
            "count": 5,
            "engine_weight": 0.25,
            "style_weight": 0.75,
            "style_side": "white",
            "random_weight": 0,
            "random_seed": 1,
            "style_profile": _style_profile_payload(),
        },
    )

    body = response.json()
    assert response.status_code == 200
    assert body["fen"] == chess.Board().fen()
    assert body["style_side"] == "white"
    assert body["selected_move"] == "e2e4"
    assert body["selected_san"] == "e4"
    assert body["candidates"][0]["move"] == "e2e4"
    assert body["candidates"][0]["style_score"] > body["candidates"][1]["style_score"]
    assert body["candidates"][0]["style_features"]
    assert {
        "name",
        "profile_value",
        "candidate_value",
        "match_score",
        "effective_weight",
    } <= set(body["candidates"][0]["style_features"][0])


def test_style_move_requires_both_side_profiles(monkeypatch) -> None:
    def fake_candidates(
        self: StockfishEngine,
        board: chess.Board,
        *,
        time_limit: float,
        depth: int,
        count: int,
    ) -> tuple[CandidateMove, ...]:
        return (
            CandidateMove(
                rank=1,
                move=chess.Move.from_uci("e2e4"),
                san="e4",
                score_cp=30,
                mate_in=None,
                pv=(chess.Move.from_uci("e2e4"),),
            ),
        )

    monkeypatch.setattr(StockfishEngine, "candidate_moves", fake_candidates)
    payload = _style_profile_payload()
    del payload["by_side"]["black"]

    response = client.post(
        "/engine/style-move",
        json={
            "fen": "startpos",
            "style_profile": payload,
        },
    )

    assert response.status_code == 422
    assert "Missing style side profile: black" in response.json()["detail"]


def test_style_move_from_pgn_text_selects_move(monkeypatch) -> None:
    def fake_candidates(
        self: StockfishEngine,
        board: chess.Board,
        *,
        time_limit: float,
        depth: int,
        count: int,
    ) -> tuple[CandidateMove, ...]:
        return (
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

    monkeypatch.setattr(StockfishEngine, "candidate_moves", fake_candidates)

    response = client.post(
        "/engine/style-move/from-pgn",
        data={
            "pgn_text": '[Event "Style"]\n[Result "*"]\n\n1. e4 e5 *',
            "fen": "startpos",
            "count": "5",
            "style_side": "white",
            "engine_weight": "0.25",
            "style_weight": "0.75",
            "random_weight": "0",
            "random_seed": "1",
        },
    )

    body = response.json()
    assert response.status_code == 200
    assert body["style_side"] == "white"
    assert body["selected_move"] == "e2e4"
    assert body["style_profile"]["games"] == 1
    assert body["style_profile"]["feature_schema_version"] == "1.1"
    assert body["candidates"][0]["style_features"]
    assert body["style_profile"]["by_side"]["white"]["opening"]["first_moves"] == {"e4": 1}


def test_play_turn_from_pgn_validates_player_move_and_returns_bot_reply(monkeypatch) -> None:
    def fake_candidates(
        self: StockfishEngine,
        board: chess.Board,
        *,
        time_limit: float,
        depth: int,
        count: int,
    ) -> tuple[CandidateMove, ...]:
        assert board.peek() == chess.Move.from_uci("e2e4")
        assert board.turn == chess.BLACK
        return (
            CandidateMove(
                rank=1,
                move=chess.Move.from_uci("e7e5"),
                san="e5",
                score_cp=12,
                mate_in=None,
                pv=(chess.Move.from_uci("e7e5"),),
            ),
        )

    monkeypatch.setattr(StockfishEngine, "candidate_moves", fake_candidates)

    response = client.post(
        "/engine/play-turn/from-pgn",
        json={
            "fen": "startpos",
            "player_move": "e2e4",
            "pgn_text": '[Event "Style"]\n[Result "*"]\n\n1. e4 e5 *',
            "count": 5,
            "style_side": "black",
            "engine_weight": 1,
            "style_weight": 0,
            "random_weight": 0,
        },
    )

    board = chess.Board()
    board.push(chess.Move.from_uci("e2e4"))
    board.push(chess.Move.from_uci("e7e5"))

    body = response.json()
    assert response.status_code == 200
    assert body["fen"] == board.fen()
    assert body["turn"] == "white"
    assert body["player_move"] == "e2e4"
    assert body["player_san"] == "e4"
    assert body["bot_move"] == "e7e5"
    assert body["bot_san"] == "e5"
    assert body["is_game_over"] is False
    assert "g1f3" in body["legal_moves"]


def test_play_turn_from_pgn_rejects_illegal_player_move() -> None:
    response = client.post(
        "/engine/play-turn/from-pgn",
        json={
            "fen": "startpos",
            "player_move": "e2e5",
            "pgn_text": '[Event "Style"]\n[Result "*"]\n\n1. e4 e5 *',
            "count": 5,
        },
    )

    assert response.status_code == 422
    assert "Illegal move: e2e5" in response.json()["detail"]


def _style_profile_payload() -> dict[str, object]:
    side = {
        "games": 10,
        "opening": {"first_moves": {"e4": 8, "d4": 2}, "lines": {}},
        "castling": {
            "kingside": 5,
            "queenside": 0,
            "uncastled": 5,
            "average_castle_ply": 8,
        },
        "tendencies": {
            "played_moves": 20,
            "captures": 6,
            "capture_opportunities": 10,
            "captures_when_available": 6,
            "queen_trades": 1,
        },
    }
    return {
        "games": 10,
        "positions": 40,
        "by_side": {"white": side, "black": side},
    }
