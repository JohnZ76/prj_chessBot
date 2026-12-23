"""Persist the actual selection inputs and results; never rerun the engine."""

from dataclasses import asdict
from datetime import datetime, timezone
import hashlib
import json
import logging
import marshal
from pathlib import Path
import platform
import re
import sys
from threading import RLock
from uuid import uuid4

logger = logging.getLogger(__name__)
_lock = RLock()


def log_path(game_id: str) -> Path:
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,80}", game_id):
        raise ValueError("Invalid decision log game ID")
    return Path("game_history") / "decision_logs" / f"{game_id}.jsonl"


def candidate_record(candidate):
    return {
        "move": candidate.move.uci(), "san": candidate.san, "rank": candidate.rank,
        "score_cp": candidate.score_cp, "mate_in": candidate.mate_in,
        "pv": [move.uci() for move in candidate.pv],
        "search_info": candidate.search_info,
    }


def selection_reason(scored, mode):
    if mode == "first_native_reply":
        return "first_native_reply"
    if len(scored) == 1:
        return "only_remaining_candidate"
    first, second = scored[:2]
    if mode == "style_only":
        return "highest_style_score" if first.style_score != second.style_score else "style_tie_first_sampled"
    if first.final_score != second.final_score:
        return "highest_final_score"
    if first.engine_score != second.engine_score:
        return "final_score_tie_higher_engine_score"
    return "score_tie_lower_engine_rank"


def runtime_identity():
    # Source hashes also identify uncommitted edits; no git subprocess or secrets.
    root = Path(__file__).resolve().parents[1]
    hashes = {}
    for relative in ("api/engine.py", "services/stockfish_engine.py", "services/style_selector.py", "services/decision_log.py"):
        path = root / relative
        if path.is_file():
            hashes[relative] = hashlib.sha256(path.read_bytes()).hexdigest()
    code_hashes = {}
    for module_name, function_name in (
        ("app.api.engine", "_score_style_move"),
        ("app.services.style_selector", "score_style_moves"),
        ("app.services.decision_log", "write_decision"),
    ):
        function = getattr(sys.modules.get(module_name), function_name, None)
        if function is not None:
            code_hashes[f"{module_name}.{function_name}"] = hashlib.sha256(marshal.dumps(function.__code__)).hexdigest()
    return {"python": platform.python_version(), "python_chess": __import__("chess").__version__,
            "frozen": bool(getattr(sys, "frozen", False)), "executable": sys.executable,
            "source_sha256": hashes, "code_sha256": code_hashes}


def write_decision(*, board, engine, candidates, scored, profile, parameters, mode, elapsed, game_id=None):
    """A disk failure must not change or suppress the selected move."""
    try:
        game_id = game_id or uuid4().hex
        selected = scored[0]
        eligible = {item.candidate.move for item in scored}
        rows = []
        for order, item in enumerate(scored, 1):
            rows.append({**candidate_record(item.candidate), "final_rank": order,
                         "engine_score": item.engine_score, "style_score": item.style_score,
                         "random_score": item.random_score, "final_score": item.final_score,
                         "style_report": asdict(item.style_report) if item.style_report else None})
        row = {
            "schema_version": 1, "decision_id": uuid4().hex, "game_id": game_id,
            "timestamp_utc": datetime.now(timezone.utc).isoformat(),
            "fen": board.fen(), "initial_fen": board.root().fen(),
            "history_uci": [move.uci() for move in board.move_stack],
            "fullmove_number": board.fullmove_number, "side": "white" if board.turn else "black",
            "score_pov": "side_to_move", "parameters": parameters, "mode": mode,
            "runtime": runtime_identity(), "engine_path": str(engine.executable_path),
            "searches": engine.searches, "samples": engine.samples,
            "sample_stop_reason": engine.sample_stop_reason,
            "profile": profile.to_dict(), "elapsed_seconds": elapsed,
            "raw_candidates": [candidate_record(c) for c in candidates],
            "excluded_moves": [c.move.uci() for c in candidates if c.move not in eligible],
            "scored_candidates": rows, "selected_move": selected.candidate.move.uci(),
            "selected_san": selected.candidate.san, "reason": selection_reason(scored, mode),
        }
        path = log_path(game_id)
        with _lock:
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("a", encoding="utf-8") as stream:
                stream.write(json.dumps(row, ensure_ascii=False, allow_nan=False) + "\n")
        return str(path)
    except Exception:
        logger.exception("Could not write move decision log")
        return None


def export_decisions(game_id, pgn_path):
    if not game_id:
        return None
    try:
        source = log_path(game_id)
        with _lock:
            if not source.exists():
                return None
            target = pgn_path.with_name(f"{pgn_path.stem}_decisions.jsonl")
            target.write_bytes(source.read_bytes())
        return str(target)
    except Exception:
        logger.exception("Could not export move decision log for saved PGN")
        return None
