from collections import Counter
from dataclasses import asdict, dataclass, field

import chess

from app.services.pgn_importer import GameRecord, PgnImportResult


SIDES = ("white", "black")


@dataclass(frozen=True)
class OpeningProfile:
    first_moves: dict[str, int] = field(default_factory=dict)
    lines: dict[str, int] = field(default_factory=dict)

    def to_dict(self) -> dict[str, dict[str, int]]:
        return {
            "first_moves": self.first_moves,
            "lines": self.lines,
        }


@dataclass(frozen=True)
class CastlingProfile:
    kingside: int = 0
    queenside: int = 0
    uncastled: int = 0
    average_castle_ply: float = 0.0

    def to_dict(self) -> dict[str, float | int]:
        return asdict(self)


@dataclass(frozen=True)
class MoveTendencyProfile:
    played_moves: int = 0
    captures: int = 0
    capture_opportunities: int = 0
    captures_when_available: int = 0
    queen_trades: int = 0

    @property
    def capture_rate(self) -> float:
        if self.played_moves == 0:
            return 0.0
        return self.captures / self.played_moves

    @property
    def capture_when_available_rate(self) -> float:
        if self.capture_opportunities == 0:
            return 0.0
        return self.captures_when_available / self.capture_opportunities

    @property
    def queen_trade_rate(self) -> float:
        if self.played_moves == 0:
            return 0.0
        return self.queen_trades / self.played_moves

    def to_dict(self) -> dict[str, float | int]:
        return {
            "played_moves": self.played_moves,
            "captures": self.captures,
            "capture_opportunities": self.capture_opportunities,
            "captures_when_available": self.captures_when_available,
            "queen_trades": self.queen_trades,
            "capture_rate": self.capture_rate,
            "capture_when_available_rate": self.capture_when_available_rate,
            "queen_trade_rate": self.queen_trade_rate,
        }


@dataclass(frozen=True)
class SideStyleProfile:
    games: int
    opening: OpeningProfile
    castling: CastlingProfile
    tendencies: MoveTendencyProfile

    def to_dict(self) -> dict[str, int | dict[str, object]]:
        return {
            "games": self.games,
            "opening": self.opening.to_dict(),
            "castling": self.castling.to_dict(),
            "tendencies": self.tendencies.to_dict(),
        }


@dataclass(frozen=True)
class StyleProfile:
    games: int
    positions: int
    by_side: dict[str, SideStyleProfile]

    def to_dict(self) -> dict[str, int | dict[str, object]]:
        return {
            "games": self.games,
            "positions": self.positions,
            "by_side": {
                side: profile.to_dict()
                for side, profile in self.by_side.items()
            },
        }


@dataclass
class _SideAccumulator:
    games: int = 0
    first_moves: Counter[str] = field(default_factory=Counter)
    lines: Counter[str] = field(default_factory=Counter)
    kingside_castles: int = 0
    queenside_castles: int = 0
    castle_plies: list[int] = field(default_factory=list)
    played_moves: int = 0
    captures: int = 0
    capture_opportunities: int = 0
    captures_when_available: int = 0
    queen_trades: int = 0


def analyze_style(import_result: PgnImportResult) -> StyleProfile:
    accumulators = {side: _SideAccumulator() for side in SIDES}

    for game in import_result.games:
        _analyze_game(game, accumulators)

    return StyleProfile(
        games=len(import_result.games),
        positions=len(import_result.moves),
        by_side={
            side: _build_side_profile(accumulators[side])
            for side in SIDES
        },
    )


def _analyze_game(
    game: GameRecord,
    accumulators: dict[str, _SideAccumulator],
) -> None:
    for side in SIDES:
        accumulators[side].games += 1

    _record_openings(game, accumulators)

    for record in game.moves:
        board = chess.Board(record.fen)
        move = chess.Move.from_uci(record.move_uci)
        side = record.turn
        accumulator = accumulators[side]

        legal_moves = tuple(board.legal_moves)
        has_capture = any(board.is_capture(candidate) for candidate in legal_moves)
        is_capture = board.is_capture(move)

        accumulator.played_moves += 1
        if has_capture:
            accumulator.capture_opportunities += 1
        if is_capture:
            accumulator.captures += 1
            if has_capture:
                accumulator.captures_when_available += 1
        if _is_queen_trade(board, move):
            accumulator.queen_trades += 1
        if board.is_castling(move):
            _record_castle(accumulator, move, record.ply)


def _record_openings(
    game: GameRecord,
    accumulators: dict[str, _SideAccumulator],
) -> None:
    white_first = _move_san_at_ply(game, 1)
    black_first = _move_san_at_ply(game, 2)
    if white_first:
        accumulators["white"].first_moves[white_first] += 1
    if black_first:
        accumulators["black"].first_moves[black_first] += 1

    first_four = [move.move_san for move in game.moves[:4]]
    if first_four:
        line = " ".join(first_four)
        accumulators["white"].lines[line] += 1
        accumulators["black"].lines[line] += 1


def _move_san_at_ply(game: GameRecord, ply: int) -> str:
    for move in game.moves:
        if move.ply == ply:
            return move.move_san
    return ""


def _record_castle(accumulator: _SideAccumulator, move: chess.Move, ply: int) -> None:
    if chess.square_file(move.to_square) == 6:
        accumulator.kingside_castles += 1
    elif chess.square_file(move.to_square) == 2:
        accumulator.queenside_castles += 1
    accumulator.castle_plies.append(ply)


def _is_queen_trade(board: chess.Board, move: chess.Move) -> bool:
    captured_piece = board.piece_at(move.to_square)
    if captured_piece is None and board.is_en_passant(move):
        captured_piece = chess.Piece(chess.PAWN, not board.turn)

    moving_piece = board.piece_at(move.from_square)
    return (
        captured_piece is not None
        and captured_piece.piece_type == chess.QUEEN
        and moving_piece is not None
        and moving_piece.piece_type == chess.QUEEN
    )


def _build_side_profile(accumulator: _SideAccumulator) -> SideStyleProfile:
    castled_games = accumulator.kingside_castles + accumulator.queenside_castles
    average_castle_ply = (
        sum(accumulator.castle_plies) / len(accumulator.castle_plies)
        if accumulator.castle_plies
        else 0.0
    )

    return SideStyleProfile(
        games=accumulator.games,
        opening=OpeningProfile(
            first_moves=dict(accumulator.first_moves.most_common()),
            lines=dict(accumulator.lines.most_common()),
        ),
        castling=CastlingProfile(
            kingside=accumulator.kingside_castles,
            queenside=accumulator.queenside_castles,
            uncastled=accumulator.games - castled_games,
            average_castle_ply=average_castle_ply,
        ),
        tendencies=MoveTendencyProfile(
            played_moves=accumulator.played_moves,
            captures=accumulator.captures,
            capture_opportunities=accumulator.capture_opportunities,
            captures_when_available=accumulator.captures_when_available,
            queen_trades=accumulator.queen_trades,
        ),
    )
