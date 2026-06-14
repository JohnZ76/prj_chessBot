from io import StringIO

from app.services.pgn_importer import import_pgn_stream
from app.services.style_analyzer import analyze_style, analyze_target_player_style


def test_analyze_style_records_openings_castling_and_captures() -> None:
    import_result = import_pgn_stream(
        StringIO(
            """
[Event "Castling Game"]
[Result "1/2-1/2"]

1. e4 e5 2. Nf3 Nc6 3. Bc4 Bc5 4. O-O Nf6 5. d3 O-O 1/2-1/2
""".strip()
        )
    )

    profile = analyze_style(import_result)

    assert profile.games == 1
    assert profile.positions == 10
    assert profile.by_side["white"].opening.first_moves == {"e4": 1}
    assert profile.by_side["black"].opening.first_moves == {"e5": 1}
    assert profile.by_side["white"].opening.lines == {"e4 e5 Nf3 Nc6": 1}

    assert profile.by_side["white"].castling.kingside == 1
    assert profile.by_side["white"].castling.queenside == 0
    assert profile.by_side["white"].castling.uncastled == 0
    assert profile.by_side["white"].castling.average_castle_ply == 7

    assert profile.by_side["black"].castling.kingside == 1
    assert profile.by_side["black"].castling.average_castle_ply == 10

    assert profile.by_side["white"].tendencies.played_moves == 5
    assert profile.by_side["white"].tendencies.captures == 0
    assert profile.by_side["white"].tendencies.capture_rate == 0.0


def test_analyze_style_records_queen_trade_tendency() -> None:
    import_result = import_pgn_stream(
        StringIO(
            """
[Event "Queen Trade"]
[Result "*"]

1. e4 d5 2. exd5 Qxd5 3. Nc3 Qe6+ 4. Qe2 Qxe2+ *
""".strip()
        )
    )

    profile = analyze_style(import_result)

    white = profile.by_side["white"]
    black = profile.by_side["black"]

    assert white.castling.uncastled == 1
    assert white.tendencies.captures == 1
    assert white.tendencies.capture_opportunities == 1
    assert white.tendencies.captures_when_available == 1

    assert black.castling.uncastled == 1
    assert black.tendencies.captures == 2
    assert black.tendencies.queen_trades == 1
    assert black.tendencies.queen_trade_rate == 0.25


def test_style_profile_to_dict_includes_rates() -> None:
    import_result = import_pgn_stream(
        StringIO(
            """
[Event "Capture"]
[Result "*"]

1. e4 d5 2. exd5 *
""".strip()
        )
    )

    output = analyze_style(import_result).to_dict()

    white_tendencies = output["by_side"]["white"]["tendencies"]
    assert white_tendencies["capture_rate"] == 0.5
    assert white_tendencies["capture_when_available_rate"] == 1.0
    assert white_tendencies["queen_trade_rate"] == 0.0


def test_style_profile_to_dict_includes_version_1_1_features() -> None:
    import_result = import_pgn_stream(
        StringIO(
            """
[Event "Checks And Captures"]
[Result "*"]

1. e4 e5 2. Qh5 Nc6 3. Qxf7+ *
""".strip()
        )
    )

    output = analyze_style(import_result).to_dict()

    assert output["feature_schema_version"] == "1.1"
    white_features = output["by_side"]["white"]["features"]
    assert "capture_when_available" in white_features
    assert "checking_move" in white_features
    assert white_features["checking_move"]["profile_value"] > 0
    assert white_features["piece_activity"]["confidence"] > 0


def test_analyze_target_player_style_groups_games_by_target_side() -> None:
    import_result = import_pgn_stream(
        StringIO(
            """
[Event "Target White"]
[TargetSide "w"]
[Result "*"]

1. d4 d5 2. c4 e6 *

[Event "Target Black"]
[TargetSide "b"]
[Result "*"]

1. e4 c5 2. Nf3 d6 *
""".strip()
        )
    )

    profile = analyze_target_player_style(import_result)

    assert profile.games == 2
    assert profile.positions == 4
    assert profile.by_side["white"].games == 1
    assert profile.by_side["black"].games == 1
    assert profile.by_side["white"].opening.first_moves == {"d4": 1}
    assert profile.by_side["black"].opening.first_moves == {"c5": 1}
    assert profile.by_side["white"].tendencies.played_moves == 2
    assert profile.by_side["black"].tendencies.played_moves == 2
