import json

import chess
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.services.stockfish_engine import CandidateMove, StockfishEngine


client = TestClient(app)


@pytest.fixture(autouse=True)
def fake_analyze_move(monkeypatch) -> None:
    def fake(
        self: StockfishEngine,
        board: chess.Board,
        move: chess.Move,
        *,
        time_limit: float,
        depth: int,
    ) -> CandidateMove:
        return CandidateMove(
            rank=1,
            move=move,
            san=board.san(move),
            score_cp=20,
            mate_in=None,
            pv=(move,),
        )

    monkeypatch.setattr(StockfishEngine, "analyze_move", fake)


def test_health() -> None:
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_home_page_has_pgn_text_form() -> None:
    response = client.get("/")

    assert response.status_code == 200
    assert 'id="board"' in response.text
    assert 'id="rank-labels"' in response.text
    assert 'id="file-labels"' in response.text
    assert "function renderBoardLabels" in response.text
    assert "function squareColor(square)" in response.text
    assert '(file + rank) % 2 === 0 ? "light" : "dark"' in response.text
    assert 'name="pgn_text"' in response.text
    assert 'name="style_side"' not in response.text
    assert "<textarea" in response.text
    assert "/engine/player-move" in response.text
    assert "/engine/bot-turn/from-pgn" in response.text
    assert "PGN 风格来源 / PGN style source" in response.text
    assert "思考时间 / Time limit (0.01 ~ 10 秒 / sec)" in response.text
    assert "引擎权重 / Engine weight (0 ~ 1)" in response.text
    assert "title=" in response.text
    assert 'id="bot-feature-log"' in response.text
    assert 'id="analyze-style"' in response.text
    assert 'id="style-tool"' in response.text
    assert 'id="target-player"' in response.text
    assert 'id="target-player-note"' in response.text
    assert 'id="player-side"' in response.text
    assert 'id="bot-difficulty"' in response.text
    assert "Bot 难度 / Bot difficulty" in response.text
    assert '<option value="5">Easy / 简单</option>' in response.text
    assert '<option value="10" selected>Medium / 中等</option>' in response.text
    assert '<option value="12">Medium+ / 中等偏难</option>' in response.text
    assert '<option value="15">Hard / 困难</option>' in response.text
    assert '<option value="20">Expert / 专家（满血）</option>' in response.text
    assert "skill_level: Number(document.querySelector(\"#bot-difficulty\").value)" in response.text
    assert "bot_difficulty: botDifficultyLabel()" in response.text
    assert "function botDifficultyLabel()" in response.text
    assert 'id="time-control-minutes"' in response.text
    assert 'id="increment-seconds"' in response.text
    assert 'id="white-clock"' in response.text
    assert 'id="black-clock"' in response.text
    assert "棋局时长 / Time (minutes)" in response.text
    assert "每步加秒 / Increment (seconds)" in response.text
    assert "function finishMoveClock" in response.text
    assert "function syncEngineWeightFromStyle" in response.text
    assert 'styleWeightEl.addEventListener("input", syncEngineWeightFromStyle)' in response.text
    assert 'id="manual-style-panel"' in response.text
    assert 'id="confirm-manual-style"' in response.text
    assert 'id="style-analysis-result"' in response.text
    assert 'id="pgn-move-list"' in response.text
    assert 'id="save-game"' in response.text
    assert "风格分析 / Analyze style" in response.text
    assert "无AI / No AI" in response.text
    assert "Gemini" in response.text
    assert "手动 / Manual" in response.text
    assert "玩家执棋方 / Player side" in response.text
    assert "确认手动内容 / Confirm manual content" in response.text
    assert "风格特征分析结果 / Style feature analysis result" in response.text
    assert "棋局步骤 / PGN move list" in response.text
    assert '[TargetSide "b"]' in response.text
    assert "正在分析 PGN 风格特征...\\nAnalyzing PGN style features..." in response.text
    assert '"正在分析 PGN 风格特征...\nAnalyzing PGN style features..."' not in response.text
    assert "readonly" in response.text
    assert "Current bot move feature fields" in response.text
    assert "棋局尚未结束，是否仍然保存？" in response.text
    assert "/engine/games/save" in response.text
    assert "Bot feature fields" in response.text
    assert "Opening first move" in response.text
    assert "Candidate value" in response.text
    assert "/style-profile/target-players" in response.text
    assert "设定目标棋手风格 / Target player style setup" in response.text


def test_save_game_writes_pgn_file(monkeypatch, tmp_path) -> None:
    monkeypatch.chdir(tmp_path)

    response = client.post(
        "/engine/games/save",
        json={
            "moves_text": "1. d4 d5 2. e3 e6",
            "player_side": "white",
            "target_player_name": "AidanBatyrbekov",
            "bot_difficulty": "Medium - Stockfish level 10",
            "is_game_over": True,
            "result": "1-0",
            "final_status": "Checkmate: White wins",
            "time_control_minutes": 15,
            "increment_seconds": 5,
            "white_remaining_seconds": 734,
            "black_remaining_seconds": 608,
        },
    )

    assert response.status_code == 200
    body = response.json()
    saved_path = tmp_path / body["saved_path"]
    assert saved_path.exists()
    saved_text = saved_path.read_text(encoding="utf-8")
    assert body["pgn_text"] == saved_text
    assert '[White "Human"]' in saved_text
    assert '[Black "Bot_AidanBatyrbekov"]' in saved_text
    assert '[TargetSide "b"]' in saved_text
    assert '[Result "1-0"]' in saved_text
    assert '[BotDifficulty "Medium - Stockfish level 10"]' in saved_text
    assert '[TimeControl "900+5"]' in saved_text
    assert '[InitialTimeMinutes "15"]' in saved_text
    assert '[IncrementSeconds "5"]' in saved_text
    assert '[WhiteRemainingTime "00:12:14"]' in saved_text
    assert '[BlackRemainingTime "00:10:08"]' in saved_text
    assert "1. d4 d5 2. e3 e6 1-0" in saved_text
    assert body["best_replies_path"] is None


def test_save_game_writes_best_reply_sidecar_file(monkeypatch, tmp_path) -> None:
    monkeypatch.chdir(tmp_path)

    response = client.post(
        "/engine/games/save",
        json={
            "moves_text": "1. e4 e5",
            "player_side": "white",
            "target_player_name": "AidanBatyrbekov",
            "best_reply_history": [
                {
                    "bot_move_number": 1,
                    "bot_move": "e7e5",
                    "bot_san": "e5",
                    "fen": "rnbqkbnr/pppp1ppp/8/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 0 2",
                    "side_to_move": "white",
                    "human_move_number": 2,
                    "human_move": "g1f3",
                    "human_san": "Nf3",
                    "human_score_cp": 34,
                    "human_mate_in": None,
                    "human_pv": ["g1f3", "b8c6"],
                    "human_rank": 1,
                    "candidates": [
                        {
                            "rank": 1,
                            "move": "g1f3",
                            "san": "Nf3",
                            "score_cp": 34,
                            "mate_in": None,
                            "pv": ["g1f3", "b8c6"],
                        }
                    ],
                }
            ],
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body["best_replies_path"].endswith("_best_replies.txt")
    sidecar_text = (tmp_path / body["best_replies_path"]).read_text(encoding="utf-8")
    assert "Human move 2: Nf3 (g1f3)" in sidecar_text
    assert "FEN (before human move): rnbqkbnr/pppp1ppp/8/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 0 2" in sidecar_text
    assert "Opponent to move: White" in sidecar_text
    assert "Human move engine score: +34 cp" in sidecar_text
    assert "Actual move rank: 1" in sidecar_text
    assert "Engine best replies:" in sidecar_text
    assert "1. Nf3 (g1f3) score +34 cp pv g1f3 b8c6" in sidecar_text


def test_save_game_sets_white_target_side_when_bot_is_white(monkeypatch, tmp_path) -> None:
    monkeypatch.chdir(tmp_path)

    response = client.post(
        "/engine/games/save",
        json={
            "moves_text": "1. d4 d5",
            "player_side": "black",
            "target_player_name": "AidanBatyrbekov",
        },
    )

    assert response.status_code == 200
    saved_text = (tmp_path / response.json()["saved_path"]).read_text(encoding="utf-8")
    assert '[White "Bot_AidanBatyrbekov"]' in saved_text
    assert '[Black "Human"]' in saved_text
    assert '[TargetSide "w"]' in saved_text


def test_save_game_derives_result_from_final_status(monkeypatch, tmp_path) -> None:
    monkeypatch.chdir(tmp_path)

    response = client.post(
        "/engine/games/save",
        json={
            "moves_text": "1. d4 Nf6 2. c4 Qb6# *",
            "player_side": "white",
            "target_player_name": "Naveen",
            "is_game_over": True,
            "result": "*",
            "final_status": "Checkmate: Black wins",
        },
    )

    assert response.status_code == 200
    assert response.json()["result"] == "0-1"
    saved_text = (tmp_path / response.json()["saved_path"]).read_text(encoding="utf-8")
    assert '[Result "0-1"]' in saved_text
    assert "1. d4 Nf6 2. c4 Qb6# 0-1" in saved_text


def test_target_player_styles_page_has_editor_and_ai_controls() -> None:
    response = client.get("/target-player-styles")

    assert response.status_code == 200
    assert 'id="json-editor"' in response.text
    assert 'id="manual-text"' in response.text
    assert 'id="ai-pgn"' in response.text
    assert 'id="ai-provider"' in response.text
    assert 'id="new-player-name"' in response.text
    assert 'id="overwrite-json"' in response.text
    assert 'id="save-json-new"' in response.text
    assert 'id="overwrite-manual"' in response.text
    assert 'id="save-manual-new"' in response.text
    assert 'id="analyze-ai-current"' in response.text
    assert 'id="analyze-ai-new"' in response.text
    assert "/style-profile/target-players" in response.text
    assert "设定目标棋手风格" in response.text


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


def test_candidate_moves_passes_skill_level_to_stockfish(monkeypatch) -> None:
    seen: dict[str, int] = {}

    def fake_candidates(
        self: StockfishEngine,
        board: chess.Board,
        *,
        time_limit: float,
        depth: int,
        count: int,
        skill_level: int,
    ) -> tuple[CandidateMove, ...]:
        seen["skill_level"] = skill_level
        return (
            CandidateMove(
                rank=1,
                move=chess.Move.from_uci("e2e4"),
                san="e4",
                score_cp=34,
                mate_in=None,
                pv=(chess.Move.from_uci("e2e4"),),
            ),
        )

    monkeypatch.setattr(StockfishEngine, "candidate_moves", fake_candidates)

    response = client.post(
        "/engine/candidates",
        json={"fen": "startpos", "skill_level": 15},
    )

    assert response.status_code == 200
    assert seen["skill_level"] == 15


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


def test_ai_style_profile_from_pgn_returns_v2_wrapper(monkeypatch, tmp_path) -> None:
    from app.api import style_profile as style_profile_api

    storage_dir = tmp_path / "style_profiles"
    monkeypatch.setattr(style_profile_api, "PROFILE_STORAGE_DIR", storage_dir)
    monkeypatch.setattr(
        style_profile_api,
        "LATEST_PROFILE_PATH",
        storage_dir / "latest_style_profile_v2.json",
    )

    response = client.post(
        "/style-profile/from-pgn/ai",
        json={
            "pgn_text": '[Event "Style"]\n[TargetSide "w"]\n[Result "*"]\n\n1. e4 e5 *',
            "provider": "mock",
        },
    )

    body = response.json()
    assert response.status_code == 200
    assert body["provider"] == "mock"
    assert body["model"] == "mock"
    assert body["fallback_used"] is True
    assert body["rule_based_profile"]["feature_schema_version"] == "1.1"
    assert body["ai_profile"]["schema_version"] == "1.2"
    assert body["ai_profile"]["feature_schema_version"] == "1.1"
    assert body["saved_profile_path"].endswith("latest_style_profile_v2.json")
    assert body["target_side"] == "white"
    assert list(body["ai_profile"]["by_side"]) == ["white"]
    assert (storage_dir / "latest_style_profile_v2.json").exists()
    white = body["ai_profile"]["by_side"]["white"]
    assert set(white["feature_preferences"]) == set(white["feature_weights"])
    assert set(white["feature_preferences"]) == set(
        body["combined_profile"]["by_side"]["white"]["features"]
    )


def test_ai_style_profile_from_pgn_falls_back_when_openai_key_missing(monkeypatch, tmp_path) -> None:
    from app.api import style_profile as style_profile_api

    storage_dir = tmp_path / "style_profiles"
    monkeypatch.setattr(style_profile_api, "PROFILE_STORAGE_DIR", storage_dir)
    monkeypatch.setattr(
        style_profile_api,
        "LATEST_PROFILE_PATH",
        storage_dir / "latest_style_profile_v2.json",
    )
    monkeypatch.setattr(style_profile_api.settings, "openai_api_key", "")

    response = client.post(
        "/style-profile/from-pgn/ai",
        json={
            "pgn_text": '[Event "Style"]\n[Result "*"]\n\n1. e4 e5 *',
            "style_side": "white",
            "provider": "openai",
        },
    )

    body = response.json()
    assert response.status_code == 200
    assert body["provider"] == "mock"
    assert body["fallback_used"] is True
    assert any("openai provider failed" in warning for warning in body["warnings"])


def test_ai_style_profile_from_pgn_falls_back_when_gemini_key_missing(monkeypatch, tmp_path) -> None:
    from app.api import style_profile as style_profile_api

    storage_dir = tmp_path / "style_profiles"
    monkeypatch.setattr(style_profile_api, "PROFILE_STORAGE_DIR", storage_dir)
    monkeypatch.setattr(
        style_profile_api,
        "LATEST_PROFILE_PATH",
        storage_dir / "latest_style_profile_v2.json",
    )
    monkeypatch.setattr(style_profile_api.settings, "gemini_api_key", "")

    response = client.post(
        "/style-profile/from-pgn/ai",
        json={
            "pgn_text": '[Event "Style"]\n[TargetSide "b"]\n[Result "*"]\n\n1. e4 e5 *',
            "provider": "gemini",
        },
    )

    body = response.json()
    assert response.status_code == 200
    assert body["provider"] == "mock"
    assert body["fallback_used"] is True
    assert body["target_side"] == "black"
    assert any("gemini provider failed" in warning for warning in body["warnings"])


def test_save_active_style_profile_from_text(monkeypatch, tmp_path) -> None:
    from app.services import style_profile_storage

    active_path = tmp_path / "active_style_profile_v2.json"
    monkeypatch.setattr(style_profile_storage, "PROFILE_STORAGE_DIR", tmp_path)
    monkeypatch.setattr(style_profile_storage, "ACTIVE_PROFILE_PATH", active_path)

    response = client.post(
        "/style-profile/active",
        json={
            "profile_text": (
                "黑方风格 / BLACK\n"
                "Feature values / 风格特征数值:\n"
                "- 简化兑子 [simplification]: Preference / 偏好值 0.2000; Weight / 权重 0.7000\n"
                "- 攻击敌王 [king_attack]: Preference / 偏好值 0.9000; Weight / 权重 0.8000\n"
            )
        },
    )

    body = response.json()
    assert response.status_code == 200
    assert body["saved_profile_path"].endswith("active_style_profile_v2.json")
    assert active_path.exists()
    assert body["combined_profile"]["by_side"]["black"]["features"]["king_attack"]["profile_value"] == 0.9


def test_target_player_style_apis_can_list_read_and_activate(monkeypatch, tmp_path) -> None:
    from app.services import style_profile_storage, target_player_styles

    target_root = tmp_path / "target_player_styles"
    player_dir = target_root / "AidanBatyrbekov"
    player_dir.mkdir(parents=True)
    profile = _style_profile_payload_with_features()
    (player_dir / "AidanBatyrbekov.json").write_text(
        json.dumps({"combined_profile": profile}),
        encoding="utf-8",
    )
    active_path = tmp_path / "active_style_profile_v2.json"
    monkeypatch.setattr(target_player_styles, "TARGET_PLAYER_STYLES_DIR", target_root)
    monkeypatch.setattr(style_profile_storage, "PROFILE_STORAGE_DIR", tmp_path)
    monkeypatch.setattr(style_profile_storage, "ACTIVE_PROFILE_PATH", active_path)

    list_response = client.get("/style-profile/target-players")
    assert list_response.status_code == 200
    assert list_response.json()["players"] == [
        {
            "name": "AidanBatyrbekov",
            "profile_path": str(player_dir / "AidanBatyrbekov.json"),
            "has_white": True,
            "has_black": True,
        }
    ]

    read_response = client.get("/style-profile/target-players/AidanBatyrbekov")
    assert read_response.status_code == 200
    assert read_response.json()["combined_profile"]["games"] == 10

    active_response = client.post("/style-profile/target-players/AidanBatyrbekov/active")
    body = active_response.json()
    assert active_response.status_code == 200
    assert body["saved_profile_path"].endswith("active_style_profile_v2.json")
    active_payload = json.loads(active_path.read_text(encoding="utf-8"))
    assert active_payload["target_player"] == "AidanBatyrbekov"
    assert active_payload["auto_select_side"] is True


def test_target_player_style_prefers_ai_style_parameters(monkeypatch, tmp_path) -> None:
    from app.services import target_player_styles

    target_root = tmp_path / "target_player_styles"
    player_dir = target_root / "HimathCodex"
    player_dir.mkdir(parents=True)
    profile = _style_profile_payload_with_features()
    profile["by_side"]["white"]["features"]["threat_creation"] = {
        "profile_value": 0.4283326792161823,
        "weight": 0.55,
        "confidence": 1.0,
        "samples": 211,
    }
    profile["by_side"]["black"] = {
        "games": 0,
        "opening": {"first_moves": {}, "lines": {}},
        "castling": {
            "kingside": 0,
            "queenside": 0,
            "uncastled": 0,
            "average_castle_ply": 0.0,
        },
        "tendencies": {
            "played_moves": 0,
            "captures": 0,
            "capture_opportunities": 0,
            "captures_when_available": 0,
            "queen_trades": 0,
        },
        "features": {
            "threat_creation": {
                "profile_value": 0.0,
                "weight": 0.55,
                "confidence": 0.0,
                "samples": 0,
            },
        },
    }
    (player_dir / "HimathCodex.json").write_text(
        json.dumps(
            {
                "player_name": "HiMath",
                "ai_style_parameters": {
                    "white": {
                        "feature_preferences": {
                            "threat_creation": 0.66,
                        },
                        "feature_weights": {
                            "threat_creation": 0.76,
                        },
                    },
                },
                "combined_profile": profile,
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(target_player_styles, "TARGET_PLAYER_STYLES_DIR", target_root)

    response = client.get("/style-profile/target-players/HimathCodex")

    body = response.json()
    assert response.status_code == 200
    feature = body["combined_profile"]["by_side"]["white"]["features"]["threat_creation"]
    assert feature["profile_value"] == 0.66
    assert feature["weight"] == 0.76
    assert body["has_white"] is True
    assert body["has_black"] is False


def test_target_player_style_list_skips_invalid_profiles(monkeypatch, tmp_path) -> None:
    from app.services import target_player_styles

    target_root = tmp_path / "target_player_styles"
    valid_dir = target_root / "AidanBatyrbekov"
    invalid_dir = target_root / "BrokenPlayer"
    valid_dir.mkdir(parents=True)
    invalid_dir.mkdir(parents=True)
    (valid_dir / "AidanBatyrbekov.json").write_text(
        json.dumps({"combined_profile": _style_profile_payload_with_features()}),
        encoding="utf-8",
    )
    (invalid_dir / "BrokenPlayer.json").write_text(
        '{"combined_profile": ',
        encoding="utf-8",
    )
    monkeypatch.setattr(target_player_styles, "TARGET_PLAYER_STYLES_DIR", target_root)

    response = client.get("/style-profile/target-players")

    assert response.status_code == 200
    assert [player["name"] for player in response.json()["players"]] == ["AidanBatyrbekov"]


def test_save_target_player_style_rejects_non_letter_name(monkeypatch, tmp_path) -> None:
    from app.services import target_player_styles

    monkeypatch.setattr(target_player_styles, "TARGET_PLAYER_STYLES_DIR", tmp_path)

    response = client.put(
        "/style-profile/target-players/Aidan_1",
        json={"profile_text": json.dumps({"combined_profile": _style_profile_payload()})},
    )

    assert response.status_code == 422
    assert "English letters only" in response.json()["detail"]


def test_save_target_player_style_from_manual_text(monkeypatch, tmp_path) -> None:
    from app.services import target_player_styles

    monkeypatch.setattr(target_player_styles, "TARGET_PLAYER_STYLES_DIR", tmp_path)

    response = client.put(
        "/style-profile/target-players/Aidan",
        json={"profile_text": json.dumps({"combined_profile": _style_profile_payload_with_features()})},
    )

    body = response.json()
    assert response.status_code == 200
    assert body["name"] == "Aidan"
    assert (tmp_path / "Aidan" / "Aidan.json").exists()


def test_save_target_player_style_from_pgn_ai_groups_by_target_side(monkeypatch, tmp_path) -> None:
    from app.services import target_player_styles

    monkeypatch.setattr(target_player_styles, "TARGET_PLAYER_STYLES_DIR", tmp_path)

    response = client.post(
        "/style-profile/target-players/Aidan/from-pgn/ai",
        json={
            "provider": "openai",
            "pgn_text": (
                '[Event "White Target"]\n'
                '[TargetSide "w"]\n'
                '[Result "*"]\n\n'
                "1. d4 d5 2. c4 e6 *\n\n"
                '[Event "Black Target"]\n'
                '[TargetSide "b"]\n'
                '[Result "*"]\n\n'
                "1. e4 c5 2. Nf3 d6 *"
            ),
        },
    )

    body = response.json()
    assert response.status_code == 200
    assert body["name"] == "Aidan"
    assert body["fallback_used"] is True
    assert body["combined_profile"]["by_side"]["white"]["games"] == 1
    assert body["combined_profile"]["by_side"]["black"]["games"] == 1
    assert body["combined_profile"]["by_side"]["white"]["opening"]["first_moves"] == {"d4": 1}
    assert body["combined_profile"]["by_side"]["black"]["opening"]["first_moves"] == {"c5": 1}
    assert set(body["ai_profile"]["by_side"]) == {"white", "black"}


def test_save_target_player_style_from_pgn_ai_requires_target_side(monkeypatch, tmp_path) -> None:
    from app.services import target_player_styles

    monkeypatch.setattr(target_player_styles, "TARGET_PLAYER_STYLES_DIR", tmp_path)

    response = client.post(
        "/style-profile/target-players/Aidan/from-pgn/ai",
        json={
            "provider": "openai",
            "pgn_text": '[Event "Missing"]\n[Result "*"]\n\n1. e4 e5 *',
        },
    )

    assert response.status_code == 422
    assert "Every PGN game must include" in response.json()["detail"]


def test_play_turn_from_pgn_validates_player_move_and_returns_bot_reply(monkeypatch) -> None:
    monkeypatch.setattr("app.api.engine.load_active_style_profile", lambda: None)

    def fake_candidates(
        self: StockfishEngine,
        board: chess.Board,
        *,
        time_limit: float,
        depth: int,
        count: int,
    ) -> tuple[CandidateMove, ...]:
        if count == 3:
            assert board.turn == chess.WHITE
            return (
                CandidateMove(
                    rank=1,
                    move=chess.Move.from_uci("g1f3"),
                    san="Nf3",
                    score_cp=20,
                    mate_in=None,
                    pv=(chess.Move.from_uci("g1f3"),),
                ),
            )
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
    assert body["player_move_analysis"]["move_number"] == 1
    assert body["player_move_analysis"]["move"] == "e2e4"
    assert body["player_move_analysis"]["san"] == "e4"
    assert body["player_move_analysis"]["score_cp"] == 20
    assert body["bot_move"] == "e7e5"
    assert body["bot_san"] == "e5"
    assert body["is_game_over"] is False
    assert body["opponent_best_replies"]["side_to_move"] == "white"
    assert body["opponent_best_replies"]["candidates"][0]["move"] == "g1f3"
    assert "g1f3" in body["legal_moves"]


def test_play_turn_from_pgn_declares_draw_on_threefold_repetition(monkeypatch) -> None:
    monkeypatch.setattr("app.api.engine.load_active_style_profile", lambda: None)

    board = chess.Board()
    for move in (
        "g1f3",
        "g8f6",
        "f3g1",
        "f6g8",
        "g1f3",
        "g8f6",
        "f3g1",
    ):
        board.push(chess.Move.from_uci(move))

    response = client.post(
        "/engine/play-turn/from-pgn",
        json={
            "fen": board.fen(),
            "played_pgn_text": "1. Nf3 Nf6 2. Ng1 Ng8 3. Nf3 Nf6 4. Ng1",
            "player_move": "f6g8",
            "pgn_text": '[Event "Style"]\n[Result "*"]\n\n1. e4 e5 *',
            "count": 5,
        },
    )

    body = response.json()
    assert response.status_code == 200
    assert body["is_game_over"] is True
    assert body["outcome"] == "threefold_repetition"
    assert body["winner"] == "draw"
    assert body["status"] == "Threefold Repetition: Draw"
    assert body["player_san"] == "Ng8"
    assert body["bot_move"] is None


def test_play_turn_from_pgn_can_use_precomputed_style_profile(monkeypatch) -> None:
    monkeypatch.setattr("app.api.engine.load_active_style_profile", lambda: None)

    def fake_candidates(
        self: StockfishEngine,
        board: chess.Board,
        *,
        time_limit: float,
        depth: int,
        count: int,
    ) -> tuple[CandidateMove, ...]:
        if count == 3:
            return (
                CandidateMove(
                    rank=1,
                    move=chess.Move.from_uci("g1f3"),
                    san="Nf3",
                    score_cp=20,
                    mate_in=None,
                    pv=(chess.Move.from_uci("g1f3"),),
                ),
            )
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
            "pgn_text": "not a valid game",
            "count": 5,
            "style_side": "black",
            "engine_weight": 1,
            "style_weight": 0,
            "random_weight": 0,
            "style_profile": _style_profile_payload(),
        },
    )

    assert response.status_code == 200
    assert response.json()["bot_move"] == "e7e5"


def test_play_turn_from_pgn_uses_active_style_profile_file(monkeypatch) -> None:
    def fake_candidates(
        self: StockfishEngine,
        board: chess.Board,
        *,
        time_limit: float,
        depth: int,
        count: int,
    ) -> tuple[CandidateMove, ...]:
        if count == 3:
            return (
                CandidateMove(
                    rank=1,
                    move=chess.Move.from_uci("g1f3"),
                    san="Nf3",
                    score_cp=20,
                    mate_in=None,
                    pv=(chess.Move.from_uci("g1f3"),),
                ),
            )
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
    monkeypatch.setattr(
        "app.api.engine.load_active_style_profile",
        lambda: (_style_profile_payload(), "black"),
    )

    response = client.post(
        "/engine/play-turn/from-pgn",
        json={
            "fen": "startpos",
            "player_move": "e2e4",
            "pgn_text": "not a valid game",
            "count": 5,
            "engine_weight": 1,
            "style_weight": 0,
            "random_weight": 0,
        },
    )

    assert response.status_code == 200
    assert response.json()["bot_move"] == "e7e5"


def test_play_turn_from_pgn_auto_selects_active_target_profile_side(monkeypatch) -> None:
    def fake_candidates(
        self: StockfishEngine,
        board: chess.Board,
        *,
        time_limit: float,
        depth: int,
        count: int,
    ) -> tuple[CandidateMove, ...]:
        if count == 3:
            assert board.turn == chess.WHITE
            return (
                CandidateMove(
                    rank=1,
                    move=chess.Move.from_uci("g1f3"),
                    san="Nf3",
                    score_cp=20,
                    mate_in=None,
                    pv=(chess.Move.from_uci("g1f3"),),
                ),
            )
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
    monkeypatch.setattr(
        "app.api.engine.load_active_style_profile",
        lambda: (_style_profile_payload_with_features(), None),
    )

    response = client.post(
        "/engine/play-turn/from-pgn",
        json={
            "fen": "startpos",
            "player_move": "e2e4",
            "pgn_text": "active target player",
            "count": 5,
            "engine_weight": 1,
            "style_weight": 0,
            "random_weight": 0,
        },
    )

    body = response.json()
    assert response.status_code == 200
    assert body["bot_move"] == "e7e5"
    assert body["bot_candidates"][0]["style_side"] == "black"


def test_bot_turn_from_pgn_returns_first_bot_move(monkeypatch) -> None:
    monkeypatch.setattr("app.api.engine.load_active_style_profile", lambda: None)

    def fake_candidates(
        self: StockfishEngine,
        board: chess.Board,
        *,
        time_limit: float,
        depth: int,
        count: int,
    ) -> tuple[CandidateMove, ...]:
        if count == 3:
            assert board.turn == chess.BLACK
            return (
                CandidateMove(
                    rank=1,
                    move=chess.Move.from_uci("e7e5"),
                    san="e5",
                    score_cp=20,
                    mate_in=None,
                    pv=(chess.Move.from_uci("e7e5"),),
                ),
            )
        assert board.turn == chess.WHITE
        return (
            CandidateMove(
                rank=1,
                move=chess.Move.from_uci("e2e4"),
                san="e4",
                score_cp=12,
                mate_in=None,
                pv=(chess.Move.from_uci("e2e4"),),
            ),
        )

    monkeypatch.setattr(StockfishEngine, "candidate_moves", fake_candidates)

    response = client.post(
        "/engine/bot-turn/from-pgn",
        json={
            "fen": "startpos",
            "pgn_text": '[Event "Style"]\n[Result "*"]\n\n1. e4 e5 *',
            "count": 5,
            "engine_weight": 1,
            "style_weight": 0,
            "random_weight": 0,
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body["bot_move"] == "e2e4"
    assert body["bot_san"] == "e4"
    assert body["turn"] == "black"
    assert "e7e5" in body["legal_moves"]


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


def _style_profile_payload_with_features() -> dict[str, object]:
    payload = _style_profile_payload()
    feature = {
        "profile_value": 0.8,
        "weight": 0.9,
        "confidence": 1.0,
        "samples": 8,
    }
    for side in ("white", "black"):
        payload["by_side"][side]["features"] = {
            "king_attack": feature,
            "piece_activity": feature,
        }
    return payload
