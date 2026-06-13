from dataclasses import asdict, dataclass


FEATURE_SCHEMA_VERSION = "1.1"

FEATURE_NAMES: tuple[str, ...] = (
    "opening_first_move",
    "capture_when_available",
    "queen_trade",
    "castling",
    "simplification",
    "complexity",
    "king_attack",
    "piece_activity",
    "material_risk",
    "center_control",
    "checking_move",
    "threat_creation",
)


@dataclass(frozen=True)
class StyleFeatureProfile:
    profile_value: float
    weight: float
    confidence: float
    samples: int = 0

    def to_dict(self) -> dict[str, float | int]:
        return asdict(self)


@dataclass(frozen=True)
class CandidateFeature:
    candidate_value: float
    confidence: float
    reason: str = ""

    def to_dict(self) -> dict[str, float | str]:
        return asdict(self)


def clamp01(value: float) -> float:
    return max(0.0, min(1.0, value))
