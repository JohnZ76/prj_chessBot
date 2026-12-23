from datetime import datetime
from io import StringIO
from pathlib import Path
import re
from dataclasses import asdict
from time import perf_counter
from typing import Literal

import chess
import chess.pgn
from fastapi import APIRouter, Form, HTTPException
from pydantic import BaseModel, Field

from app.core.config import settings
from app.services.decision_log import write_decision, export_decisions
from app.services.opening_presets import load_opening_presets
from app.services.opening_report import generate_report
from app.services.pgn_importer import import_pgn_stream
from app.services.stockfish_engine import StockfishEngine, StockfishUnavailableError
from app.services.style_analyzer import (
    CastlingProfile,
    MoveTendencyProfile,
    OpeningProfile,
    SideStyleProfile,
    StyleProfile,
    analyze_style,
)
from app.services.style_features import StyleFeatureProfile
from app.services.style_profile_storage import load_active_style_profile
from app.services.style_selector import ScoredStyleMove, StyleSide, StyleWeights, score_style_moves

router = APIRouter(prefix="/engine", tags=["engine"])


class BestMoveRequest(BaseModel):
    game_id: str | None = Field(default=None, pattern=r"^[A-Za-z0-9_-]{1,80}$")
    fen: str = Field(
        default="startpos",
        description='Use "startpos" or a valid FEN position.',
    )
    time_limit: float | None = Field(default=None, gt=0, le=10)
    depth: int | None = Field(default=None, ge=1, le=30)
    skill_level: int | None = Field(default=None, ge=0, le=20)


class CandidateMovesRequest(BestMoveRequest):
    count: int = Field(default=5, ge=5, le=10)


class OpeningProfileRequest(BaseModel):
    first_moves: dict[str, int] = Field(default_factory=dict)
    lines: dict[str, int] = Field(default_factory=dict)


class CastlingProfileRequest(BaseModel):
    kingside: int = Field(default=0, ge=0)
    queenside: int = Field(default=0, ge=0)
    uncastled: int = Field(default=0, ge=0)
    average_castle_ply: float = Field(default=0.0, ge=0)


class MoveTendencyProfileRequest(BaseModel):
    played_moves: int = Field(default=0, ge=0)
    captures: int = Field(default=0, ge=0)
    capture_opportunities: int = Field(default=0, ge=0)
    captures_when_available: int = Field(default=0, ge=0)
    queen_trades: int = Field(default=0, ge=0)


class StyleFeatureProfileRequest(BaseModel):
    profile_value: float = Field(ge=0, le=1)
    weight: float = Field(ge=0)
    confidence: float = Field(ge=0, le=1)
    samples: int = Field(default=0, ge=0)


class SideStyleProfileRequest(BaseModel):
    games: int = Field(default=0, ge=0)
    opening: OpeningProfileRequest = Field(default_factory=OpeningProfileRequest)
    castling: CastlingProfileRequest = Field(default_factory=CastlingProfileRequest)
    tendencies: MoveTendencyProfileRequest = Field(default_factory=MoveTendencyProfileRequest)
    features: dict[str, StyleFeatureProfileRequest] = Field(default_factory=dict)


class StyleProfileRequest(BaseModel):
    games: int = Field(default=0, ge=0)
    positions: int = Field(default=0, ge=0)
    by_side: dict[str, SideStyleProfileRequest]


class StyleMoveRequest(CandidateMovesRequest):
    style_profile: StyleProfileRequest
    style_side: Literal["auto", "white", "black"] = "auto"
    engine_weight: float = Field(default=0.65, ge=0, le=1)
    style_weight: float = Field(default=0.30, ge=0, le=1)
    random_weight: float = Field(default=0.05, ge=0, le=1)
    random_seed: int | None = None


class PlayerMoveRequest(BaseModel):
    fen: str = "startpos"
    played_pgn_text: str = ""
    player_move: str = Field(min_length=4, max_length=5)


class PlayTurnFromPgnRequest(CandidateMovesRequest):
    player_move: str = Field(min_length=4, max_length=5, description="Player move in UCI notation.")
    pgn_text: str = Field(min_length=1)
    played_pgn_text: str = ""
    engine_style: bool = False
    style_profile: StyleProfileRequest | None = None
    style_side: Literal["auto", "white", "black"] = "auto"
    engine_weight: float = Field(default=0.65, ge=0, le=1)
    style_weight: float = Field(default=0.30, ge=0, le=1)
    random_weight: float = Field(default=0.05, ge=0, le=1)
    random_seed: int | None = None


class BotTurnFromPgnRequest(CandidateMovesRequest):
    pgn_text: str = Field(min_length=1)
    played_pgn_text: str = ""
    engine_weight: float = Field(default=0.65, ge=0, le=1)
    style_weight: float = Field(default=0.30, ge=0, le=1)
    random_weight: float = Field(default=0.05, ge=0, le=1)
    random_seed: int | None = None
    engine_style: bool = False
    style_profile: StyleProfileRequest | None = None
    style_side: Literal["auto", "white", "black"] = "auto"
    previous_fen: str | None = None
    previous_move: str | None = None


class SaveGameRequest(BaseModel):
    game_id: str | None = Field(default=None, pattern=r"^[A-Za-z0-9_-]{1,80}$")
    moves_text: str = Field(min_length=1)
    player_side: Literal["white", "black"]
    target_player_name: str = Field(default="Unknown", min_length=1)
    bot_difficulty: str = ""
    is_game_over: bool = False
    result: str = "*"
    final_status: str = ""
    time_control_minutes: int | None = Field(default=None, ge=1, le=180)
    increment_seconds: int | None = Field(default=None, ge=0, le=180)
    white_remaining_seconds: int | None = Field(default=None, ge=0)
    black_remaining_seconds: int | None = Field(default=None, ge=0)
    best_reply_history: list["BestReplyRecord"] = Field(default_factory=list)


class BestMoveResponse(BaseModel):
    fen: str
    best_move: str
    ponder: str | None = None


class CandidateMoveResponse(BaseModel):
    rank: int
    move: str
    san: str
    score_cp: int | None = None
    mate_in: int | None = None
    pv: list[str]


class CandidateMovesResponse(BaseModel):
    fen: str
    candidates: list[CandidateMoveResponse]


class BestReplyRecord(BaseModel):
    bot_move_number: int = Field(ge=1)
    bot_move: str
    bot_san: str
    fen: str
    side_to_move: Literal["white", "black"]
    human_move_number: int | None = Field(default=None, ge=1)
    human_move: str | None = None
    human_san: str | None = None
    human_score_cp: int | None = None
    human_mate_in: int | None = None
    human_pv: list[str] = Field(default_factory=list)
    human_rank: int | None = Field(default=None, ge=1)
    candidates: list[CandidateMoveResponse] = Field(default_factory=list)


class PlayerMoveAnalysisResponse(BaseModel):
    move_number: int = Field(ge=1)
    move: str
    san: str
    score_cp: int | None = None
    mate_in: int | None = None
    pv: list[str] = Field(default_factory=list)


class FeatureScoreResponse(BaseModel):
    name: str
    profile_value: float
    candidate_value: float
    weight: float
    profile_confidence: float
    candidate_confidence: float
    effective_weight: float
    match_score: float
    contribution: float
    reason: str = ""


class ScoredStyleMoveResponse(CandidateMoveResponse):
    style_side: str
    engine_score: float
    style_score: float
    random_score: float
    final_score: float
    style_features: list[FeatureScoreResponse] = Field(default_factory=list)


class StyleMoveResponse(BaseModel):
    fen: str
    style_side: str
    selected_move: str
    selected_san: str
    selected_rank: int
    candidates: list[ScoredStyleMoveResponse]


class StyleMoveFromPgnResponse(StyleMoveResponse):
    style_profile: dict[str, object]


class GameStateResponse(BaseModel):
    fen: str
    turn: Literal["white", "black"]
    legal_moves: list[str]
    is_check: bool
    is_game_over: bool
    outcome: str | None = None
    winner: Literal["white", "black", "draw"] | None = None
    status: str


class PlayerMoveResponse(GameStateResponse):
    player_move: str
    player_san: str
    player_move_number: int


class PlayTurnFromPgnResponse(GameStateResponse):
    player_move: str
    player_san: str
    player_move_analysis: PlayerMoveAnalysisResponse | None = None
    bot_move: str | None = None
    bot_san: str | None = None
    bot_candidates: list[ScoredStyleMoveResponse] = Field(default_factory=list)
    opponent_best_replies: BestReplyRecord | None = None
    style_profile: dict[str, object]


class BotTurnFromPgnResponse(GameStateResponse):
    player_move_analysis: PlayerMoveAnalysisResponse | None = None
    bot_move: str | None = None
    bot_san: str | None = None
    bot_candidates: list[ScoredStyleMoveResponse] = Field(default_factory=list)
    opponent_best_replies: BestReplyRecord | None = None
    style_profile: dict[str, object]


class SaveGameResponse(BaseModel):
    saved_path: str
    result: str
    pgn_text: str
    best_replies_path: str | None = None
    decision_log_path: str | None = None


class OpeningRequest(BaseModel):
    moves_text: str = Field(default="", max_length=20000)
    player_side: Literal["white", "black"] = "white"


class OpeningReportRequest(BaseModel):
    fen: str = Field(max_length=200)
    played_pgn_text: str = Field(default="", max_length=20000)
    preset_pgn_text: str = Field(default="", max_length=20000)
    player_side: Literal["white", "black"]


@router.post("/opening-report")
def opening_report(request: OpeningReportRequest) -> dict:
    played = prepare_opening(OpeningRequest(moves_text=request.played_pgn_text))
    preset = prepare_opening(OpeningRequest(moves_text=request.preset_pgn_text))
    moves = [item["uci"] for item in played["moves"]]
    prefix = [item["uci"] for item in preset["moves"]]
    if moves[:len(prefix)] != prefix or len(moves) < len(prefix):
        raise HTTPException(422, "预设步骤与本局棋谱起点不一致。")
    if len(moves) > 400:
        raise HTTPException(422, "第一版报告最多分析 200 回合。")
    if played["fen"] != _board_from_fen(request.fen).fen():
        raise HTTPException(422, "棋谱与当前局面不一致，请重新开始本局后重试。")
    board = chess.Board()
    for move in moves:
        board.push_uci(move)
    try:
        return generate_report(board, len(prefix), request.player_side == "white", settings.stockfish_path)
    except StockfishUnavailableError as exc:
        raise HTTPException(503, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@router.get("/opening-presets")
def opening_presets() -> dict:
    def validate(moves: str) -> object:
        try:
            return prepare_opening(OpeningRequest(moves_text=moves))
        except HTTPException as exc:
            raise ValueError(exc.detail) from exc

    return load_opening_presets(validate)


@router.post("/opening")
def prepare_opening(request: OpeningRequest) -> dict:
    """Validate every SAN token before exposing a playable opening position."""
    text = request.moves_text.strip()
    if re.search(r'\[\s*(FEN|SetUp)\b', text, re.I):
        raise HTTPException(422, "指定开局必须从标准初始局面开始。")
    text = re.sub(r'\[[^\]]*\]', ' ', text)
    text = re.sub(r'\{[^}]*\}|;[^\n]*', ' ', text)
    text = re.sub(r'\d+\.(?:\.\.)?', ' ', text)
    board = chess.Board()
    moves = []
    frames = []
    ended = False
    for token in text.split():
        if token in {"*", "1-0", "0-1", "1/2-1/2"}:
            ended = True
            continue
        if re.fullmatch(r'\$\d+|[!?]+', token):
            continue
        side = "white" if board.turn else "black"
        label = f"第 {board.fullmove_number} 回合{'白方' if board.turn else '黑方'}"
        if ended or _is_game_finished(board):
            raise HTTPException(422, f"{label}：终局后不能继续输入步骤（{token}）。")
        try:
            move = board.parse_san(token.rstrip('!?'))
            if move not in board.legal_moves:
                raise ValueError("Illegal move")
        except ValueError as exc:
            raise HTTPException(422, f"{label}的 {token} 不合法，请使用 SAN 棋谱格式。") from exc
        moves.append({"side": side, "san": board.san(move), "uci": move.uci()})
        board.push(move)
        frames.append(_game_state(board).model_dump())
    if request.moves_text.strip() and not moves:
        raise HTTPException(422, "没有找到开局步骤，例如：1. e4 e5 2. Nf3 Nc6")
    state = _game_state(board)
    return {**state.model_dump(), "moves": moves, "frames": frames,
            "next_actor": "finished" if state.is_game_over else
                ("human" if state.turn == request.player_side else "bot")}


def _board_from_fen(fen: str) -> chess.Board:
    if fen == "startpos":
        return chess.Board()

    try:
        return chess.Board(fen)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=f"Invalid FEN: {exc}") from exc


def _board_from_fen_and_history(fen: str, played_pgn_text: str = "") -> chess.Board:
    board = _board_from_fen(fen)
    played_pgn_text = played_pgn_text.strip()
    if not played_pgn_text:
        return board

    game = chess.pgn.read_game(StringIO(played_pgn_text))
    if game is None:
        raise HTTPException(status_code=422, detail="Played PGN did not contain a valid game.")

    history_board = game.board()
    try:
        for move in game.mainline_moves():
            history_board.push(move)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=f"Invalid played PGN: {exc}") from exc

    if history_board.fen() != board.fen():
        raise HTTPException(status_code=422, detail="Played PGN history does not match the current FEN.")

    return history_board


def _move_from_uci(move_text: str) -> chess.Move:
    try:
        return chess.Move.from_uci(move_text.strip().lower())
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=f"Invalid move: {move_text}") from exc


def _is_game_finished(board: chess.Board) -> bool:
    return board.is_game_over(claim_draw=False) or board.is_repetition(3)


def _game_state(board: chess.Board) -> GameStateResponse:
    if board.is_repetition(3):
        return GameStateResponse(
            fen=board.fen(),
            turn="white" if board.turn == chess.WHITE else "black",
            legal_moves=[move.uci() for move in board.legal_moves],
            is_check=board.is_check(),
            is_game_over=True,
            outcome="threefold_repetition",
            winner="draw",
            status="Threefold Repetition: Draw",
        )

    outcome = board.outcome(claim_draw=False)
    winner: Literal["white", "black", "draw"] | None = None
    if outcome is not None:
        if outcome.winner is None:
            winner = "draw"
        else:
            winner = "white" if outcome.winner == chess.WHITE else "black"

    status = "White to move" if board.turn == chess.WHITE else "Black to move"
    if outcome is not None:
        status = outcome.termination.name.replace("_", " ").title()
        if winner in {"white", "black"}:
            status = f"{status}: {winner.title()} wins"
        else:
            status = f"{status}: Draw"
    elif board.is_check():
        checked = "White" if board.turn == chess.WHITE else "Black"
        status = f"{checked} is in check"

    return GameStateResponse(
        fen=board.fen(),
        turn="white" if board.turn == chess.WHITE else "black",
        legal_moves=[move.uci() for move in board.legal_moves],
        is_check=board.is_check(),
        is_game_over=outcome is not None,
        outcome=outcome.termination.name.lower() if outcome is not None else None,
        winner=winner,
        status=status,
    )


def _to_style_profile(profile: StyleProfileRequest) -> StyleProfile:
    missing_sides = {"white", "black"} - set(profile.by_side)
    if missing_sides:
        missing = ", ".join(sorted(missing_sides))
        raise HTTPException(status_code=422, detail=f"Missing style side profile: {missing}")

    return StyleProfile(
        games=profile.games,
        positions=profile.positions,
        by_side={
            side: SideStyleProfile(
                games=side_profile.games,
                opening=OpeningProfile(
                    first_moves=side_profile.opening.first_moves,
                    lines=side_profile.opening.lines,
                ),
                castling=CastlingProfile(
                    kingside=side_profile.castling.kingside,
                    queenside=side_profile.castling.queenside,
                    uncastled=side_profile.castling.uncastled,
                    average_castle_ply=side_profile.castling.average_castle_ply,
                ),
                tendencies=MoveTendencyProfile(
                    played_moves=side_profile.tendencies.played_moves,
                    captures=side_profile.tendencies.captures,
                    capture_opportunities=side_profile.tendencies.capture_opportunities,
                    captures_when_available=side_profile.tendencies.captures_when_available,
                    queen_trades=side_profile.tendencies.queen_trades,
                ),
                features={
                    name: StyleFeatureProfile(
                        profile_value=feature.profile_value,
                        weight=feature.weight,
                        confidence=feature.confidence,
                        samples=feature.samples,
                    )
                    for name, feature in side_profile.features.items()
                },
            )
            for side, side_profile in profile.by_side.items()
        },
    )


def _to_style_profile_from_dict(profile: dict[str, object]) -> StyleProfile:
    return _to_style_profile(StyleProfileRequest.model_validate(profile))


def _profile_for_request(
    pgn_text: str,
    request_profile: StyleProfileRequest | None = None,
    *,
    engine_style: bool = False,
) -> tuple[StyleProfile, Literal["white", "black"] | None]:
    if engine_style:
        return _to_style_profile(StyleProfileRequest(by_side={
            "white": SideStyleProfileRequest(), "black": SideStyleProfileRequest(),
        })), None
    active_profile = load_active_style_profile()
    if active_profile is not None:
        profile_dict, active_style_side = active_profile
        return _to_style_profile_from_dict(profile_dict), active_style_side

    if request_profile is not None:
        return _to_style_profile(request_profile), None

    import_result = import_pgn_stream(StringIO(pgn_text))
    if import_result.stats.games == 0:
        raise HTTPException(status_code=422, detail="PGN did not contain any games.")
    return analyze_style(import_result), None


def _safe_filename_part(value: str, fallback: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_-]+", "_", value.strip()).strip("_")
    return cleaned or fallback


def _normalize_result(result: str, is_game_over: bool, final_status: str = "") -> str:
    result = result.strip()
    if result in {"1-0", "0-1", "1/2-1/2"}:
        return result

    if is_game_over:
        status = final_status.lower()
        if "white wins" in status:
            return "1-0"
        if "black wins" in status:
            return "0-1"
        if "draw" in status or "stalemate" in status:
            return "1/2-1/2"

    return "*"


def _pgn_headers(request: SaveGameRequest, saved_at: datetime, result: str) -> list[str]:
    target_player = request.target_player_name.strip() or "Unknown"
    if request.player_side == "white":
        white = "Human"
        black = f"Bot_{target_player}"
    else:
        white = f"Bot_{target_player}"
        black = "Human"

    headers = [
        '[Event "ChessBot game"]',
        '[Site "?"]',
        f'[Date "{saved_at:%Y.%m.%d}"]',
        '[Round "?"]',
        f'[White "{white}"]',
        f'[Black "{black}"]',
        f'[TargetSide "{"b" if request.player_side == "white" else "w"}"]',
        f'[Result "{result}"]',
    ]
    if request.time_control_minutes is not None:
        initial_seconds = request.time_control_minutes * 60
        increment_seconds = request.increment_seconds or 0
        headers.extend(
            [
                f'[TimeControl "{initial_seconds}+{increment_seconds}"]',
                f'[InitialTimeMinutes "{request.time_control_minutes}"]',
                f'[IncrementSeconds "{increment_seconds}"]',
            ]
        )
    if request.bot_difficulty.strip():
        headers.append(f'[BotDifficulty "{_escape_pgn_header_value(request.bot_difficulty.strip())}"]')
    if request.white_remaining_seconds is not None:
        headers.append(f'[WhiteRemainingTime "{_format_clock_seconds(request.white_remaining_seconds)}"]')
    if request.black_remaining_seconds is not None:
        headers.append(f'[BlackRemainingTime "{_format_clock_seconds(request.black_remaining_seconds)}"]')
    return headers


def _moves_text_with_result(moves_text: str, result: str) -> str:
    moves_text = re.sub(r"\s+(1-0|0-1|1/2-1/2|\*)\s*$", "", moves_text.strip())
    return f"{moves_text} {result}"


def _escape_pgn_header_value(value: str) -> str:
    return value.replace("\\", "\\\\").replace('"', '\\"')


def _format_clock_seconds(total_seconds: int) -> str:
    total_seconds = max(0, total_seconds)
    hours = total_seconds // 3600
    minutes = (total_seconds % 3600) // 60
    seconds = total_seconds % 60
    return f"{hours:02d}:{minutes:02d}:{seconds:02d}"


def _to_candidate_response(candidate) -> CandidateMoveResponse:
    return CandidateMoveResponse(
        rank=candidate.rank,
        move=candidate.move.uci(),
        san=candidate.san,
        score_cp=candidate.score_cp,
        mate_in=candidate.mate_in,
        pv=[move.uci() for move in candidate.pv],
    )


def _engine_best_move(
    engine: StockfishEngine,
    board: chess.Board,
    *,
    time_limit: float,
    depth: int,
    skill_level: int | None,
):
    kwargs = {
        "time_limit": time_limit,
        "depth": depth,
    }
    if skill_level is not None:
        kwargs["skill_level"] = skill_level
    return engine.best_move(board, **kwargs)


def _engine_candidate_moves(
    engine: StockfishEngine,
    board: chess.Board,
    *,
    time_limit: float,
    depth: int,
    count: int,
    skill_level: int | None,
):
    kwargs = {
        "time_limit": time_limit,
        "depth": depth,
        "count": count,
    }
    if skill_level is not None:
        kwargs["skill_level"] = skill_level
    return engine.candidate_moves(board, **kwargs)


def _best_reply_record(
    board: chess.Board,
    *,
    bot_move_number: int,
    bot_move: str,
    bot_san: str,
    time_limit: float | None,
    depth: int | None,
) -> BestReplyRecord | None:
    if _is_game_finished(board):
        return None

    engine = StockfishEngine(settings.stockfish_path)
    try:
        candidates = _engine_candidate_moves(
            engine,
            board,
            time_limit=time_limit or settings.stockfish_time_limit,
            depth=depth or settings.stockfish_depth,
            count=3,
            skill_level=None,
        )
    except StockfishUnavailableError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    if not candidates:
        return None

    return BestReplyRecord(
        bot_move_number=bot_move_number,
        bot_move=bot_move,
        bot_san=bot_san,
        fen=board.fen(),
        side_to_move="white" if board.turn == chess.WHITE else "black",
        candidates=[_to_candidate_response(candidate) for candidate in candidates[:3]],
    )


def _player_move_analysis(
    board: chess.Board,
    move: chess.Move,
    *,
    time_limit: float | None,
    depth: int | None,
) -> PlayerMoveAnalysisResponse:
    engine = StockfishEngine(settings.stockfish_path)
    try:
        analysis = engine.analyze_move(
            board,
            move,
            time_limit=time_limit or settings.stockfish_time_limit,
            depth=depth or settings.stockfish_depth,
        )
    except StockfishUnavailableError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    return PlayerMoveAnalysisResponse(
        move_number=board.fullmove_number,
        move=analysis.move.uci(),
        san=analysis.san,
        score_cp=analysis.score_cp,
        mate_in=analysis.mate_in,
        pv=[move.uci() for move in analysis.pv],
    )


def _format_best_reply_history(records: list[BestReplyRecord]) -> str:
    lines = [
        "ChessBot opponent best replies",
        "Generated when the PGN game was saved.",
        "",
    ]

    for record in records:
        human_move_number = record.human_move_number or record.bot_move_number
        human_san = record.human_san or "not played before save"
        human_move = record.human_move or "-"
        lines.extend(
            [
                f"Human move {human_move_number}: {human_san} ({human_move})",
                f"FEN (before human move): {record.fen}",
                f"Opponent to move: {record.side_to_move.title()}",
            ]
        )
        if record.human_move is None:
            lines.extend(
                [
                    "Human move engine score: not played before save",
                    "Actual move rank: not played before save",
                    "",
                    "Engine best replies:",
                ]
            )
        else:
            lines.extend(
                [
                    f"Human move engine score: {_format_score(record.human_score_cp, record.human_mate_in)}",
                    f"Actual move rank: {record.human_rank if record.human_rank is not None else 'outside top 3'}",
                    "",
                    "Engine best replies:",
                ]
            )
        if not record.candidates:
            lines.append("No candidate replies were recorded.")
        for candidate in record.candidates:
            pv = " ".join(candidate.pv) if candidate.pv else "-"
            lines.append(
                f"{candidate.rank}. {candidate.san} ({candidate.move}) "
                f"score {_format_score(candidate.score_cp, candidate.mate_in)} pv {pv}"
            )
        lines.append("")

    return "\n".join(lines).rstrip() + "\n"


def _format_score(score_cp: int | None, mate_in: int | None) -> str:
    if mate_in is not None:
        return f"mate {mate_in}"
    if score_cp is not None:
        return f"{score_cp:+d} cp"
    return "-"


def _score_style_move(
    board: chess.Board,
    profile: StyleProfile,
    *,
    count: int,
    time_limit: float | None,
    depth: int | None,
    skill_level: int | None,
    weights: StyleWeights,
    engine_style: bool = False,
    style_side: StyleSide,
    random_seed: int | None,
    game_id: str | None = None,
) -> StyleMoveResponse:
    started = perf_counter()
    engine = StockfishEngine(settings.stockfish_path)
    skill_limited = skill_level is not None and skill_level < 20

    try:
        if skill_limited:
            candidates = engine.sampled_candidates(
                board,
                time_limit=time_limit or settings.stockfish_time_limit,
                depth=depth or settings.stockfish_depth,
                skill_level=skill_level,
            )
        else:
            candidates = _engine_candidate_moves(
                engine,
                board,
                time_limit=time_limit or settings.stockfish_time_limit,
                depth=depth or settings.stockfish_depth,
                count=count,
                skill_level=skill_level,
            )
    except StockfishUnavailableError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    if not candidates:
        raise HTTPException(status_code=409, detail="Stockfish did not return candidate moves.")

    raw_candidates = candidates
    if engine_style and skill_limited:
        # Keep the first native skill-level reply, without style reranking.
        candidates = candidates[:1]

    scored = score_style_moves(
        board,
        candidates,
        profile,
        weights=weights,
        style_side=style_side,
        random_seed=random_seed,
        style_only=skill_limited and not engine_style,
    )
    selected = scored[0]
    style_only = skill_limited and not engine_style
    mode = "first_native_reply" if engine_style and skill_limited else "style_only" if style_only else "weighted"
    write_decision(
        board=board, engine=engine, candidates=raw_candidates, scored=scored,
        profile=profile, game_id=game_id, mode=mode, elapsed=perf_counter() - started,
        parameters={"count": count, "time_limit": time_limit or settings.stockfish_time_limit,
                    "depth": depth or settings.stockfish_depth, "skill_level": skill_level,
                    "engine_style": engine_style, "style_side": style_side,
                    "resolved_style_side": selected.style_side, "random_seed": random_seed,
                    "requested_weights": asdict(weights),
                    "effective_weights": asdict(StyleWeights(0, 1, 0) if style_only else weights.normalized())},
    )

    return StyleMoveResponse(
        fen=board.fen(),
        style_side=selected.style_side,
        selected_move=selected.candidate.move.uci(),
        selected_san=selected.candidate.san,
        selected_rank=selected.candidate.rank,
        candidates=[
            _to_scored_style_response(item)
            for item in scored
        ],
    )


@router.get("/status")
def engine_status() -> dict[str, str | bool]:
    engine = StockfishEngine(settings.stockfish_path)
    return {
        "configured": bool(settings.stockfish_path),
        "available": engine.is_available(),
        "path": str(settings.stockfish_path) if settings.stockfish_path else "",
    }


@router.post("/best-move", response_model=BestMoveResponse)
def best_move(request: BestMoveRequest) -> BestMoveResponse:
    board = _board_from_fen(request.fen)
    engine = StockfishEngine(settings.stockfish_path)

    try:
        result = _engine_best_move(
            engine,
            board,
            time_limit=request.time_limit or settings.stockfish_time_limit,
            depth=request.depth or settings.stockfish_depth,
            skill_level=request.skill_level,
        )
    except StockfishUnavailableError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    if result.move is None:
        raise HTTPException(status_code=409, detail="Stockfish did not return a move.")

    return BestMoveResponse(
        fen=board.fen(),
        best_move=result.move.uci(),
        ponder=result.ponder.uci() if result.ponder else None,
    )


@router.post("/candidates", response_model=CandidateMovesResponse)
def candidate_moves(request: CandidateMovesRequest) -> CandidateMovesResponse:
    board = _board_from_fen(request.fen)
    engine = StockfishEngine(settings.stockfish_path)

    try:
        candidates = _engine_candidate_moves(
            engine,
            board,
            time_limit=request.time_limit or settings.stockfish_time_limit,
            depth=request.depth or settings.stockfish_depth,
            count=request.count,
            skill_level=request.skill_level,
        )
    except StockfishUnavailableError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    if not candidates:
        raise HTTPException(status_code=409, detail="Stockfish did not return candidate moves.")

    return CandidateMovesResponse(
        fen=board.fen(),
        candidates=[
            _to_candidate_response(candidate)
            for candidate in candidates
        ],
    )


@router.post("/style-move", response_model=StyleMoveResponse)
def style_move(request: StyleMoveRequest) -> StyleMoveResponse:
    board = _board_from_fen(request.fen)
    return _score_style_move(
        board,
        _to_style_profile(request.style_profile),
        count=request.count,
        time_limit=request.time_limit,
        depth=request.depth,
        skill_level=request.skill_level,
        weights=StyleWeights(
            engine=request.engine_weight,
            style=request.style_weight,
            randomness=request.random_weight,
        ),
        style_side=request.style_side,
        random_seed=request.random_seed,
        **({"game_id": request.game_id} if request.game_id else {}),
    )


@router.post("/style-move/from-pgn", response_model=StyleMoveFromPgnResponse)
def style_move_from_pgn(
    pgn_text: str = Form(..., min_length=1),
    fen: str = Form(default="startpos"),
    count: int = Form(default=5, ge=5, le=10),
    time_limit: float | None = Form(default=None, gt=0, le=10),
    depth: int | None = Form(default=None, ge=1, le=30),
    skill_level: int | None = Form(default=None, ge=0, le=20),
    style_side: Literal["auto", "white", "black"] = Form(default="auto"),
    engine_weight: float = Form(default=0.65, ge=0, le=1),
    style_weight: float = Form(default=0.30, ge=0, le=1),
    random_weight: float = Form(default=0.05, ge=0, le=1),
    random_seed: int | None = Form(default=None),
) -> StyleMoveFromPgnResponse:
    import_result = import_pgn_stream(StringIO(pgn_text))
    if import_result.stats.games == 0:
        raise HTTPException(status_code=422, detail="PGN did not contain any games.")

    profile = analyze_style(import_result)
    response = _score_style_move(
        _board_from_fen(fen),
        profile,
        count=count,
        time_limit=time_limit,
        depth=depth,
        skill_level=skill_level,
        weights=StyleWeights(
            engine=engine_weight,
            style=style_weight,
            randomness=random_weight,
        ),
        style_side=style_side,
        random_seed=random_seed,
    )

    return StyleMoveFromPgnResponse(
        fen=response.fen,
        style_side=response.style_side,
        selected_move=response.selected_move,
        selected_san=response.selected_san,
        selected_rank=response.selected_rank,
        candidates=response.candidates,
        style_profile=profile.to_dict(),
    )


@router.post("/player-move", response_model=PlayerMoveResponse)
def accept_player_move(request: PlayerMoveRequest) -> PlayerMoveResponse:
    """Acknowledge a legal human move without doing any engine work."""
    board = _board_from_fen_and_history(request.fen, request.played_pgn_text)
    if _is_game_finished(board):
        raise HTTPException(409, "Game is already over.")
    move = _move_from_uci(request.player_move)
    if move not in board.legal_moves:
        raise HTTPException(422, f"Illegal move: {request.player_move}")
    san, number = board.san(move), board.fullmove_number
    board.push(move)
    return PlayerMoveResponse(
        **_game_state(board).model_dump(),
        player_move=move.uci(), player_san=san, player_move_number=number,
    )


@router.post("/play-turn/from-pgn", response_model=PlayTurnFromPgnResponse)
def play_turn_from_pgn(request: PlayTurnFromPgnRequest) -> PlayTurnFromPgnResponse:
    board = _board_from_fen_and_history(request.fen, request.played_pgn_text)
    if _is_game_finished(board):
        raise HTTPException(status_code=409, detail="Game is already over.")

    player_move = _move_from_uci(request.player_move)
    if player_move not in board.legal_moves:
        raise HTTPException(status_code=422, detail=f"Illegal move: {request.player_move}")

    player_move_analysis = _player_move_analysis(
        board,
        player_move,
        time_limit=request.time_limit,
        depth=request.depth,
    )
    player_san = board.san(player_move)
    board.push(player_move)

    profile, active_style_side = _profile_for_request(
        request.pgn_text, request.style_profile,
        **({"engine_style": True} if request.engine_style else {}),
    )
    bot_candidates: list[ScoredStyleMoveResponse] = []
    bot_move_uci: str | None = None
    bot_san: str | None = None
    opponent_best_replies: BestReplyRecord | None = None

    if not _is_game_finished(board):
        bot_response = _score_style_move(
            board,
            profile,
            count=request.count,
            time_limit=request.time_limit,
            depth=request.depth,
            skill_level=request.skill_level,
            engine_style=request.engine_style,
            weights=StyleWeights(
                engine=request.engine_weight,
                style=request.style_weight,
                randomness=request.random_weight,
            ),
            style_side=active_style_side or request.style_side,
            random_seed=request.random_seed,
            **({"game_id": request.game_id} if request.game_id else {}),
        )
        bot_move = chess.Move.from_uci(bot_response.selected_move)
        bot_move_number = board.fullmove_number
        bot_move_uci = bot_response.selected_move
        bot_san = bot_response.selected_san
        bot_candidates = bot_response.candidates
        board.push(bot_move)
        opponent_best_replies = _best_reply_record(
            board,
            bot_move_number=bot_move_number,
            bot_move=bot_move_uci,
            bot_san=bot_san,
            time_limit=request.time_limit,
            depth=request.depth,
        )

    state = _game_state(board)
    return PlayTurnFromPgnResponse(
        fen=state.fen,
        turn=state.turn,
        legal_moves=state.legal_moves,
        is_check=state.is_check,
        is_game_over=state.is_game_over,
        outcome=state.outcome,
        winner=state.winner,
        status=state.status,
        player_move=player_move.uci(),
        player_san=player_san,
        player_move_analysis=player_move_analysis,
        bot_move=bot_move_uci,
        bot_san=bot_san,
        bot_candidates=bot_candidates,
        opponent_best_replies=opponent_best_replies,
        style_profile=profile.to_dict(),
    )


@router.post("/bot-turn/from-pgn", response_model=BotTurnFromPgnResponse)
def bot_turn_from_pgn(request: BotTurnFromPgnRequest) -> BotTurnFromPgnResponse:
    board = _board_from_fen_and_history(request.fen, request.played_pgn_text)
    if _is_game_finished(board):
        raise HTTPException(status_code=409, detail="Game is already over.")

    player_analysis = None
    if (request.previous_fen is None) != (request.previous_move is None):
        raise HTTPException(422, "Previous FEN and move must be supplied together.")
    if request.previous_fen is not None:
        previous = _board_from_fen(request.previous_fen)
        move = _move_from_uci(request.previous_move)
        if move not in previous.legal_moves:
            raise HTTPException(422, "Previous player move is illegal.")
        after = previous.copy()
        after.push(move)
        if after.fen() != board.fen():
            raise HTTPException(422, "Previous player move does not match the current position.")
        player_analysis = _player_move_analysis(
            previous, move, time_limit=request.time_limit, depth=request.depth,
        )

    profile, active_style_side = _profile_for_request(
        request.pgn_text, request.style_profile,
        **({"engine_style": True} if request.engine_style else {}),
    )
    bot_response = _score_style_move(
        board,
        profile,
        count=request.count,
        time_limit=request.time_limit,
        depth=request.depth,
        skill_level=request.skill_level,
        engine_style=request.engine_style,
        weights=StyleWeights(
            engine=request.engine_weight,
            style=request.style_weight,
            randomness=request.random_weight,
        ),
        style_side=active_style_side or request.style_side,
        random_seed=request.random_seed,
        **({"game_id": request.game_id} if request.game_id else {}),
    )
    bot_move = chess.Move.from_uci(bot_response.selected_move)
    bot_move_number = board.fullmove_number
    board.push(bot_move)
    opponent_best_replies = _best_reply_record(
        board,
        bot_move_number=bot_move_number,
        bot_move=bot_response.selected_move,
        bot_san=bot_response.selected_san,
        time_limit=request.time_limit,
        depth=request.depth,
    )
    state = _game_state(board)

    return BotTurnFromPgnResponse(
        player_move_analysis=player_analysis,
        fen=state.fen,
        turn=state.turn,
        legal_moves=state.legal_moves,
        is_check=state.is_check,
        is_game_over=state.is_game_over,
        outcome=state.outcome,
        winner=state.winner,
        status=state.status,
        bot_move=bot_response.selected_move,
        bot_san=bot_response.selected_san,
        bot_candidates=bot_response.candidates,
        opponent_best_replies=opponent_best_replies,
        style_profile=profile.to_dict(),
    )


@router.post("/games/save", response_model=SaveGameResponse)
def save_game(request: SaveGameRequest) -> SaveGameResponse:
    saved_at = datetime.now()
    result = _normalize_result(request.result, request.is_game_over, request.final_status)
    target_player = _safe_filename_part(request.target_player_name, "Unknown")
    player_side = _safe_filename_part(request.player_side, "side")
    save_dir = Path("game_history") / saved_at.strftime("%Y%m%d")
    save_dir.mkdir(parents=True, exist_ok=True)
    save_path = save_dir / f"{target_player}_{player_side}_{saved_at:%Y%m%d_%H%M%S}.pgn"

    moves_text = _moves_text_with_result(request.moves_text, result)

    pgn_lines = _pgn_headers(request, saved_at, result)
    if request.game_id:
        pgn_lines.append(f'[ChessBotGameId "{request.game_id}"]')
    if request.final_status:
        pgn_lines.append(f'[Termination "{request.final_status.strip()}"]')
    pgn_lines.extend(["", moves_text, ""])
    pgn_text = "\n".join(pgn_lines)
    save_path.write_text(pgn_text, encoding="utf-8")

    best_replies_path: Path | None = None
    if request.best_reply_history:
        best_replies_path = save_path.with_name(f"{save_path.stem}_best_replies.txt")
        best_replies_path.write_text(
            _format_best_reply_history(request.best_reply_history),
            encoding="utf-8",
        )

    decision_log_path = export_decisions(request.game_id, save_path)
    return SaveGameResponse(
        decision_log_path=decision_log_path,
        saved_path=str(save_path),
        result=result,
        pgn_text=pgn_text,
        best_replies_path=str(best_replies_path) if best_replies_path is not None else None,
    )


def _to_scored_style_response(scored: ScoredStyleMove) -> ScoredStyleMoveResponse:
    candidate = scored.candidate
    style_features = []
    if scored.style_report is not None:
        style_features = [
            FeatureScoreResponse(**feature.to_dict())
            for feature in scored.style_report.feature_scores
        ]

    return ScoredStyleMoveResponse(
        rank=candidate.rank,
        move=candidate.move.uci(),
        san=candidate.san,
        score_cp=candidate.score_cp,
        mate_in=candidate.mate_in,
        pv=[move.uci() for move in candidate.pv],
        style_side=scored.style_side,
        engine_score=scored.engine_score,
        style_score=scored.style_score,
        random_score=scored.random_score,
        final_score=scored.final_score,
        style_features=style_features,
    )
