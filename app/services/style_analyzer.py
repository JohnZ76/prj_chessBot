from collections import Counter
from dataclasses import asdict, dataclass, field

import chess

from app.services.pgn_importer import GameRecord, PgnImportResult
from app.services.style_features import (
    FEATURE_SCHEMA_VERSION,
    StyleFeatureProfile,
    clamp01,
)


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
    features: dict[str, StyleFeatureProfile] = field(default_factory=dict)

    def to_dict(self) -> dict[str, int | dict[str, object]]:
        return {
            "games": self.games,
            "opening": self.opening.to_dict(),
            "castling": self.castling.to_dict(),
            "tendencies": self.tendencies.to_dict(),
            "features": {
                name: feature.to_dict()
                for name, feature in self.features.items()
            },
        }


@dataclass(frozen=True)
class StyleProfile:
    games: int
    positions: int
    by_side: dict[str, SideStyleProfile]
    feature_schema_version: str = FEATURE_SCHEMA_VERSION

    def to_dict(self) -> dict[str, int | dict[str, object]]:
        return {
            "games": self.games,
            "positions": self.positions,
            "feature_schema_version": self.feature_schema_version,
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
    checks: int = 0
    center_control_total: float = 0.0
    center_control_samples: int = 0
    king_attack_total: float = 0.0
    king_attack_samples: int = 0
    piece_activity_total: float = 0.0
    piece_activity_samples: int = 0
    simplifications: int = 0
    material_risks: int = 0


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


def analyze_target_player_style(import_result: PgnImportResult) -> StyleProfile:
    accumulators = {side: _SideAccumulator() for side in SIDES}
    positions = 0

    for game in import_result.games:
        if game.target_side not in SIDES:
            continue
        positions += _analyze_game_target_side(game, accumulators)

    return StyleProfile(
        games=sum(accumulator.games for accumulator in accumulators.values()),
        positions=positions,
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

        _record_expanded_features(board, move, accumulator)


def _analyze_game_target_side(
    game: GameRecord,
    accumulators: dict[str, _SideAccumulator],
) -> int:
    target_side = game.target_side
    accumulator = accumulators[target_side]
    accumulator.games += 1
    _record_target_opening(game, accumulator, target_side)

    positions = 0
    for record in game.moves:
        if record.turn != target_side:
            continue
        board = chess.Board(record.fen)
        move = chess.Move.from_uci(record.move_uci)

        legal_moves = tuple(board.legal_moves)
        has_capture = any(board.is_capture(candidate) for candidate in legal_moves)
        is_capture = board.is_capture(move)

        accumulator.played_moves += 1
        positions += 1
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

        _record_expanded_features(board, move, accumulator)

    return positions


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


def _record_target_opening(
    game: GameRecord,
    accumulator: _SideAccumulator,
    target_side: str,
) -> None:
    first_ply = 1 if target_side == "white" else 2
    first_move = _move_san_at_ply(game, first_ply)
    if first_move:
        accumulator.first_moves[first_move] += 1

    first_four = [move.move_san for move in game.moves[:4]]
    if first_four:
        accumulator.lines[" ".join(first_four)] += 1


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


def _record_expanded_features(
    board: chess.Board,
    move: chess.Move,
    accumulator: _SideAccumulator,
) -> None:
    moving_piece = board.piece_at(move.from_square)
    if moving_piece is None:
        return

    mover = board.turn
    if board.gives_check(move):
        accumulator.checks += 1

    before_material = _total_material(board)
    before_activity = len(board.attacks(move.from_square))

    after = board.copy(stack=False)
    after.push(move)

    accumulator.center_control_total += _center_control_value(after, mover)
    accumulator.center_control_samples += 1
    accumulator.king_attack_total += _king_attack_value(after, mover)
    accumulator.king_attack_samples += 1

    moved_piece_square = move.to_square
    after_activity = len(after.attacks(moved_piece_square))
    accumulator.piece_activity_total += clamp01(after_activity / max(1, before_activity + 4))
    accumulator.piece_activity_samples += 1

    if _total_material(after) < before_material:
        accumulator.simplifications += 1
    if _is_material_risk(after, moved_piece_square, moving_piece.piece_type, mover):
        accumulator.material_risks += 1


def _total_material(board: chess.Board) -> int:
    return sum(
        _piece_value(piece.piece_type)
        for piece in board.piece_map().values()
    )


def _piece_value(piece_type: int) -> int:
    return {
        chess.PAWN: 1,
        chess.KNIGHT: 3,
        chess.BISHOP: 3,
        chess.ROOK: 5,
        chess.QUEEN: 9,
        chess.KING: 0,
    }[piece_type]


def _center_control_value(board: chess.Board, color: chess.Color) -> float:
    center = (chess.D4, chess.E4, chess.D5, chess.E5)
    controlled = 0
    for square in center:
        piece = board.piece_at(square)
        if piece is not None and piece.color == color:
            controlled += 1
        elif board.is_attacked_by(color, square):
            controlled += 1
    return controlled / len(center)


def _king_attack_value(board: chess.Board, color: chess.Color) -> float:
    king_square = board.king(not color)
    if king_square is None:
        return 0.0

    king_zone = chess.SquareSet(chess.BB_KING_ATTACKS[king_square])
    attacked = sum(1 for square in king_zone if board.is_attacked_by(color, square))
    if board.is_check():
        attacked += 2
    return clamp01(attacked / 8)


def _is_material_risk(
    board: chess.Board,
    square: chess.Square,
    piece_type: int,
    color: chess.Color,
) -> bool:
    if piece_type == chess.PAWN:
        return False

    attackers = len(board.attackers(not color, square))
    defenders = len(board.attackers(color, square))
    return attackers > defenders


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
        features=_build_feature_profile(accumulator),
    )


def _build_feature_profile(
    accumulator: _SideAccumulator,
) -> dict[str, StyleFeatureProfile]:
    played = accumulator.played_moves
    games = accumulator.games

    return {
        "opening_first_move": StyleFeatureProfile(
            profile_value=1.0 if accumulator.first_moves else 0.0,
            weight=0.35,
            confidence=_sample_confidence(sum(accumulator.first_moves.values()), games),
            samples=sum(accumulator.first_moves.values()),
        ),
        "capture_when_available": StyleFeatureProfile(
            profile_value=(
                accumulator.captures_when_available / accumulator.capture_opportunities
                if accumulator.capture_opportunities
                else 0.0
            ),
            weight=0.8,
            confidence=_sample_confidence(accumulator.capture_opportunities, played),
            samples=accumulator.capture_opportunities,
        ),
        "queen_trade": StyleFeatureProfile(
            profile_value=accumulator.queen_trades / played if played else 0.0,
            weight=0.7,
            confidence=_sample_confidence(accumulator.queen_trades, played),
            samples=accumulator.queen_trades,
        ),
        "castling": StyleFeatureProfile(
            profile_value=(
                (accumulator.kingside_castles + accumulator.queenside_castles) / games
                if games
                else 0.0
            ),
            weight=0.45,
            confidence=_sample_confidence(games, games),
            samples=games,
        ),
        "simplification": StyleFeatureProfile(
            profile_value=accumulator.simplifications / played if played else 0.0,
            weight=0.65,
            confidence=_sample_confidence(accumulator.simplifications, played),
            samples=accumulator.simplifications,
        ),
        "complexity": StyleFeatureProfile(
            profile_value=1.0 - (accumulator.simplifications / played) if played else 0.0,
            weight=0.6,
            confidence=_sample_confidence(played, played),
            samples=played,
        ),
        "king_attack": StyleFeatureProfile(
            profile_value=_average(
                accumulator.king_attack_total,
                accumulator.king_attack_samples,
            ),
            weight=0.75,
            confidence=_sample_confidence(accumulator.king_attack_samples, played),
            samples=accumulator.king_attack_samples,
        ),
        "piece_activity": StyleFeatureProfile(
            profile_value=_average(
                accumulator.piece_activity_total,
                accumulator.piece_activity_samples,
            ),
            weight=0.7,
            confidence=_sample_confidence(accumulator.piece_activity_samples, played),
            samples=accumulator.piece_activity_samples,
        ),
        "material_risk": StyleFeatureProfile(
            profile_value=accumulator.material_risks / played if played else 0.0,
            weight=0.55,
            confidence=_sample_confidence(accumulator.material_risks, played),
            samples=accumulator.material_risks,
        ),
        "center_control": StyleFeatureProfile(
            profile_value=_average(
                accumulator.center_control_total,
                accumulator.center_control_samples,
            ),
            weight=0.6,
            confidence=_sample_confidence(accumulator.center_control_samples, played),
            samples=accumulator.center_control_samples,
        ),
        "checking_move": StyleFeatureProfile(
            profile_value=accumulator.checks / played if played else 0.0,
            weight=0.5,
            confidence=_sample_confidence(accumulator.checks, played),
            samples=accumulator.checks,
        ),
        "threat_creation": StyleFeatureProfile(
            profile_value=_average(
                accumulator.king_attack_total + accumulator.piece_activity_total,
                accumulator.king_attack_samples + accumulator.piece_activity_samples,
            ),
            weight=0.55,
            confidence=_sample_confidence(played, played),
            samples=played,
        ),
    }


def _average(total: float, samples: int) -> float:
    if samples == 0:
        return 0.0
    return clamp01(total / samples)


def _sample_confidence(samples: int, total: int) -> float:
    if total == 0:
        return 0.0
    return clamp01(samples / min(total, 20))
