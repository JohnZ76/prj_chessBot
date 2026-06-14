from io import StringIO
import json
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.services.pgn_importer import import_pgn_stream
from app.services.style_analyzer import analyze_style
from app.services.style_profile_v2 import build_style_profile_v2

router = APIRouter(prefix="/style-profile", tags=["style-profile"])
PROFILE_STORAGE_DIR = Path("games/style_profiles")
LATEST_PROFILE_PATH = PROFILE_STORAGE_DIR / "latest_style_profile_v2.json"


class AiStyleProfileFromPgnRequest(BaseModel):
    pgn_text: str = Field(min_length=1)
    style_side: Literal["white", "black", "both"] = "both"
    provider: Literal["mock"] = "mock"


class AiStyleProfileFromPgnResponse(BaseModel):
    rule_based_profile: dict[str, object]
    ai_profile: dict[str, object]
    combined_profile: dict[str, object]
    warnings: list[str] = Field(default_factory=list)
    fallback_used: bool
    provider: str
    saved_profile_path: str


@router.post("/from-pgn/ai", response_model=AiStyleProfileFromPgnResponse)
def ai_style_profile_from_pgn(
    request: AiStyleProfileFromPgnRequest,
) -> AiStyleProfileFromPgnResponse:
    import_result = import_pgn_stream(StringIO(request.pgn_text))
    if import_result.stats.games == 0:
        raise HTTPException(status_code=422, detail="PGN did not contain any games.")

    rule_profile = analyze_style(import_result)
    try:
        profile_v2 = build_style_profile_v2(
            pgn_text=request.pgn_text,
            rule_based_profile=rule_profile,
            style_side=request.style_side,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    profile_v2_dict = profile_v2.to_dict()
    saved_profile_path = _save_profile_result(
        {
            "rule_based_profile": rule_profile.to_dict(),
            "ai_profile": profile_v2_dict,
            "combined_profile": profile_v2.combined_profile.to_dict(),
            "warnings": list(profile_v2.warnings),
            "fallback_used": profile_v2.fallback_used,
            "provider": profile_v2.provider,
        }
    )
    return AiStyleProfileFromPgnResponse(
        rule_based_profile=rule_profile.to_dict(),
        ai_profile=profile_v2_dict,
        combined_profile=profile_v2.combined_profile.to_dict(),
        warnings=list(profile_v2.warnings),
        fallback_used=profile_v2.fallback_used,
        provider=profile_v2.provider,
        saved_profile_path=saved_profile_path,
    )


def _save_profile_result(payload: dict[str, object]) -> str:
    PROFILE_STORAGE_DIR.mkdir(parents=True, exist_ok=True)
    LATEST_PROFILE_PATH.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return str(LATEST_PROFILE_PATH)
