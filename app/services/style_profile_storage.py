import json
import re
from copy import deepcopy
from pathlib import Path

from app.services.style_features import FEATURE_NAMES


PROFILE_STORAGE_DIR = Path("games/style_profiles")
LATEST_PROFILE_PATH = PROFILE_STORAGE_DIR / "latest_style_profile_v2.json"
ACTIVE_PROFILE_PATH = PROFILE_STORAGE_DIR / "active_style_profile_v2.json"


def save_style_profile_document(payload: dict[str, object], path: Path = LATEST_PROFILE_PATH) -> str:
    PROFILE_STORAGE_DIR.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return str(path)


def save_active_style_profile_from_text(profile_text: str) -> tuple[str, dict[str, object]]:
    profile = parse_style_profile_text(profile_text)
    document = {
        "combined_profile": profile,
        "target_side": _active_side_from_profile_text(profile_text, profile),
        "source": "manual_text",
    }
    saved_path = save_style_profile_document(document, ACTIVE_PROFILE_PATH)
    return saved_path, profile


def save_active_target_player_profile(
    *,
    player_name: str,
    profile: dict[str, object],
) -> str:
    document = {
        "combined_profile": profile,
        "target_player": player_name,
        "auto_select_side": True,
        "source": "target_player",
    }
    return save_style_profile_document(document, ACTIVE_PROFILE_PATH)


def load_active_style_profile() -> tuple[dict[str, object], str | None] | None:
    if not ACTIVE_PROFILE_PATH.exists():
        return None
    payload = json.loads(ACTIVE_PROFILE_PATH.read_text(encoding="utf-8"))
    if isinstance(payload, dict) and isinstance(payload.get("combined_profile"), dict):
        if payload.get("auto_select_side") is True:
            return payload["combined_profile"], None
        target_side = payload.get("target_side")
        return payload["combined_profile"], target_side if target_side in {"white", "black"} else "black"
    if isinstance(payload, dict) and isinstance(payload.get("by_side"), dict):
        return payload, "black"
    return None


def parse_style_profile_text(profile_text: str) -> dict[str, object]:
    text = profile_text.strip()
    if not text:
        raise ValueError("Style profile text is empty.")

    try:
        payload = json.loads(text)
    except json.JSONDecodeError:
        return _parse_formatted_profile_text(text)

    if isinstance(payload, dict) and isinstance(payload.get("combined_profile"), dict):
        return _profile_with_ai_style_parameters(payload)
    if isinstance(payload, dict) and isinstance(payload.get("by_side"), dict):
        return payload
    if isinstance(payload, dict) and isinstance(payload.get("ai_profile"), dict):
        combined = payload.get("combined_profile")
        if isinstance(combined, dict):
            return combined
    raise ValueError("Style profile JSON must include combined_profile or by_side.")


def _profile_with_ai_style_parameters(payload: dict[str, object]) -> dict[str, object]:
    combined_profile = deepcopy(payload["combined_profile"])
    ai_style_parameters = payload.get("ai_style_parameters")
    if not isinstance(combined_profile, dict) or not isinstance(ai_style_parameters, dict):
        return combined_profile

    by_side = combined_profile.get("by_side")
    if not isinstance(by_side, dict):
        return combined_profile

    for side in ("white", "black"):
        side_parameters = ai_style_parameters.get(side)
        side_profile = by_side.get(side)
        if not isinstance(side_parameters, dict) or not isinstance(side_profile, dict):
            continue

        preferences = side_parameters.get("feature_preferences")
        weights = side_parameters.get("feature_weights")
        if not isinstance(preferences, dict) or not isinstance(weights, dict):
            continue

        features = side_profile.setdefault("features", {})
        if not isinstance(features, dict):
            continue

        for name in FEATURE_NAMES:
            if name not in preferences or name not in weights:
                continue
            existing = features.get(name)
            feature = dict(existing) if isinstance(existing, dict) else {}
            feature["profile_value"] = _clamp01_float(preferences[name])
            feature["weight"] = _clamp01_float(weights[name])
            feature["confidence"] = _clamp01_float(feature.get("confidence", 1.0))
            feature["samples"] = int(feature.get("samples", 0) or 0)
            features[name] = feature

        for metadata_key in ("style_summary", "preferred_plans", "avoidances"):
            if metadata_key in side_parameters:
                side_profile[metadata_key] = deepcopy(side_parameters[metadata_key])

    return combined_profile


def _clamp01_float(value: object) -> float:
    return max(0.0, min(1.0, float(value)))


def _parse_formatted_profile_text(text: str) -> dict[str, object]:
    side = _side_from_text(text)
    features = _features_from_text(text)
    if not features:
        raise ValueError("Could not find feature values in style profile text.")

    side_profile = _side_profile(features)
    return {
        "games": 0,
        "positions": 0,
        "feature_schema_version": "1.1",
        "by_side": {
            "white": side_profile if side == "white" else _side_profile({}),
            "black": side_profile if side == "black" else _side_profile({}),
        },
    }


def _side_from_text(text: str) -> str:
    if "黑方风格" in text or "/ BLACK" in text or "\nBLACK" in text:
        return "black"
    if "白方风格" in text or "/ WHITE" in text or "\nWHITE" in text:
        return "white"
    return "black"


def _active_side_from_profile_text(text: str, profile: dict[str, object]) -> str:
    if text.lstrip().startswith("{"):
        by_side = profile.get("by_side") if isinstance(profile, dict) else None
        if isinstance(by_side, dict):
            for candidate in ("black", "white"):
                side_profile = by_side.get(candidate)
                if isinstance(side_profile, dict) and side_profile.get("features"):
                    return candidate
        return "black"

    side = _side_from_text(text)
    if side in {"white", "black"}:
        return side
    by_side = profile.get("by_side") if isinstance(profile, dict) else None
    if isinstance(by_side, dict):
        for candidate in ("black", "white"):
            side_profile = by_side.get(candidate)
            if isinstance(side_profile, dict) and side_profile.get("features"):
                return candidate
    return "black"


def _features_from_text(text: str) -> dict[str, tuple[float, float]]:
    pattern = re.compile(
        r"\[(?P<name>[a-z_]+)\]:[^\n]*?Preference[^\d]*"
        r"(?P<preference>[0-9.]+)[^\n]*?Weight[^\d]*(?P<weight>[0-9.]+)"
    )
    features: dict[str, tuple[float, float]] = {}
    for match in pattern.finditer(text):
        name = match.group("name")
        if name in FEATURE_NAMES:
            features[name] = (
                float(match.group("preference")),
                float(match.group("weight")),
            )
    return features


def _side_profile(features: dict[str, tuple[float, float]]) -> dict[str, object]:
    return {
        "games": 0,
        "opening": {"first_moves": {}, "lines": {}},
        "castling": {
            "kingside": 0,
            "queenside": 0,
            "uncastled": 0,
            "average_castle_ply": 0.0,
        },
        "tendencies": {
            "played_moves": 0,
            "captures": 0,
            "capture_opportunities": 0,
            "captures_when_available": 0,
            "queen_trades": 0,
        },
        "features": {
            name: {
                "profile_value": features.get(name, (0.5, 0.0))[0],
                "weight": features.get(name, (0.5, 0.0))[1],
                "confidence": 1.0 if name in features else 0.0,
                "samples": 0,
            }
            for name in FEATURE_NAMES
        },
    }
