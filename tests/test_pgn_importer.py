from io import StringIO

from app.services.pgn_importer import import_pgn_stream


def test_import_pgn_records_positions_and_true_moves() -> None:
    result = import_pgn_stream(
        StringIO(
            """
[Event "Test Game"]
[TargetSide "b"]
[White "Alice"]
[Black "Bob"]
[Result "1-0"]

1. e4 e5 2. Nf3 Nc6 1-0
""".strip()
        )
    )

    assert result.stats.games == 1
    assert result.stats.positions == 4
    assert result.stats.white_wins == 1
    assert result.stats.average_plies == 4

    assert len(result.games) == 1
    assert result.games[0].event == "Test Game"
    assert result.games[0].target_side == "black"
    assert result.games[0].white == "Alice"
    assert result.games[0].black == "Bob"
    assert result.games[0].plies == 4

    assert result.moves[0].game_index == 1
    assert result.moves[0].ply == 1
    assert result.moves[0].fen == "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"
    assert result.moves[0].turn == "white"
    assert result.moves[0].move_uci == "e2e4"
    assert result.moves[0].move_san == "e4"

    assert result.moves[1].turn == "black"
    assert result.moves[1].move_uci == "e7e5"


def test_import_pgn_reads_white_target_side() -> None:
    result = import_pgn_stream(
        StringIO(
            """
[Event "Target White"]
[TargetSide "w"]
[Result "*"]

1. d4 d5 *
""".strip()
        )
    )

    assert result.games[0].target_side == "white"


def test_import_pgn_counts_multiple_results() -> None:
    result = import_pgn_stream(
        StringIO(
            """
[Event "White Win"]
[Result "1-0"]

1. e4 e5 1-0

[Event "Black Win"]
[Result "0-1"]

1. d4 d5 0-1

[Event "Draw"]
[Result "1/2-1/2"]

1. c4 c5 1/2-1/2

[Event "Unknown"]
[Result "*"]

1. Nf3 *
""".strip()
        )
    )

    assert result.stats.games == 4
    assert result.stats.positions == 7
    assert result.stats.white_wins == 1
    assert result.stats.black_wins == 1
    assert result.stats.draws == 1
    assert result.stats.unknown_results == 1
    assert result.stats.failed_games == 0


def test_import_pgn_skips_games_with_parse_errors() -> None:
    result = import_pgn_stream(
        StringIO(
            """
[Event "Broken"]
[Result "*"]

1. e5 *
""".strip()
        )
    )

    assert result.stats.games == 1
    assert result.stats.failed_games == 1
    assert result.stats.positions == 0
    assert result.games == ()
    assert result.moves == ()
