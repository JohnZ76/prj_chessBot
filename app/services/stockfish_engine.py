from dataclasses import dataclass, field, replace
from time import perf_counter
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
    search_info: dict = field(default_factory=dict)


class StockfishEngine:
    PLAY_SAMPLE_LIMIT = 10
    SAME_MOVE_STOP_COUNT = 5

    def __init__(self, executable_path: Path | None) -> None:
        self.executable_path = executable_path
        self.searches: list[dict] = []
        self.samples: list[str] = []
        self.sample_stop_reason: str | None = None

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
                started = perf_counter()
                result = engine.play(board, limit)
                self._record_search(engine, "play", started, limit, skill_level, result.info)
                return result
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
                started = perf_counter()
                infos = engine.analyse(board, limit, multipv=count)
                self._record_search(engine, "analyse", started, limit, skill_level, {}, multipv=count)
        except (FileNotFoundError, PermissionError, chess.engine.EngineError) as exc:
            raise StockfishUnavailableError(f"Could not start Stockfish: {exc}") from exc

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
                    search_info=self._info_metadata(info),
                )
            )

        return tuple(sorted(candidates, key=lambda candidate: candidate.rank))

    def sampled_candidates(
        self,
        board: chess.Board,
        *,
        time_limit: float,
        depth: int,
        skill_level: int,
    ) -> tuple[CandidateMove, ...]:
        """Collect native skill-limited choices, stopping after five equal replies.

        Each play uses a fresh engine, matching the sampling experiment. Analysis
        only describes the sampled moves; it cannot add an unsampled stronger move.
        The time limit applies to each search, not to the entire sampling loop.
        """
        moves: dict[chess.Move, None] = {}
        previous_move: chess.Move | None = None
        consecutive = 0
        for _ in range(self.PLAY_SAMPLE_LIMIT):
            result = self.best_move(
                board, time_limit=time_limit, depth=depth, skill_level=skill_level
            )
            move = result.move
            if move is None or move not in board.legal_moves:
                raise StockfishUnavailableError(
                    "Stockfish did not return a legal skill-limited move."
                )
            self.samples.append(move.uci())
            moves[move] = None
            consecutive = consecutive + 1 if move == previous_move else 1
            previous_move = move
            if consecutive >= self.SAME_MOVE_STOP_COUNT:
                break

        self.sample_stop_reason = "five_consecutive_equal" if consecutive >= self.SAME_MOVE_STOP_COUNT else "sample_limit"
        return tuple(
            replace(
                self.analyze_move(
                    board, move, time_limit=time_limit, depth=depth, skill_level=20
                ),
                rank=rank,
            )
            for rank, move in enumerate(moves, start=1)
        )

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
                started = perf_counter()
                info = engine.analyse(board, limit, root_moves=[move])
                self._record_search(engine, "analyse_root", started, limit, skill_level, info, root_move=move.uci())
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
            search_info=self._info_metadata(info),
        )

    @staticmethod
    def _info_metadata(info: dict) -> dict:
        return {key: info[key] for key in (
            "depth", "seldepth", "nodes", "nps", "time", "hashfull", "tbhits",
            "lowerbound", "upperbound", "multipv",
        ) if key in info}

    def _record_search(self, engine, method, started, limit, skill_level, info, **extra):
        # Read engine identity/defaults without another search or configuration change.
        options = getattr(engine, "options", {})
        self.searches.append({
            "method": method, "elapsed_seconds": perf_counter() - started,
            "engine_id": dict(getattr(engine, "id", {})),
            "options": {name: getattr(options.get(name), "default", None)
                        for name in ("Threads", "Hash", "MultiPV", "Skill Level", "UCI_LimitStrength")},
            "configured_options": {} if skill_level is None else {
                "UCI_LimitStrength": False, "Skill Level": max(0, min(20, skill_level))},
            "limit": {"time": limit.time, "depth": limit.depth},
            "info": self._info_metadata(info), **extra,
        })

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
