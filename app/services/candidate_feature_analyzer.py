from dataclasses import dataclass

import chess

from app.services.stockfish_engine import CandidateMove
from app.services.style_features import CandidateFeature, clamp01


PIECE_VALUES = {
    chess.PAWN: 1,
    chess.KNIGHT: 3,
    chess.BISHOP: 3,
    chess.ROOK: 5,
    chess.QUEEN: 9,
    chess.KING: 0,
}


@dataclass(frozen=True)
class CandidateFeatureReport:
    move: str
    san: str
    features: dict[str, CandidateFeature]

    def to_dict(self) -> dict[str, str | dict[str, dict[str, float | str]]]:
        return {
            "move": self.move,
            "san": self.san,
            "features": {
                name: feature.to_dict()
                for name, feature in self.features.items()
            },
        }


class CandidateFeatureAnalyzer:
    def analyze(
        self,
        board: chess.Board,
        candidate: CandidateMove,
    ) -> CandidateFeatureReport:
        move = candidate.move
        if move not in board.legal_moves:
            raise ValueError(f"Illegal candidate move for board: {move.uci()}")

        mover = board.turn
        after = board.copy(stack=False)
        after.push(move)

        return CandidateFeatureReport(
            move=move.uci(),
            san=candidate.san,
            features={
                "opening_first_move": self._opening_first_move(board, candidate),
                "capture_when_available": self._capture_when_available(board, move),
                "queen_trade": self._queen_trade(board, move),
                "castling": self._castling(board, move),
                "simplification": self._simplification(board, after),
                "complexity": self._complexity(after),
                "king_attack": self._king_attack(after, mover),
                "piece_activity": self._piece_activity(board, after, move),
                "material_risk": self._material_risk(after, move, mover),
                "center_control": self._center_control(after, mover),
                "checking_move": self._checking_move(board, move),
                "threat_creation": self._threat_creation(after, move, mover),
            },
        )

    def analyze_many(
        self,
        board: chess.Board,
        candidates: tuple[CandidateMove, ...],
    ) -> tuple[CandidateFeatureReport, ...]:
        return tuple(self.analyze(board, candidate) for candidate in candidates)

    def _opening_first_move(
        self,
        board: chess.Board,
        candidate: CandidateMove,
    ) -> CandidateFeature:
        ply = (board.fullmove_number - 1) * 2 + (0 if board.turn == chess.WHITE else 1)
        if ply not in (0, 1):
            return CandidateFeature(0.0, 0.0, "not a first move")
        return CandidateFeature(1.0, 1.0, f"first move is {candidate.san}")

    def _capture_when_available(
        self,
        board: chess.Board,
        move: chess.Move,
    ) -> CandidateFeature:
        if not any(board.is_capture(candidate) for candidate in board.legal_moves):
            return CandidateFeature(0.0, 0.0, "no legal capture is available")
        if board.is_capture(move):
            return CandidateFeature(1.0, 1.0, "captures when a capture is available")
        return CandidateFeature(0.0, 1.0, "declines available captures")

    def _queen_trade(self, board: chess.Board, move: chess.Move) -> CandidateFeature:
        legal_queen_trade = any(_is_queen_trade(board, legal) for legal in board.legal_moves)
        is_trade = _is_queen_trade(board, move)
        confidence = 1.0 if legal_queen_trade or is_trade else 0.0
        reason = "direct queen trade" if is_trade else "no direct queen trade"
        return CandidateFeature(1.0 if is_trade else 0.0, confidence, reason)

    def _castling(self, board: chess.Board, move: chess.Move) -> CandidateFeature:
        legal_castle = any(board.is_castling(candidate) for candidate in board.legal_moves)
        is_castle = board.is_castling(move)
        confidence = 1.0 if legal_castle or is_castle else 0.0
        reason = "castles" if is_castle else "does not castle"
        return CandidateFeature(1.0 if is_castle else 0.0, confidence, reason)

    def _simplification(
        self,
        board: chess.Board,
        after: chess.Board,
    ) -> CandidateFeature:
        before_material = _total_material(board)
        after_material = _total_material(after)
        if after_material >= before_material:
            return CandidateFeature(0.0, 1.0, "material count is unchanged")
        value = clamp01((before_material - after_material) / 9)
        return CandidateFeature(value, 1.0, "reduces material on the board")

    def _complexity(self, after: chess.Board) -> CandidateFeature:
        legal_replies = after.legal_moves.count()
        return CandidateFeature(
            clamp01(legal_replies / 40),
            1.0,
            f"opponent has {legal_replies} legal replies",
        )

    def _king_attack(
        self,
        after: chess.Board,
        mover: chess.Color,
    ) -> CandidateFeature:
        king_square = after.king(not mover)
        if king_square is None:
            return CandidateFeature(0.0, 0.0, "enemy king is unavailable")

        king_zone = chess.SquareSet(chess.BB_KING_ATTACKS[king_square])
        attacked = sum(1 for square in king_zone if after.is_attacked_by(mover, square))
        if after.is_check():
            attacked += 2
        return CandidateFeature(clamp01(attacked / 8), 1.0, "pressure near enemy king")

    def _piece_activity(
        self,
        board: chess.Board,
        after: chess.Board,
        move: chess.Move,
    ) -> CandidateFeature:
        before = len(board.attacks(move.from_square))
        after_count = len(after.attacks(move.to_square))
        return CandidateFeature(
            clamp01(after_count / max(1, before + 4)),
            1.0,
            f"moved piece attacks {after_count} squares",
        )

    def _material_risk(
        self,
        after: chess.Board,
        move: chess.Move,
        mover: chess.Color,
    ) -> CandidateFeature:
        piece = after.piece_at(move.to_square)
        if piece is None or piece.piece_type == chess.PAWN:
            return CandidateFeature(0.0, 1.0, "no major material risk detected")

        attackers = len(after.attackers(not mover, move.to_square))
        defenders = len(after.attackers(mover, move.to_square))
        risky = attackers > defenders
        return CandidateFeature(
            1.0 if risky else 0.0,
            1.0,
            f"attackers={attackers}, defenders={defenders}",
        )

    def _center_control(
        self,
        after: chess.Board,
        mover: chess.Color,
    ) -> CandidateFeature:
        center = (chess.D4, chess.E4, chess.D5, chess.E5)
        controlled = 0
        for square in center:
            piece = after.piece_at(square)
            if piece is not None and piece.color == mover:
                controlled += 1
            elif after.is_attacked_by(mover, square):
                controlled += 1
        return CandidateFeature(controlled / len(center), 1.0, "central occupation/control")

    def _checking_move(self, board: chess.Board, move: chess.Move) -> CandidateFeature:
        gives_check = board.gives_check(move)
        return CandidateFeature(
            1.0 if gives_check else 0.0,
            1.0,
            "gives check" if gives_check else "does not give check",
        )

    def _threat_creation(
        self,
        after: chess.Board,
        move: chess.Move,
        mover: chess.Color,
    ) -> CandidateFeature:
        attacked_value = 0
        for square in after.attacks(move.to_square):
            piece = after.piece_at(square)
            if piece is not None and piece.color != mover:
                attacked_value = max(attacked_value, PIECE_VALUES[piece.piece_type])
        return CandidateFeature(
            clamp01(attacked_value / 9),
            1.0,
            "attacks enemy material after moving",
        )


def _total_material(board: chess.Board) -> int:
    return sum(PIECE_VALUES[piece.piece_type] for piece in board.piece_map().values())


def _is_queen_trade(board: chess.Board, move: chess.Move) -> bool:
    captured_piece = board.piece_at(move.to_square)
    moving_piece = board.piece_at(move.from_square)
    return (
        captured_piece is not None
        and captured_piece.piece_type == chess.QUEEN
        and moving_piece is not None
        and moving_piece.piece_type == chess.QUEEN
    )
