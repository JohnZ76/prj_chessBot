import pytest

from app.services.candidate_feature_analyzer import CandidateFeatureReport
from app.services.style_analyzer import (
    CastlingProfile,
    MoveTendencyProfile,
    OpeningProfile,
    SideStyleProfile,
)
from app.services.style_features import CandidateFeature, StyleFeatureProfile
from app.services.style_scorer import StyleScorer


def test_style_scorer_uses_weighted_feature_match() -> None:
    profile = _side_profile(
        {
            "capture_when_available": StyleFeatureProfile(
                profile_value=0.75,
                weight=2.0,
                confidence=1.0,
                samples=8,
            ),
            "checking_move": StyleFeatureProfile(
                profile_value=0.10,
                weight=1.0,
                confidence=1.0,
                samples=4,
            ),
        }
    )
    candidate = CandidateFeatureReport(
        move="e4d5",
        san="exd5",
        features={
            "capture_when_available": CandidateFeature(
                candidate_value=1.0,
                confidence=1.0,
                reason="captures",
            ),
            "checking_move": CandidateFeature(
                candidate_value=0.0,
                confidence=1.0,
                reason="quiet",
            ),
        },
    )

    report = StyleScorer().score(profile, candidate)

    assert report.effective_weight == 3.0
    assert round(report.style_score, 4) == 0.8
    assert [feature.name for feature in report.feature_scores] == [
        "capture_when_available",
        "checking_move",
    ]


def test_style_scorer_ignores_zero_confidence_features() -> None:
    profile = _side_profile(
        {
            "capture_when_available": StyleFeatureProfile(
                profile_value=1.0,
                weight=1.0,
                confidence=1.0,
                samples=3,
            ),
            "castling": StyleFeatureProfile(
                profile_value=1.0,
                weight=10.0,
                confidence=1.0,
                samples=3,
            ),
        }
    )
    candidate = CandidateFeatureReport(
        move="g1f3",
        san="Nf3",
        features={
            "capture_when_available": CandidateFeature(
                candidate_value=1.0,
                confidence=1.0,
                reason="captures",
            ),
            "castling": CandidateFeature(
                candidate_value=0.0,
                confidence=0.0,
                reason="castling not available",
            ),
        },
    )

    report = StyleScorer().score(profile, candidate)

    assert report.style_score == 1.0
    assert [feature.name for feature in report.feature_scores] == [
        "capture_when_available",
        "castling",
    ]
    assert report.feature_scores[1].effective_weight == 0.0


def test_style_scorer_returns_neutral_score_without_effective_features() -> None:
    profile = _side_profile(
        {
            "capture_when_available": StyleFeatureProfile(
                profile_value=1.0,
                weight=1.0,
                confidence=0.0,
                samples=0,
            ),
        }
    )
    candidate = CandidateFeatureReport(
        move="g1f3",
        san="Nf3",
        features={
            "capture_when_available": CandidateFeature(
                candidate_value=0.0,
                confidence=0.0,
                reason="no capture available",
            ),
        },
    )

    report = StyleScorer().score(profile, candidate)

    assert report.style_score == 0.5
    assert report.effective_weight == 0.0
    assert [feature.name for feature in report.feature_scores] == ["capture_when_available"]
    assert report.feature_scores[0].effective_weight == 0.0


def test_style_scorer_matches_opening_first_move_by_san_frequency() -> None:
    profile = SideStyleProfile(
        games=10,
        opening=OpeningProfile(first_moves={"e4": 8, "d4": 2}),
        castling=CastlingProfile(),
        tendencies=MoveTendencyProfile(),
        features={
            "opening_first_move": StyleFeatureProfile(
                profile_value=1.0,
                weight=1.0,
                confidence=1.0,
                samples=10,
            ),
        },
    )
    e4_report = CandidateFeatureReport(
        move="e2e4",
        san="e4",
        features={
            "opening_first_move": CandidateFeature(
                candidate_value=1.0,
                confidence=1.0,
                reason="first move",
            ),
        },
    )
    d4_report = CandidateFeatureReport(
        move="d2d4",
        san="d4",
        features={
            "opening_first_move": CandidateFeature(
                candidate_value=1.0,
                confidence=1.0,
                reason="first move",
            ),
        },
    )

    e4_score = StyleScorer().score(profile, e4_report)
    d4_score = StyleScorer().score(profile, d4_report)

    assert e4_score.style_score == pytest.approx(0.8)
    assert d4_score.style_score == pytest.approx(0.2)


def _side_profile(
    features: dict[str, StyleFeatureProfile],
) -> SideStyleProfile:
    return SideStyleProfile(
        games=1,
        opening=OpeningProfile(),
        castling=CastlingProfile(),
        tendencies=MoveTendencyProfile(),
        features=features,
    )
