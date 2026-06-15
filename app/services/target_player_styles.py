from dataclasses import dataclass
import json
from pathlib import Path
import re

from app.services.style_profile_storage import parse_style_profile_text


TARGET_PLAYER_STYLES_DIR = Path("target_player_styles")
PLAYER_NAME_PATTERN = re.compile(r"^[A-Za-z]+$")


@dataclass(frozen=True)
class TargetPlayerStyle:
    name: str
    profile_path: Path
    combined_profile: dict[str, object]

    @property
    def has_white(self) -> bool:
        return _has_side_profile(self.combined_profile, "white")

    @property
    def has_black(self) -> bool:
        return _has_side_profile(self.combined_profile, "black")

    def summary(self) -> dict[str, object]:
        return {
            "name": self.name,
            "profile_path": str(self.profile_path),
            "has_white": self.has_white,
            "has_black": self.has_black,
        }

    def to_dict(self) -> dict[str, object]:
        return {
            **self.summary(),
            "combined_profile": self.combined_profile,
        }


def list_target_player_styles(
    root: Path | None = None,
) -> tuple[TargetPlayerStyle, ...]:
    root = root or TARGET_PLAYER_STYLES_DIR
    if not root.exists():
        return ()

    players: list[TargetPlayerStyle] = []
    for player_dir in sorted(root.iterdir(), key=lambda path: path.name.lower()):
        if not player_dir.is_dir():
            continue
        profile_path = player_dir / f"{player_dir.name}.json"
        if not profile_path.is_file():
            continue
        try:
            players.append(load_target_player_style(player_dir.name, root=root))
        except (ValueError, json.JSONDecodeError):
            continue
    return tuple(players)


def load_target_player_style(
    player_name: str,
    root: Path | None = None,
) -> TargetPlayerStyle:
    root = root or TARGET_PLAYER_STYLES_DIR
    if not _is_safe_player_name(player_name):
        raise ValueError("Player name must be a target_player_styles directory name.")

    profile_path = root / player_name / f"{player_name}.json"
    if not profile_path.is_file():
        raise FileNotFoundError(f"Target player profile not found: {profile_path}")

    profile_text = profile_path.read_text(encoding="utf-8")
    combined_profile = parse_style_profile_text(profile_text)
    _validate_combined_profile(combined_profile)
    return TargetPlayerStyle(
        name=player_name,
        profile_path=profile_path,
        combined_profile=combined_profile,
    )


def save_target_player_style_from_text(
    *,
    player_name: str,
    profile_text: str,
    root: Path | None = None,
) -> TargetPlayerStyle:
    combined_profile = parse_style_profile_text(profile_text)
    return save_target_player_style(
        player_name=player_name,
        combined_profile=combined_profile,
        root=root,
    )


def save_target_player_style(
    *,
    player_name: str,
    combined_profile: dict[str, object],
    root: Path | None = None,
) -> TargetPlayerStyle:
    root = root or TARGET_PLAYER_STYLES_DIR
    validate_new_player_name(player_name)
    _validate_combined_profile(combined_profile)

    player_dir = root / player_name
    player_dir.mkdir(parents=True, exist_ok=True)
    profile_path = player_dir / f"{player_name}.json"
    payload = {
        "player_name": player_name,
        "combined_profile": combined_profile,
    }
    profile_path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return TargetPlayerStyle(
        name=player_name,
        profile_path=profile_path,
        combined_profile=combined_profile,
    )


def validate_new_player_name(player_name: str) -> None:
    if not PLAYER_NAME_PATTERN.fullmatch(player_name):
        raise ValueError("Player name must contain English letters only.")


def _is_safe_player_name(player_name: str) -> bool:
    return (
        bool(player_name)
        and "/" not in player_name
        and "\\" not in player_name
        and player_name not in {".", ".."}
    )


def _validate_combined_profile(profile: dict[str, object]) -> None:
    by_side = profile.get("by_side")
    if not isinstance(by_side, dict):
        raise ValueError("Target player profile must include by_side.")
    missing_sides = {"white", "black"} - set(by_side)
    if missing_sides:
        missing = ", ".join(sorted(missing_sides))
        raise ValueError(f"Target player profile missing side profile: {missing}")


def _has_side_profile(profile: dict[str, object], side: str) -> bool:
    by_side = profile.get("by_side")
    if not isinstance(by_side, dict):
        return False
    side_profile = by_side.get(side)
    if not isinstance(side_profile, dict):
        return False
    features = side_profile.get("features")
    if not isinstance(features, dict):
        return bool(side_profile.get("games"))
    return any(
        isinstance(feature, dict)
        and (
            float(feature.get("weight", 0) or 0) > 0
            or float(feature.get("confidence", 0) or 0) > 0
            or int(feature.get("samples", 0) or 0) > 0
        )
        for feature in features.values()
    )
