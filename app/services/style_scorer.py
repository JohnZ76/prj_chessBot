from dataclasses import dataclass

from app.services.candidate_feature_analyzer import CandidateFeatureReport
from app.services.style_analyzer import SideStyleProfile
from app.services.style_features import CandidateFeature, StyleFeatureProfile, clamp01


@dataclass(frozen=True)
class FeatureScore:
    name: str
    profile_value: float
    candidate_value: float
    weight: float
    profile_confidence: float
    candidate_confidence: float
    effective_weight: float
    match_score: float
    contribution: float
    reason: str = ""

    def to_dict(self) -> dict[str, float | str]:
        return {
            "name": self.name,
            "profile_value": self.profile_value,
            "candidate_value": self.candidate_value,
            "weight": self.weight,
            "profile_confidence": self.profile_confidence,
            "candidate_confidence": self.candidate_confidence,
            "effective_weight": self.effective_weight,
            "match_score": self.match_score,
            "contribution": self.contribution,
            "reason": self.reason,
        }


@dataclass(frozen=True)
class StyleScoreReport:
    style_score: float
    effective_weight: float
    feature_scores: tuple[FeatureScore, ...]

    def to_dict(self) -> dict[str, float | list[dict[str, float | str]]]:
        return {
            "style_score": self.style_score,
            "effective_weight": self.effective_weight,
            "feature_scores": [
                feature.to_dict()
                for feature in self.feature_scores
            ],
        }


class StyleScorer:
    def score(
        self,
        profile: SideStyleProfile,
        candidate_report: CandidateFeatureReport,
    ) -> StyleScoreReport:
        feature_scores: list[FeatureScore] = []

        for name, profile_feature in profile.features.items():
            candidate_feature = candidate_report.features.get(name)
            if candidate_feature is None:
                continue

            feature_score = self._score_feature(
                name,
                profile_feature,
                candidate_feature,
                profile,
                candidate_report,
            )
            feature_scores.append(feature_score)

        effective_features = tuple(
            feature for feature in feature_scores
            if feature.effective_weight > 0
        )
        total_weight = sum(feature.effective_weight for feature in effective_features)
        if total_weight <= 0:
            return StyleScoreReport(
                style_score=0.5,
                effective_weight=0.0,
                feature_scores=tuple(feature_scores),
            )

        style_score = (
            sum(feature.contribution for feature in effective_features)
            / total_weight
        )
        return StyleScoreReport(
            style_score=clamp01(style_score),
            effective_weight=total_weight,
            feature_scores=tuple(feature_scores),
        )

    def _score_feature(
        self,
        name: str,
        profile_feature: StyleFeatureProfile,
        candidate_feature: CandidateFeature,
        profile: SideStyleProfile,
        candidate_report: CandidateFeatureReport,
    ) -> FeatureScore:
        profile_value = clamp01(profile_feature.profile_value)
        candidate_value = self._candidate_value(
            name,
            candidate_feature,
            profile,
            candidate_report,
        )
        weight = max(0.0, profile_feature.weight)
        profile_confidence = clamp01(profile_feature.confidence)
        candidate_confidence = clamp01(candidate_feature.confidence)
        effective_weight = weight * profile_confidence * candidate_confidence
        match_score = 1.0 - abs(profile_value - candidate_value)

        return FeatureScore(
            name=name,
            profile_value=profile_value,
            candidate_value=candidate_value,
            weight=weight,
            profile_confidence=profile_confidence,
            candidate_confidence=candidate_confidence,
            effective_weight=effective_weight,
            match_score=match_score,
            contribution=match_score * effective_weight,
            reason=candidate_feature.reason,
        )

    def _candidate_value(
        self,
        name: str,
        candidate_feature: CandidateFeature,
        profile: SideStyleProfile,
        candidate_report: CandidateFeatureReport,
    ) -> float:
        if name != "opening_first_move" or not profile.opening.first_moves:
            return clamp01(candidate_feature.candidate_value)

        total = sum(profile.opening.first_moves.values())
        if total == 0:
            return 0.0
        return clamp01(profile.opening.first_moves.get(candidate_report.san, 0) / total)
