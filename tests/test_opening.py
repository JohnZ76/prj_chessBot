import chess
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.api.engine import _board_from_fen_and_history

client = TestClient(app)


@pytest.mark.parametrize("text,side,actor", [
    ("", "white", "human"), ("", "black", "bot"),
    ("1. e4 e5 2. Nf3", "white", "bot"),
    ("1. e4 e5 2. Nf3", "black", "human"),
    ("1. e4 e5", "white", "human"),
    ("1. e4 e5", "black", "bot"),
])
def test_opening_turn_and_history(text, side, actor):
    response = client.post("/engine/opening", json={"moves_text": text, "player_side": side})
    assert response.status_code == 200
    body = response.json()
    assert body["next_actor"] == actor
    board = chess.Board()
    for move, frame in zip(body["moves"], body["frames"]):
        board.push_uci(move["uci"])
        assert frame["fen"] == board.fen()
    assert body["fen"] == board.fen()
    if text:
        restored = _board_from_fen_and_history(body["fen"], text)
        assert len(restored.move_stack) == len(body["moves"])


@pytest.mark.parametrize("text", [
    "1. e4 e5 2. Bh6", "1. e4 garbage", "1. e4 --", "hello",
    "1. e4 * e5", '[FEN "bad"] 1. e4', "1. e4 (1. d4)",
])
def test_invalid_opening_is_not_silently_truncated(text):
    response = client.post("/engine/opening", json={"moves_text": text})
    assert response.status_code == 422


def test_opening_checkmate_and_repetition():
    body = client.post("/engine/opening", json={"moves_text": "1. f3 e5 2. g4 Qh4#"}).json()
    assert body["is_game_over"]
    assert body["next_actor"] == "finished"
    assert body["winner"] == "black"
    body = client.post("/engine/opening", json={
        "moves_text": "1. Nf3 Nf6 2. Ng1 Ng8 3. Nf3 Nf6 4. Ng1 Ng8"
    }).json()
    assert body["outcome"] == "threefold_repetition"
    assert body["next_actor"] == "finished"


def test_castling_comments_and_headers():
    body = client.post("/engine/opening", json={"moves_text":
        '[Event "Opening"]\n1. e4 {center} e5 2. Nf3 Nc6 3. Bb5 a6 '
        '4. Ba4 Nf6 5. O-O $1 *'}).json()
    assert body["moves"][-1]["uci"] == "e1g1"
    assert len(body["moves"]) == 9
