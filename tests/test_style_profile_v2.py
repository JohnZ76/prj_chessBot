import chess

from app.services.stockfish_engine import CandidateMove
from app.services.style_analyzer import (
    CastlingProfile,
    MoveTendencyProfile,
    OpeningProfile,
    SideStyleProfile,
    StyleProfile,
)
from app.services.style_features import FEATURE_NAMES, StyleFeatureProfile
from app.services.style_profile_v2 import (
    GeminiStyleProfileProvider,
    OpenAIStyleProfileProvider,
    RawAiSideProfile,
    RawAiStyleProfile,
    build_style_profile_v2,
    validate_and_merge_style_profile_v2,
)
from app.services.style_selector import StyleWeights, score_style_moves


def test_style_profile_v2_uses_complete_v11_feature_key_sets() -> None:
    profile_v2 = build_style_profile_v2(
        pgn_text='[Event "Style"]\n[Result "*"]\n\n1. e4 e5 *',
        rule_based_profile=_style_profile(),
        style_side="white",
    )

    white = profile_v2.by_side["white"]

    assert profile_v2.schema_version == "1.2"
    assert profile_v2.feature_schema_version == "1.1"
    assert tuple(white.feature_preferences) == FEATURE_NAMES
    assert tuple(white.feature_weights) == FEATURE_NAMES
    assert set(white.feature_preferences) == set(white.feature_weights)
    assert "white" in profile_v2.combined_profile.by_side
    assert "black" in profile_v2.combined_profile.by_side


def test_style_profile_v2_filters_unknown_features_and_warns() -> None:
    rule_profile = _style_profile()
    raw_profile = RawAiStyleProfile(
        provider="test",
        by_side={
            "white": RawAiSideProfile(
                style_summary="Sharp attacking player.",
                feature_preferences={
                    "king_attack": 0.9,
                    "invented_feature": 0.8,
                },
                feature_weights={
                    "king_attack": 0.7,
                },
                preferred_plans=("kingside pressure",),
                avoidances=("early queen trades",),
            ),
        },
    )

    profile_v2 = validate_and_merge_style_profile_v2(
        raw_profile=raw_profile,
        rule_based_profile=rule_profile,
        style_side="white",
    )
    white = profile_v2.by_side["white"]

    assert "invented_feature" not in white.feature_preferences
    assert "invented_feature" not in white.feature_weights
    assert white.feature_preferences["king_attack"] == 0.9
    assert white.feature_weights["king_attack"] == 0.7
    assert white.feature_preferences["queen_trade"] == rule_profile.by_side["white"].features["queen_trade"].profile_value
    assert any("unknown feature keys" in warning for warning in profile_v2.warnings)
    assert any("keys differ" in warning for warning in profile_v2.warnings)


def test_score_style_moves_accepts_style_profile_v2_wrapper() -> None:
    board = chess.Board()
    candidates = (
        CandidateMove(
            rank=1,
            move=chess.Move.from_uci("d2d4"),
            san="d4",
            score_cp=30,
            mate_in=None,
            pv=(chess.Move.from_uci("d2d4"),),
        ),
        CandidateMove(
            rank=2,
            move=chess.Move.from_uci("e2e4"),
            san="e4",
            score_cp=20,
            mate_in=None,
            pv=(chess.Move.from_uci("e2e4"),),
        ),
    )
    profile_v2 = build_style_profile_v2(
        pgn_text='[Event "Style"]\n[Result "*"]\n\n1. e4 e5 *',
        rule_based_profile=_style_profile(),
        style_side="white",
    )

    scored = score_style_moves(
        board,
        candidates,
        profile_v2,
        weights=StyleWeights(engine=0.25, style=0.75, randomness=0),
        style_side="white",
    )

    assert scored[0].candidate.move == chess.Move.from_uci("e2e4")
    assert scored[0].style_report is not None
    assert scored[0].style_report.feature_scores


def test_openai_provider_parses_structured_response() -> None:
    class FakeClient:
        def __init__(self) -> None:
            self.payload: dict[str, object] | None = None

        def create_response(self, payload: dict[str, object]) -> dict[str, object]:
            self.payload = payload
            return {
                "output_text": (
                    '{"by_side":{"white":{"style_summary":"Active attacking style.",'
                    '"feature_preferences":{"king_attack":0.9,"simplification":0.2},'
                    '"feature_weights":{"king_attack":0.8,"simplification":0.7},'
                    '"preferred_plans":["kingside pressure"],'
                    '"avoidances":["early simplification"]}}}'
                )
            }

    fake_client = FakeClient()
    provider = OpenAIStyleProfileProvider(
        api_key="test-key",
        model="test-model",
        timeout=5,
        client=fake_client,
    )

    raw_profile = provider.analyze_style(
        pgn_text='[Event "Style"]\n[Result "*"]\n\n1. e4 e5 *',
        rule_based_profile=_style_profile(),
        style_side="white",
    )

    assert raw_profile.provider == "openai"
    assert raw_profile.model == "test-model"
    assert raw_profile.by_side["white"].feature_preferences["king_attack"] == 0.9
    assert fake_client.payload is not None
    assert fake_client.payload["model"] == "test-model"


def test_gemini_provider_parses_structured_response() -> None:
    class FakeClient:
        def __init__(self) -> None:
            self.model = ""
            self.payload: dict[str, object] | None = None

        def generate_content(self, *, model: str, payload: dict[str, object]) -> dict[str, object]:
            self.model = model
            self.payload = payload
            return {
                "candidates": [
                    {
                        "content": {
                            "parts": [
                                {
                                    "text": (
                                        '{"by_side":{"black":{"style_summary":"Counterattacking style.",'
                                        '"feature_preferences":{"king_attack":0.8,"simplification":0.3},'
                                        '"feature_weights":{"king_attack":0.9,"simplification":0.6},'
                                        '"preferred_plans":["counterplay"],'
                                        '"avoidances":["passive defense"]}}}'
                                    )
                                }
                            ]
                        }
                    }
                ]
            }

    fake_client = FakeClient()
    provider = GeminiStyleProfileProvider(
        api_key="test-key",
        model="gemini-test",
        timeout=5,
        client=fake_client,
    )

    raw_profile = provider.analyze_style(
        pgn_text='[Event "Style"]\n[TargetSide "b"]\n[Result "*"]\n\n1. e4 e5 *',
        rule_based_profile=_style_profile(),
        style_side="black",
    )

    assert raw_profile.provider == "gemini"
    assert raw_profile.model == "gemini-test"
    assert raw_profile.by_side["black"].feature_weights["king_attack"] == 0.9
    assert fake_client.model == "gemini-test"
    assert fake_client.payload is not None
    assert fake_client.payload["generationConfig"]["response_mime_type"] == "application/json"


def _style_profile() -> StyleProfile:
    side = SideStyleProfile(
        games=10,
        opening=OpeningProfile(first_moves={"e4": 8, "d4": 2}, lines={}),
        castling=CastlingProfile(kingside=5, queenside=0, uncastled=5, average_castle_ply=8),
        tendencies=MoveTendencyProfile(
            played_moves=20,
            captures=6,
            capture_opportunities=10,
            captures_when_available=6,
            queen_trades=1,
        ),
        features={
            name: StyleFeatureProfile(
                profile_value=0.5,
                weight=0.5,
                confidence=1.0,
                samples=5,
            )
            for name in FEATURE_NAMES
        }
        | {
            "opening_first_move": StyleFeatureProfile(
                profile_value=1.0,
                weight=1.0,
                confidence=1.0,
                samples=10,
            ),
            "queen_trade": StyleFeatureProfile(
                profile_value=0.1,
                weight=0.7,
                confidence=0.5,
                samples=1,
            ),
        },
    )
    return StyleProfile(
        games=10,
        positions=40,
        by_side={"white": side, "black": side},
    )
