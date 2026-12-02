from dataclasses import dataclass
from pathlib import Path

import chess
import chess.engine


class StockfishUnavailableError(RuntimeError):
    """Raised when Stockfish is not configured or cannot be started."""


@dataclass(frozen=True)
class CandidateMove:
    move: chess.Move
    san: str
    score_cp: int | None
    mate_in: int | None
    pv: tuple[chess.Move, ...]
    rank: int


class StockfishEngine:
    def __init__(self, executable_path: Path | None) -> None:
        self.executable_path = executable_path

    def is_available(self) -> bool:
        return bool(self.executable_path and self.executable_path.exists())

    def best_move(
        self,
        board: chess.Board,
        *,
        time_limit: float,
        depth: int,
        skill_level: int | None = None,
    ) -> chess.engine.PlayResult:
        if not self.is_available():
            raise StockfishUnavailableError(
                "Stockfish is not available. Set STOCKFISH_PATH to the engine executable."
            )

        limit = chess.engine.Limit(time=time_limit, depth=depth)

        try:
            with chess.engine.SimpleEngine.popen_uci(str(self.executable_path)) as engine:
                self._configure_skill_level(engine, skill_level)
                return engine.play(board, limit)
        except (FileNotFoundError, PermissionError, chess.engine.EngineError) as exc:
            raise StockfishUnavailableError(f"Could not start Stockfish: {exc}") from exc

    def candidate_moves(
        self,
        board: chess.Board,
        *,
        time_limit: float,
        depth: int,
        count: int,
        skill_level: int | None = None,
    ) -> tuple[CandidateMove, ...]:
        if not self.is_available():
            raise StockfishUnavailableError(
                "Stockfish is not available. Set STOCKFISH_PATH to the engine executable."
            )

        limit = chess.engine.Limit(time=time_limit, depth=depth)

        try:
            with chess.engine.SimpleEngine.popen_uci(str(self.executable_path)) as engine:
                self._configure_skill_level(engine, skill_level)
                infos = engine.analyse(board, limit, multipv=count)
        except (FileNotFoundError, PermissionError, chess.engine.EngineError) as exc:
            raise StockfishUnavailableError(f"Could not start Stockfish: {exc}") from exc

        return self._candidates_from_infos(board, infos)

    def style_candidates(
        self,
        board: chess.Board,
        *,
        time_limit: float,
        depth: int,
        count: int,
        skill_level: int,
    ) -> tuple[CandidateMove, ...]:
        """Keep style reranking within the strength of Stockfish's actual move.

        Analysis PVs do not contain Skill Level's probabilistic move choice.
        Use play() first, then evaluate at full strength in the same process.
        Reserve 40/40/20 percent of the search time for play/MultiPV/fallback.
        """
        if not self.is_available():
            raise StockfishUnavailableError("Stockfish is not available.")
        if board.is_game_over():
            return ()
        try:
            with chess.engine.SimpleEngine.popen_uci(str(self.executable_path)) as engine:
                self._configure_skill_level(engine, skill_level)
                result = engine.play(
                    board, chess.engine.Limit(time=time_limit * 0.4, depth=depth)
                )
                if result.move is None or result.move not in board.legal_moves:
                    raise chess.engine.EngineError("Stockfish returned no legal difficulty move.")
                self._configure_skill_level(engine, 20)
                infos = engine.analyse(
                    board, chess.engine.Limit(time=time_limit * 0.4, depth=depth),
                    multipv=count,
                )
                candidates = self._candidates_from_infos(board, infos)
                anchor = next((c for c in candidates if c.move == result.move), None)
                if anchor is None:
                    # Never replace a weaker move just because it missed the top N.
                    info = engine.analyse(
                        board, chess.engine.Limit(time=time_limit * 0.2, depth=depth),
                        root_moves=[result.move],
                    )
                    info = dict(info, pv=info.get("pv") or [result.move], multipv=count + 1)
                    return self._candidates_from_infos(board, info)
        except (FileNotFoundError, PermissionError, chess.engine.EngineError) as exc:
            raise StockfishUnavailableError(f"Could not obtain difficulty move: {exc}") from exc

        # Preserve mate decisions and unknown scores exactly. Otherwise allow
        # style alternatives up to 20 cp weaker, never stronger than the anchor.
        if anchor.mate_in is not None or anchor.score_cp is None:
            return (anchor,)
        return tuple(
            c for c in candidates
            if c.mate_in is None and c.score_cp is not None
            and anchor.score_cp - 20 <= c.score_cp <= anchor.score_cp
        )

    @staticmethod
    def _candidates_from_infos(board: chess.Board, infos) -> tuple[CandidateMove, ...]:
        if isinstance(infos, dict):
            infos = [infos]

        candidates: list[CandidateMove] = []
        for info in infos:
            pv = tuple(info.get("pv", ()))
            if not pv:
                continue

            move = pv[0]
            score = info.get("score")
            pov_score = score.pov(board.turn) if score is not None else None
            candidates.append(
                CandidateMove(
                    move=move,
                    san=board.san(move),
                    score_cp=pov_score.score() if pov_score is not None else None,
                    mate_in=pov_score.mate() if pov_score is not None else None,
                    pv=pv,
                    rank=info.get("multipv", len(candidates) + 1),
                )
            )

        return tuple(sorted(candidates, key=lambda candidate: candidate.rank))

    def analyze_move(
        self,
        board: chess.Board,
        move: chess.Move,
        *,
        time_limit: float,
        depth: int,
        skill_level: int | None = None,
    ) -> CandidateMove:
        if not self.is_available():
            raise StockfishUnavailableError(
                "Stockfish is not available. Set STOCKFISH_PATH to the engine executable."
            )
        if move not in board.legal_moves:
            raise ValueError(f"Illegal candidate move: {move.uci()}")

        limit = chess.engine.Limit(time=time_limit, depth=depth)

        try:
            with chess.engine.SimpleEngine.popen_uci(str(self.executable_path)) as engine:
                self._configure_skill_level(engine, skill_level)
                info = engine.analyse(board, limit, root_moves=[move])
        except (FileNotFoundError, PermissionError, chess.engine.EngineError) as exc:
            raise StockfishUnavailableError(f"Could not start Stockfish: {exc}") from exc

        pv = tuple(info.get("pv", (move,)))
        if not pv:
            pv = (move,)
        score = info.get("score")
        pov_score = score.pov(board.turn) if score is not None else None
        return CandidateMove(
            move=move,
            san=board.san(move),
            score_cp=pov_score.score() if pov_score is not None else None,
            mate_in=pov_score.mate() if pov_score is not None else None,
            pv=pv,
            rank=1,
        )

    @staticmethod
    def _configure_skill_level(
        engine: chess.engine.SimpleEngine,
        skill_level: int | None,
    ) -> None:
        if skill_level is None:
            return
        engine.configure(
            {
                "UCI_LimitStrength": False,
                "Skill Level": max(0, min(20, skill_level)),
            }
        )
