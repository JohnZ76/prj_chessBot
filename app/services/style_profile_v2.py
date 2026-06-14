from dataclasses import dataclass, field
from typing import Protocol

from app.services.style_analyzer import SideStyleProfile, StyleProfile
from app.services.style_features import FEATURE_NAMES, FEATURE_SCHEMA_VERSION, StyleFeatureProfile, clamp01


STYLE_PROFILE_V2_SCHEMA_VERSION = "1.2"


@dataclass(frozen=True)
class SideStyleProfileV2:
    style_summary: str
    feature_preferences: dict[str, float]
    feature_weights: dict[str, float]
    preferred_plans: tuple[str, ...] = ()
    avoidances: tuple[str, ...] = ()
    source: str = "mock"

    def to_dict(self) -> dict[str, object]:
        return {
            "style_summary": self.style_summary,
            "feature_preferences": self.feature_preferences,
            "feature_weights": self.feature_weights,
            "preferred_plans": list(self.preferred_plans),
            "avoidances": list(self.avoidances),
            "source": self.source,
        }


@dataclass(frozen=True)
class StyleProfileV2:
    by_side: dict[str, SideStyleProfileV2]
    combined_profile: StyleProfile
    provider: str
    fallback_used: bool = False
    warnings: tuple[str, ...] = ()
    schema_version: str = STYLE_PROFILE_V2_SCHEMA_VERSION
    feature_schema_version: str = FEATURE_SCHEMA_VERSION

    def to_dict(self) -> dict[str, object]:
        return {
            "schema_version": self.schema_version,
            "feature_schema_version": self.feature_schema_version,
            "provider": self.provider,
            "fallback_used": self.fallback_used,
            "warnings": list(self.warnings),
            "by_side": {
                side: profile.to_dict()
                for side, profile in self.by_side.items()
            },
            "combined_profile": self.combined_profile.to_dict(),
        }


@dataclass(frozen=True)
class RawAiSideProfile:
    style_summary: str = ""
    feature_preferences: dict[str, float] = field(default_factory=dict)
    feature_weights: dict[str, float] = field(default_factory=dict)
    preferred_plans: tuple[str, ...] = ()
    avoidances: tuple[str, ...] = ()


@dataclass(frozen=True)
class RawAiStyleProfile:
    by_side: dict[str, RawAiSideProfile]
    provider: str
    fallback_used: bool = False
    warnings: tuple[str, ...] = ()


class AiStyleProfileProvider(Protocol):
    name: str

    def analyze_style(
        self,
        *,
        pgn_text: str,
        rule_based_profile: StyleProfile,
        style_side: str,
    ) -> RawAiStyleProfile:
        ...


class MockAiStyleProfileProvider:
    name = "mock"

    def analyze_style(
        self,
        *,
        pgn_text: str,
        rule_based_profile: StyleProfile,
        style_side: str,
    ) -> RawAiStyleProfile:
        sides = _requested_sides(style_side)
        return RawAiStyleProfile(
            provider=self.name,
            fallback_used=True,
            warnings=("mock provider used; no real AI provider has been called",),
            by_side={
                side: _mock_side_profile(side, rule_based_profile.by_side[side])
                for side in sides
            },
        )


def build_style_profile_v2(
    *,
    pgn_text: str,
    rule_based_profile: StyleProfile,
    style_side: str = "both",
    provider: AiStyleProfileProvider | None = None,
) -> StyleProfileV2:
    selected_provider = provider or MockAiStyleProfileProvider()
    raw_profile = selected_provider.analyze_style(
        pgn_text=pgn_text,
        rule_based_profile=rule_based_profile,
        style_side=style_side,
    )
    return validate_and_merge_style_profile_v2(
        raw_profile=raw_profile,
        rule_based_profile=rule_based_profile,
        style_side=style_side,
    )


def validate_and_merge_style_profile_v2(
    *,
    raw_profile: RawAiStyleProfile,
    rule_based_profile: StyleProfile,
    style_side: str = "both",
) -> StyleProfileV2:
    warnings = list(raw_profile.warnings)
    sides = _requested_sides(style_side)
    combined_by_side: dict[str, SideStyleProfile] = dict(rule_based_profile.by_side)
    v2_by_side: dict[str, SideStyleProfileV2] = {}

    for side in sides:
        raw_side = raw_profile.by_side.get(side)
        if raw_side is None:
            warnings.append(f"AI profile missing side '{side}'; rule-based profile used")
            raw_side = RawAiSideProfile()

        v2_side, side_warnings = _validate_side_profile(
            side=side,
            raw_side=raw_side,
            rule_side=rule_based_profile.by_side[side],
            provider=raw_profile.provider,
        )
        warnings.extend(side_warnings)
        v2_by_side[side] = v2_side
        combined_by_side[side] = _merge_side_profile(
            rule_based_profile.by_side[side],
            v2_side,
        )

    return StyleProfileV2(
        by_side=v2_by_side,
        combined_profile=StyleProfile(
            games=rule_based_profile.games,
            positions=rule_based_profile.positions,
            by_side=combined_by_side,
            feature_schema_version=rule_based_profile.feature_schema_version,
        ),
        provider=raw_profile.provider,
        fallback_used=raw_profile.fallback_used,
        warnings=tuple(warnings),
    )


def _validate_side_profile(
    *,
    side: str,
    raw_side: RawAiSideProfile,
    rule_side: SideStyleProfile,
    provider: str,
) -> tuple[SideStyleProfileV2, tuple[str, ...]]:
    warnings: list[str] = []
    preference_keys = set(raw_side.feature_preferences)
    weight_keys = set(raw_side.feature_weights)

    if preference_keys != weight_keys:
        warnings.append(f"{side}: feature_preferences and feature_weights keys differ")

    unknown_keys = (preference_keys | weight_keys) - set(FEATURE_NAMES)
    if unknown_keys:
        warnings.append(f"{side}: ignored unknown feature keys: {', '.join(sorted(unknown_keys))}")

    preferences: dict[str, float] = {}
    weights: dict[str, float] = {}
    for name in FEATURE_NAMES:
        rule_feature = rule_side.features.get(name)
        default_preference = rule_feature.profile_value if rule_feature else 0.5
        default_weight = rule_feature.weight if rule_feature else 0.0
        preferences[name] = clamp01(raw_side.feature_preferences.get(name, default_preference))
        weights[name] = clamp01(raw_side.feature_weights.get(name, default_weight))

    return (
        SideStyleProfileV2(
            style_summary=raw_side.style_summary or _fallback_summary(side, rule_side),
            feature_preferences=preferences,
            feature_weights=weights,
            preferred_plans=tuple(str(plan) for plan in raw_side.preferred_plans),
            avoidances=tuple(str(avoidance) for avoidance in raw_side.avoidances),
            source=provider,
        ),
        tuple(warnings),
    )


def _merge_side_profile(
    rule_side: SideStyleProfile,
    v2_side: SideStyleProfileV2,
) -> SideStyleProfile:
    features = {
        name: StyleFeatureProfile(
            profile_value=v2_side.feature_preferences[name],
            weight=v2_side.feature_weights[name],
            confidence=rule_side.features.get(
                name,
                StyleFeatureProfile(profile_value=0.5, weight=0.0, confidence=0.0),
            ).confidence,
            samples=rule_side.features.get(
                name,
                StyleFeatureProfile(profile_value=0.5, weight=0.0, confidence=0.0),
            ).samples,
        )
        for name in FEATURE_NAMES
    }
    return SideStyleProfile(
        games=rule_side.games,
        opening=rule_side.opening,
        castling=rule_side.castling,
        tendencies=rule_side.tendencies,
        features=features,
    )


def _mock_side_profile(side: str, rule_side: SideStyleProfile) -> RawAiSideProfile:
    feature_values = {
        name: rule_side.features[name].profile_value
        for name in FEATURE_NAMES
        if name in rule_side.features
    }
    feature_weights = {
        name: rule_side.features[name].weight
        for name in FEATURE_NAMES
        if name in rule_side.features
    }
    top_features = sorted(
        feature_values,
        key=lambda name: (feature_weights.get(name, 0.0), feature_values[name]),
        reverse=True,
    )[:2]
    quiet_features = sorted(feature_values, key=lambda name: feature_values[name])[:2]
    return RawAiSideProfile(
        style_summary=_fallback_summary(side, rule_side),
        feature_preferences=feature_values,
        feature_weights=feature_weights,
        preferred_plans=tuple(f"lean on {name.replace('_', ' ')}" for name in top_features),
        avoidances=tuple(f"low emphasis on {name.replace('_', ' ')}" for name in quiet_features),
    )


def _fallback_summary(side: str, rule_side: SideStyleProfile) -> str:
    return (
        f"{side.title()} style profile derived from Version 1.1 rule-based "
        f"features across {rule_side.games} game(s)."
    )


def _requested_sides(style_side: str) -> tuple[str, ...]:
    if style_side == "both":
        return ("white", "black")
    if style_side in {"white", "black"}:
        return (style_side,)
    raise ValueError("style_side must be white, black, or both")
