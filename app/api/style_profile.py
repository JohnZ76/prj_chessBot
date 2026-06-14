from io import StringIO
import json
from typing import Literal

import chess.pgn
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.core.config import settings
from app.services.pgn_importer import import_pgn_stream
from app.services.style_analyzer import analyze_style, analyze_target_player_style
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
    save_active_target_player_profile,
    save_active_style_profile_from_text,
    save_style_profile_document,
)
from app.services.target_player_styles import (
    TargetPlayerStyle,
    list_target_player_styles,
    load_target_player_style,
    save_target_player_style,
    save_target_player_style_from_text,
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


class TargetPlayerStyleSaveRequest(BaseModel):
    profile_text: str = Field(min_length=1)


class TargetPlayerStyleFromPgnAiRequest(BaseModel):
    pgn_text: str = Field(min_length=1)
    provider: Literal["openai", "gemini"] = "openai"


class ActiveStyleProfileResponse(BaseModel):
    saved_profile_path: str
    combined_profile: dict[str, object]


class TargetPlayerStyleSummaryResponse(BaseModel):
    name: str
    profile_path: str
    has_white: bool
    has_black: bool


class TargetPlayerStyleListResponse(BaseModel):
    players: list[TargetPlayerStyleSummaryResponse]


class TargetPlayerStyleResponse(TargetPlayerStyleSummaryResponse):
    combined_profile: dict[str, object]


class ActiveTargetPlayerStyleResponse(TargetPlayerStyleResponse):
    saved_profile_path: str


class TargetPlayerStyleFromPgnAiResponse(TargetPlayerStyleResponse):
    ai_profile: dict[str, object]
    warnings: list[str] = Field(default_factory=list)
    fallback_used: bool
    provider: str
    model: str = ""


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


@router.get("/target-players", response_model=TargetPlayerStyleListResponse)
def target_player_styles() -> TargetPlayerStyleListResponse:
    return TargetPlayerStyleListResponse(
        players=[
            TargetPlayerStyleSummaryResponse(**style.summary())
            for style in list_target_player_styles()
        ],
    )


@router.get("/target-players/{player_name}", response_model=TargetPlayerStyleResponse)
def target_player_style(player_name: str) -> TargetPlayerStyleResponse:
    style = _load_target_player_style_or_404(player_name)
    return _target_player_style_response(style)


@router.post(
    "/target-players/{player_name}/active",
    response_model=ActiveTargetPlayerStyleResponse,
)
def activate_target_player_style(player_name: str) -> ActiveTargetPlayerStyleResponse:
    style = _load_target_player_style_or_404(player_name)
    saved_path = save_active_target_player_profile(
        player_name=style.name,
        profile=style.combined_profile,
    )
    return ActiveTargetPlayerStyleResponse(
        **_target_player_style_response(style).model_dump(),
        saved_profile_path=saved_path,
    )


@router.put("/target-players/{player_name}", response_model=TargetPlayerStyleResponse)
def save_target_player_style_text(
    player_name: str,
    request: TargetPlayerStyleSaveRequest,
) -> TargetPlayerStyleResponse:
    try:
        style = save_target_player_style_from_text(
            player_name=player_name,
            profile_text=request.profile_text,
        )
    except (ValueError, json.JSONDecodeError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return _target_player_style_response(style)


@router.post(
    "/target-players/{player_name}/from-pgn/ai",
    response_model=TargetPlayerStyleFromPgnAiResponse,
)
def save_target_player_style_from_pgn_ai(
    player_name: str,
    request: TargetPlayerStyleFromPgnAiRequest,
) -> TargetPlayerStyleFromPgnAiResponse:
    try:
        profile_result = _target_player_profile_from_pgn_ai(
            pgn_text=request.pgn_text,
            provider_name=request.provider,
        )
        style = save_target_player_style(
            player_name=player_name,
            combined_profile=profile_result["combined_profile"],
        )
    except (ValueError, json.JSONDecodeError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    return TargetPlayerStyleFromPgnAiResponse(
        **style.to_dict(),
        ai_profile=profile_result["ai_profile"],
        warnings=profile_result["warnings"],
        fallback_used=profile_result["fallback_used"],
        provider=profile_result["provider"],
        model=profile_result["model"],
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


def _load_target_player_style_or_404(player_name: str) -> TargetPlayerStyle:
    try:
        return load_target_player_style(player_name)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


def _target_player_style_response(style: TargetPlayerStyle) -> TargetPlayerStyleResponse:
    return TargetPlayerStyleResponse(**style.to_dict())


def _target_player_profile_from_pgn_ai(
    *,
    pgn_text: str,
    provider_name: str,
) -> dict[str, object]:
    import_result = import_pgn_stream(StringIO(pgn_text))
    if import_result.stats.games == 0:
        raise ValueError("PGN did not contain any games.")
    if import_result.stats.failed_games:
        raise ValueError("PGN contained games with parse errors.")
    missing = [
        str(game.game_index)
        for game in import_result.games
        if game.target_side not in {"white", "black"}
    ]
    if missing:
        raise ValueError(
            "Every PGN game must include [TargetSide \"w\"] or [TargetSide \"b\"]. "
            f"Missing in game(s): {', '.join(missing)}"
        )

    rule_profile = analyze_target_player_style(import_result)
    side_pgn = _split_pgn_by_target_side(pgn_text)
    combined_profile = rule_profile.to_dict()
    ai_profile = {
        "schema_version": "1.2",
        "feature_schema_version": rule_profile.feature_schema_version,
        "by_side": {},
    }
    warnings: list[str] = []
    fallback_used = False
    providers: set[str] = set()
    models: set[str] = set()

    for side in ("white", "black"):
        if rule_profile.by_side[side].games == 0:
            continue
        try:
            provider = _style_profile_provider(provider_name)
            profile_v2 = build_style_profile_v2(
                pgn_text=side_pgn[side],
                rule_based_profile=rule_profile,
                style_side=side,
                provider=provider,
            )
        except (OpenAIStyleProfileError, GeminiStyleProfileError) as exc:
            profile_v2 = _fallback_profile_v2(
                pgn_text=side_pgn[side],
                rule_profile=rule_profile,
                style_side=side,
                provider_name=provider_name,
                reason=str(exc),
            )

        profile_v2_dict = profile_v2.to_dict()
        ai_profile["by_side"][side] = profile_v2_dict["by_side"][side]
        combined_profile["by_side"][side] = profile_v2.combined_profile.to_dict()["by_side"][side]
        warnings.extend(profile_v2.warnings)
        fallback_used = fallback_used or profile_v2.fallback_used
        providers.add(profile_v2.provider)
        if profile_v2.model:
            models.add(profile_v2.model)

    return {
        "ai_profile": ai_profile,
        "combined_profile": combined_profile,
        "warnings": warnings,
        "fallback_used": fallback_used,
        "provider": next(iter(providers)) if len(providers) == 1 else "mixed",
        "model": next(iter(models)) if len(models) == 1 else "",
    }


def _split_pgn_by_target_side(pgn_text: str) -> dict[str, str]:
    result = {"white": [], "black": []}
    handle = StringIO(pgn_text)
    while True:
        game = chess.pgn.read_game(handle)
        if game is None:
            break
        target_side = _target_side_from_header(game.headers.get("TargetSide", ""))
        if target_side not in result:
            continue
        exporter = chess.pgn.StringExporter(headers=True, variations=False, comments=False)
        result[target_side].append(game.accept(exporter))
    return {
        side: "\n\n".join(games)
        for side, games in result.items()
    }


def _target_side_from_header(value: str) -> str:
    normalized = value.strip().lower()
    if normalized == "w":
        return "white"
    if normalized == "b":
        return "black"
    return ""
