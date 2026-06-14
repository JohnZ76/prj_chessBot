from dataclasses import asdict, dataclass
from pathlib import Path
from typing import TextIO

import chess
import chess.pgn


@dataclass(frozen=True)
class MoveRecord:
    game_index: int
    ply: int
    fen: str
    turn: str
    move_uci: str
    move_san: str
    result: str

    def to_dict(self) -> dict[str, int | str]:
        return asdict(self)


@dataclass(frozen=True)
class GameRecord:
    game_index: int
    event: str
    white: str
    black: str
    target_side: str
    result: str
    moves: tuple[MoveRecord, ...]

    @property
    def plies(self) -> int:
        return len(self.moves)


@dataclass
class PgnImportStats:
    games: int = 0
    positions: int = 0
    white_wins: int = 0
    black_wins: int = 0
    draws: int = 0
    unknown_results: int = 0
    failed_games: int = 0

    @property
    def average_plies(self) -> float:
        if self.games == 0:
            return 0.0
        return self.positions / self.games

    def to_dict(self) -> dict[str, float | int]:
        return {
            "games": self.games,
            "positions": self.positions,
            "white_wins": self.white_wins,
            "black_wins": self.black_wins,
            "draws": self.draws,
            "unknown_results": self.unknown_results,
            "failed_games": self.failed_games,
            "average_plies": self.average_plies,
        }


@dataclass(frozen=True)
class PgnImportResult:
    games: tuple[GameRecord, ...]
    moves: tuple[MoveRecord, ...]
    stats: PgnImportStats


def import_pgn(path: Path | str) -> PgnImportResult:
    pgn_path = Path(path)

    with pgn_path.open("r", encoding="utf-8", errors="replace") as handle:
        return import_pgn_stream(handle)


def import_pgn_stream(handle: TextIO) -> PgnImportResult:
    stats = PgnImportStats()
    game_records: list[GameRecord] = []
    move_records: list[MoveRecord] = []

    while True:
        game = chess.pgn.read_game(handle)
        if game is None:
            break

        stats.games += 1
        game_index = stats.games
        result = game.headers.get("Result", "*")
        target_side = _target_side(game.headers.get("TargetSide", ""))
        _record_result(stats, result)

        if game.errors:
            stats.failed_games += 1
            continue

        game_moves = _collect_game_moves(game, game_index, result)
        move_records.extend(game_moves)
        stats.positions += len(game_moves)

        game_records.append(
            GameRecord(
                game_index=game_index,
                event=game.headers.get("Event", ""),
                white=game.headers.get("White", ""),
                black=game.headers.get("Black", ""),
                target_side=target_side,
                result=result,
                moves=tuple(game_moves),
            )
        )

    return PgnImportResult(
        games=tuple(game_records),
        moves=tuple(move_records),
        stats=stats,
    )


def _collect_game_moves(
    game: chess.pgn.Game,
    game_index: int,
    result: str,
) -> list[MoveRecord]:
    board = game.board()
    records: list[MoveRecord] = []

    for ply, move in enumerate(game.mainline_moves(), start=1):
        records.append(
            MoveRecord(
                game_index=game_index,
                ply=ply,
                fen=board.fen(),
                turn="white" if board.turn == chess.WHITE else "black",
                move_uci=move.uci(),
                move_san=board.san(move),
                result=result,
            )
        )
        board.push(move)

    return records


def _record_result(stats: PgnImportStats, result: str) -> None:
    if result == "1-0":
        stats.white_wins += 1
    elif result == "0-1":
        stats.black_wins += 1
    elif result == "1/2-1/2":
        stats.draws += 1
    else:
        stats.unknown_results += 1


def _target_side(value: str) -> str:
    normalized = value.strip().lower()
    if normalized == "w":
        return "white"
    if normalized == "b":
        return "black"
    return ""
