from io import StringIO
import json
from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.core.config import settings
from app.services.pgn_importer import import_pgn_stream
from app.services.style_analyzer import analyze_style
from app.services.style_profile_v2 import (
    GeminiStyleProfileError,
    GeminiStyleProfileProvider,
    MockAiStyleProfileProvider,
    OpenAIStyleProfileError,
    OpenAIStyleProfileProvider,
    build_style_profile_v2,
)
from app.services.style_profile_storage import (
    LATEST_PROFILE_PATH,
    PROFILE_STORAGE_DIR,
    save_active_style_profile_from_text,
    save_style_profile_document,
)

router = APIRouter(prefix="/style-profile", tags=["style-profile"])


class AiStyleProfileFromPgnRequest(BaseModel):
    pgn_text: str = Field(min_length=1)
    style_side: Literal["white", "black", "both"] | None = None
    provider: Literal["mock", "openai", "gemini"] | None = None


class AiStyleProfileFromPgnResponse(BaseModel):
    rule_based_profile: dict[str, object]
    ai_profile: dict[str, object]
    combined_profile: dict[str, object]
    warnings: list[str] = Field(default_factory=list)
    fallback_used: bool
    provider: str
    model: str = ""
    saved_profile_path: str
    target_side: str


class ActiveStyleProfileRequest(BaseModel):
    profile_text: str = Field(min_length=1)


class ActiveStyleProfileResponse(BaseModel):
    saved_profile_path: str
    combined_profile: dict[str, object]


@router.post("/from-pgn/ai", response_model=AiStyleProfileFromPgnResponse)
def ai_style_profile_from_pgn(
    request: AiStyleProfileFromPgnRequest,
) -> AiStyleProfileFromPgnResponse:
    import_result = import_pgn_stream(StringIO(request.pgn_text))
    if import_result.stats.games == 0:
        raise HTTPException(status_code=422, detail="PGN did not contain any games.")

    rule_profile = analyze_style(import_result)
    style_side = request.style_side or _style_side_from_import(import_result)
    try:
        provider = _style_profile_provider(request.provider)
        profile_v2 = build_style_profile_v2(
            pgn_text=request.pgn_text,
            rule_based_profile=rule_profile,
            style_side=style_side,
            provider=provider,
        )
    except (OpenAIStyleProfileError, GeminiStyleProfileError) as exc:
        profile_v2 = _fallback_profile_v2(
            pgn_text=request.pgn_text,
            rule_profile=rule_profile,
            style_side=style_side,
            provider_name=request.provider or settings.ai_style_provider,
            reason=str(exc),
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
            "model": profile_v2.model,
            "target_side": style_side,
        }
    )
    return AiStyleProfileFromPgnResponse(
        rule_based_profile=rule_profile.to_dict(),
        ai_profile=profile_v2_dict,
        combined_profile=profile_v2.combined_profile.to_dict(),
        warnings=list(profile_v2.warnings),
        fallback_used=profile_v2.fallback_used,
        provider=profile_v2.provider,
        model=profile_v2.model,
        saved_profile_path=saved_profile_path,
        target_side=style_side,
    )


@router.post("/active", response_model=ActiveStyleProfileResponse)
def save_active_style_profile(request: ActiveStyleProfileRequest) -> ActiveStyleProfileResponse:
    try:
        saved_path, combined_profile = save_active_style_profile_from_text(request.profile_text)
    except (ValueError, json.JSONDecodeError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return ActiveStyleProfileResponse(
        saved_profile_path=saved_path,
        combined_profile=combined_profile,
    )


def _style_profile_provider(
    provider_name: str | None,
) -> MockAiStyleProfileProvider | OpenAIStyleProfileProvider | GeminiStyleProfileProvider:
    selected = provider_name or settings.ai_style_provider
    if selected == "mock":
        return MockAiStyleProfileProvider()
    if selected == "openai":
        return OpenAIStyleProfileProvider(
            api_key=settings.openai_api_key,
            model=settings.openai_model,
            timeout=settings.ai_style_timeout,
        )
    if selected == "gemini":
        return GeminiStyleProfileProvider(
            api_key=settings.gemini_api_key,
            model=settings.gemini_model,
            timeout=settings.ai_style_timeout,
        )
    raise ValueError("provider must be mock, openai, or gemini")


def _fallback_profile_v2(
    *,
    pgn_text: str,
    rule_profile: object,
    style_side: str,
    provider_name: str,
    reason: str,
):
    profile_v2 = build_style_profile_v2(
        pgn_text=pgn_text,
        rule_based_profile=rule_profile,
        style_side=style_side,
        provider=MockAiStyleProfileProvider(),
    )
    return profile_v2.__class__(
        by_side=profile_v2.by_side,
        combined_profile=profile_v2.combined_profile,
        provider=profile_v2.provider,
        model=profile_v2.model,
        fallback_used=True,
        warnings=(f"{provider_name} provider failed; fallback to mock: {reason}", *profile_v2.warnings),
        schema_version=profile_v2.schema_version,
        feature_schema_version=profile_v2.feature_schema_version,
    )


def _style_side_from_import(import_result) -> str:
    for game in import_result.games:
        if game.target_side in {"white", "black"}:
            return game.target_side
    return "black"


def _save_profile_result(payload: dict[str, object]) -> str:
    PROFILE_STORAGE_DIR.mkdir(parents=True, exist_ok=True)
    return save_style_profile_document(payload, LATEST_PROFILE_PATH)
