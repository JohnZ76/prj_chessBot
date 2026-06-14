from dataclasses import dataclass, field
import json
from typing import Protocol
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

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
    model: str = ""
    fallback_used: bool = False
    warnings: tuple[str, ...] = ()
    schema_version: str = STYLE_PROFILE_V2_SCHEMA_VERSION
    feature_schema_version: str = FEATURE_SCHEMA_VERSION

    def to_dict(self) -> dict[str, object]:
        return {
            "schema_version": self.schema_version,
            "feature_schema_version": self.feature_schema_version,
            "provider": self.provider,
            "model": self.model,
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
    model: str = ""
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
            model="mock",
            fallback_used=True,
            warnings=("mock provider used; no real AI provider has been called",),
            by_side={
                side: _mock_side_profile(side, rule_based_profile.by_side[side])
                for side in sides
            },
        )


class OpenAIStyleProfileError(RuntimeError):
    pass


class OpenAIResponsesClient:
    endpoint = "https://api.openai.com/v1/responses"

    def __init__(self, *, api_key: str, timeout: float) -> None:
        self.api_key = api_key
        self.timeout = timeout

    def create_response(self, payload: dict[str, object]) -> dict[str, object]:
        request = Request(
            self.endpoint,
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        try:
            with urlopen(request, timeout=self.timeout) as response:
                return json.loads(response.read().decode("utf-8"))
        except HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")
            raise OpenAIStyleProfileError(f"OpenAI request failed: {exc.code} {detail}") from exc
        except URLError as exc:
            raise OpenAIStyleProfileError(f"OpenAI request failed: {exc.reason}") from exc
        except TimeoutError as exc:
            raise OpenAIStyleProfileError("OpenAI request timed out") from exc
        except json.JSONDecodeError as exc:
            raise OpenAIStyleProfileError("OpenAI response was not valid JSON") from exc


class OpenAIStyleProfileProvider:
    name = "openai"

    def __init__(
        self,
        *,
        api_key: str,
        model: str,
        timeout: float,
        client: OpenAIResponsesClient | None = None,
    ) -> None:
        self.api_key = api_key
        self.model = model
        self.timeout = timeout
        self.client = client or OpenAIResponsesClient(api_key=api_key, timeout=timeout)

    def analyze_style(
        self,
        *,
        pgn_text: str,
        rule_based_profile: StyleProfile,
        style_side: str,
    ) -> RawAiStyleProfile:
        if not self.api_key:
            raise OpenAIStyleProfileError("OPENAI_API_KEY is not configured")

        response = self.client.create_response(
            _openai_payload(
                model=self.model,
                pgn_text=pgn_text,
                rule_based_profile=rule_based_profile,
                style_side=style_side,
            )
        )
        profile_json = _extract_response_json(response)
        return _raw_profile_from_json(
            payload=profile_json,
            provider=self.name,
            model=self.model,
        )


class GeminiStyleProfileError(RuntimeError):
    pass


class GeminiClient:
    endpoint_template = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"

    def __init__(self, *, api_key: str, timeout: float) -> None:
        self.api_key = api_key
        self.timeout = timeout

    def generate_content(self, *, model: str, payload: dict[str, object]) -> dict[str, object]:
        endpoint = self.endpoint_template.format(
            model=quote(model, safe=""),
            api_key=quote(self.api_key, safe=""),
        )
        request = Request(
            endpoint,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urlopen(request, timeout=self.timeout) as response:
                return json.loads(response.read().decode("utf-8"))
        except HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")
            raise GeminiStyleProfileError(f"Gemini request failed: {exc.code} {detail}") from exc
        except URLError as exc:
            raise GeminiStyleProfileError(f"Gemini request failed: {exc.reason}") from exc
        except TimeoutError as exc:
            raise GeminiStyleProfileError("Gemini request timed out") from exc
        except json.JSONDecodeError as exc:
            raise GeminiStyleProfileError("Gemini response was not valid JSON") from exc


class GeminiStyleProfileProvider:
    name = "gemini"

    def __init__(
        self,
        *,
        api_key: str,
        model: str,
        timeout: float,
        client: GeminiClient | None = None,
    ) -> None:
        self.api_key = api_key
        self.model = model
        self.timeout = timeout
        self.client = client or GeminiClient(api_key=api_key, timeout=timeout)

    def analyze_style(
        self,
        *,
        pgn_text: str,
        rule_based_profile: StyleProfile,
        style_side: str,
    ) -> RawAiStyleProfile:
        if not self.api_key:
            raise GeminiStyleProfileError("GEMINI_API_KEY is not configured")

        response = self.client.generate_content(
            model=self.model,
            payload=_gemini_payload(
                pgn_text=pgn_text,
                rule_based_profile=rule_based_profile,
                style_side=style_side,
            ),
        )
        profile_json = _extract_gemini_response_json(response)
        return _raw_profile_from_json(
            payload=profile_json,
            provider=self.name,
            model=self.model,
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
        model=raw_profile.model,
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


def _openai_payload(
    *,
    model: str,
    pgn_text: str,
    rule_based_profile: StyleProfile,
    style_side: str,
) -> dict[str, object]:
    return {
        "model": model,
        "input": [
            {
                "role": "system",
                "content": (
                    "You are a chess style analyst for ChessBot Version 1.2. "
                    "Analyze the source player's style before a game. Do not recommend "
                    "specific moves for the current position. Use only the provided feature keys."
                ),
            },
            {
                "role": "user",
                "content": json.dumps(
                    {
                        "task": "Create an AI-assisted Style Profile v2 from PGN and the rule-based profile.",
                        "style_side": style_side,
                        "allowed_feature_keys": list(FEATURE_NAMES),
                        "rules": [
                            "feature_preferences and feature_weights must both include every allowed feature key.",
                            "All feature keys must come from allowed_feature_keys.",
                            "All numeric values must be between 0.0 and 1.0.",
                            "Use feature_weights to express how important each feature is for identifying the player's style.",
                            "Use feature_preferences to express the player's preference strength for each feature.",
                            "AI does not play moves; it only enriches the style profile.",
                        ],
                        "rule_based_profile": rule_based_profile.to_dict(),
                        "pgn_text": pgn_text,
                    },
                    ensure_ascii=False,
                ),
            },
        ],
        "text": {
            "format": {
                "type": "json_schema",
                "name": "style_profile_v2",
                "schema": _openai_response_schema(style_side),
            }
        },
    }


def _gemini_payload(
    *,
    pgn_text: str,
    rule_based_profile: StyleProfile,
    style_side: str,
) -> dict[str, object]:
    prompt = json.dumps(
        {
            "task": "Create an AI-assisted Style Profile v2 from PGN and the rule-based profile.",
            "style_side": style_side,
            "allowed_feature_keys": list(FEATURE_NAMES),
            "rules": [
                "feature_preferences and feature_weights must both include every allowed feature key.",
                "All feature keys must come from allowed_feature_keys.",
                "All numeric values must be between 0.0 and 1.0.",
                "Use feature_weights to express how important each feature is for identifying the player's style.",
                "Use feature_preferences to express the player's preference strength for each feature.",
                "AI does not play moves; it only enriches the style profile.",
            ],
            "rule_based_profile": rule_based_profile.to_dict(),
            "pgn_text": pgn_text,
        },
        ensure_ascii=False,
    )
    return {
        "systemInstruction": {
            "parts": [
                {
                    "text": (
                        "You are a chess style analyst for ChessBot Version 1.2. "
                        "Analyze the source player's style before a game. Do not recommend "
                        "specific moves for the current position. Use only the provided feature keys."
                    )
                }
            ]
        },
        "contents": [
            {
                "role": "user",
                "parts": [{"text": prompt}],
            }
        ],
        "generationConfig": {
            "response_mime_type": "application/json",
            "response_schema": _gemini_response_schema(style_side),
        },
    }


def _openai_response_schema(style_side: str) -> dict[str, object]:
    side_schema = {
        "type": "object",
        "properties": {
            "style_summary": {"type": "string"},
            "feature_preferences": _feature_value_schema(),
            "feature_weights": _feature_value_schema(),
            "preferred_plans": {
                "type": "array",
                "items": {"type": "string"},
            },
            "avoidances": {
                "type": "array",
                "items": {"type": "string"},
            },
        },
        "required": [
            "style_summary",
            "feature_preferences",
            "feature_weights",
            "preferred_plans",
            "avoidances",
        ],
        "additionalProperties": False,
    }
    return {
        "type": "object",
        "properties": {
            "by_side": {
                "type": "object",
                "properties": {
                    side: side_schema
                    for side in _requested_sides(style_side)
                },
                "required": list(_requested_sides(style_side)),
                "additionalProperties": False,
            }
        },
        "required": ["by_side"],
        "additionalProperties": False,
    }


def _gemini_response_schema(style_side: str) -> dict[str, object]:
    side_schema = {
        "type": "OBJECT",
        "properties": {
            "style_summary": {"type": "STRING"},
            "feature_preferences": _gemini_feature_value_schema(),
            "feature_weights": _gemini_feature_value_schema(),
            "preferred_plans": {
                "type": "ARRAY",
                "items": {"type": "STRING"},
            },
            "avoidances": {
                "type": "ARRAY",
                "items": {"type": "STRING"},
            },
        },
        "required": [
            "style_summary",
            "feature_preferences",
            "feature_weights",
            "preferred_plans",
            "avoidances",
        ],
    }
    return {
        "type": "OBJECT",
        "properties": {
            "by_side": {
                "type": "OBJECT",
                "properties": {
                    side: side_schema
                    for side in _requested_sides(style_side)
                },
                "required": list(_requested_sides(style_side)),
            }
        },
        "required": ["by_side"],
    }


def _gemini_feature_value_schema() -> dict[str, object]:
    return {
        "type": "OBJECT",
        "properties": {
            name: {"type": "NUMBER"}
            for name in FEATURE_NAMES
        },
        "required": list(FEATURE_NAMES),
    }


def _feature_value_schema() -> dict[str, object]:
    return {
        "type": "object",
        "properties": {
            name: {"type": "number", "minimum": 0.0, "maximum": 1.0}
            for name in FEATURE_NAMES
        },
        "required": list(FEATURE_NAMES),
        "additionalProperties": False,
    }


def _extract_response_json(response: dict[str, object]) -> dict[str, object]:
    text = response.get("output_text")
    if not isinstance(text, str):
        text = _extract_nested_output_text(response)
    if not text:
        raise OpenAIStyleProfileError("OpenAI response did not include output text")

    try:
        payload = json.loads(text)
    except json.JSONDecodeError as exc:
        raise OpenAIStyleProfileError("OpenAI output text was not valid JSON") from exc

    if not isinstance(payload, dict):
        raise OpenAIStyleProfileError("OpenAI output JSON must be an object")
    return payload


def _extract_gemini_response_json(response: dict[str, object]) -> dict[str, object]:
    candidates = response.get("candidates")
    if not isinstance(candidates, list) or not candidates:
        raise GeminiStyleProfileError("Gemini response did not include candidates")
    first = candidates[0]
    if not isinstance(first, dict):
        raise GeminiStyleProfileError("Gemini candidate was not an object")
    content = first.get("content")
    if not isinstance(content, dict):
        raise GeminiStyleProfileError("Gemini candidate did not include content")
    parts = content.get("parts")
    if not isinstance(parts, list):
        raise GeminiStyleProfileError("Gemini content did not include parts")

    text = "".join(
        part.get("text", "")
        for part in parts
        if isinstance(part, dict) and isinstance(part.get("text"), str)
    )
    if not text:
        raise GeminiStyleProfileError("Gemini response did not include text")
    try:
        payload = json.loads(text)
    except json.JSONDecodeError as exc:
        raise GeminiStyleProfileError("Gemini output text was not valid JSON") from exc
    if not isinstance(payload, dict):
        raise GeminiStyleProfileError("Gemini output JSON must be an object")
    return payload


def _extract_nested_output_text(response: dict[str, object]) -> str:
    output = response.get("output")
    if not isinstance(output, list):
        return ""

    chunks: list[str] = []
    for item in output:
        if not isinstance(item, dict):
            continue
        content = item.get("content")
        if not isinstance(content, list):
            continue
        for part in content:
            if isinstance(part, dict) and isinstance(part.get("text"), str):
                chunks.append(part["text"])
    return "".join(chunks)


def _raw_profile_from_json(
    *,
    payload: dict[str, object],
    provider: str,
    model: str,
) -> RawAiStyleProfile:
    by_side_payload = payload.get("by_side")
    if not isinstance(by_side_payload, dict):
        raise OpenAIStyleProfileError("OpenAI output missing by_side object")

    by_side: dict[str, RawAiSideProfile] = {}
    for side, side_payload in by_side_payload.items():
        if side not in {"white", "black"} or not isinstance(side_payload, dict):
            continue
        by_side[side] = RawAiSideProfile(
            style_summary=_string_value(side_payload.get("style_summary")),
            feature_preferences=_float_map(side_payload.get("feature_preferences")),
            feature_weights=_float_map(side_payload.get("feature_weights")),
            preferred_plans=_string_tuple(side_payload.get("preferred_plans")),
            avoidances=_string_tuple(side_payload.get("avoidances")),
        )

    return RawAiStyleProfile(
        by_side=by_side,
        provider=provider,
        model=model,
        fallback_used=False,
    )


def _float_map(value: object) -> dict[str, float]:
    if not isinstance(value, dict):
        return {}
    result: dict[str, float] = {}
    for key, item in value.items():
        if isinstance(key, str) and isinstance(item, int | float):
            result[key] = float(item)
    return result


def _string_tuple(value: object) -> tuple[str, ...]:
    if not isinstance(value, list):
        return ()
    return tuple(str(item) for item in value)


def _string_value(value: object) -> str:
    return value if isinstance(value, str) else ""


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
