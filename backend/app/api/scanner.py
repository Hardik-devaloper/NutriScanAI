import asyncio
import base64
import binascii
import json
from typing import Any, Dict, List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.core.config import settings
from app.core.rate_limit import limiter
from app.db.session import get_db
from app.models.user import User
from app.schemas.scanner import ScannedFoodItem, ScannerAnalyzeRequest, ScannerAnalyzeResponse
from app.services.ai_recipe_generator import (
    _send_gemini_request,
    resolve_ingredient_in_catalog,
)

router = APIRouter(
    prefix="/api/v1/scanner",
    tags=["scanner"],
)

GEMINI_SCANNER_SCHEMA: Dict[str, Any] = {
    "type": "OBJECT",
    "properties": {
        "dish_summary": {"type": "STRING"},
        "items": {
            "type": "ARRAY",
            "items": {
                "type": "OBJECT",
                "properties": {
                    "food_name": {"type": "STRING"},
                    "estimated_serving_label": {"type": "STRING"},
                    "estimated_grams": {"type": "NUMBER"},
                    "estimated_calories": {"type": "NUMBER"},
                    "estimated_protein_g": {"type": "NUMBER"},
                    "estimated_carbs_g": {"type": "NUMBER"},
                    "estimated_fat_g": {"type": "NUMBER"},
                    "estimated_fiber_g": {"type": "NUMBER"},
                    "notes": {"type": "STRING"},
                },
                "required": [
                    "food_name",
                    "estimated_serving_label",
                    "estimated_grams",
                    "estimated_calories",
                    "estimated_protein_g",
                    "estimated_carbs_g",
                    "estimated_fat_g",
                ],
            },
        },
    },
    "required": ["dish_summary", "items"],
}


@router.post(
    "/analyze",
    response_model=ScannerAnalyzeResponse,
    status_code=status.HTTP_200_OK,
    summary="Analyze food photo with Gemini Vision and enrich from NutriScan catalog",
)
async def analyze_food_photo(
    request: ScannerAnalyzeRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ScannerAnalyzeResponse:
    if settings.rate_limit_enabled:
        allowed, retry_after = limiter.check_rate_limit(
            key=f"scanner:user:{current_user.id}",
            max_requests=settings.rate_limit_scanner_requests,
            window_seconds=settings.rate_limit_scanner_window_seconds,
        )
        if not allowed:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=f"AI Food Scanner rate limit exceeded. Please retry after {retry_after} seconds.",
                headers={"Retry-After": str(retry_after)},
            )

    if not settings.gemini_api_key:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="AI Food Scanner is unavailable because GEMINI_API_KEY is not configured.",
        )

    try:
        decoded = base64.b64decode(request.image_base64, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid base64 image payload: {exc}",
        ) from exc

    if len(decoded) > 6 * 1024 * 1024:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail="Image size exceeds 6 MB limit.",
        )

    hint = f" Meal context: {request.meal_type_hint}." if request.meal_type_hint else ""
    prompt = (
        "Identify every recognizable food item in this meal photo (including Indian dishes if present), "
        "estimate the visual serving size in household terms and grams, and provide conservative approximate macros. "
        "Do not guess random dishes if the image does not show food; in that case return an empty items array "
        "and explain honestly in dish_summary." + hint
    )

    payload = {
        "contents": [
            {
                "parts": [
                    {"text": prompt},
                    {
                        "inlineData": {
                            "mimeType": request.mime_type,
                            "data": request.image_base64,
                        }
                    },
                ]
            }
        ],
        "generationConfig": {
            "responseMimeType": "application/json",
            "responseSchema": GEMINI_SCANNER_SCHEMA,
            "temperature": 0.2,
        },
    }
    payload_bytes = json.dumps(payload).encode("utf-8")

    candidate_models = [settings.ai_model_name]
    for fallback in settings.ai_fallback_models:
        if fallback and fallback not in candidate_models:
            candidate_models.append(fallback)

    status_code = 0
    body = b""
    used_model = settings.ai_model_name
    for model in candidate_models:
        used_model = model
        endpoint = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        status_code, body = await asyncio.to_thread(
            _send_gemini_request,
            endpoint,
            payload_bytes,
            settings.ai_timeout_seconds,
            settings.gemini_api_key,
        )
        if status_code not in (404, 503):
            break

    if status_code == 429:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="AI Food Scanner quota exceeded (HTTP 429).",
        )
    if status_code != 200:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"AI Food Scanner provider unavailable (HTTP {status_code}).",
        )

    try:
        resp_json = json.loads(body.decode("utf-8"))
        raw_text = resp_json["candidates"][0]["content"]["parts"][0]["text"]
        parsed = json.loads(raw_text)
        dish_summary = str(parsed.get("dish_summary") or "Analyzed meal photo")
        raw_items = parsed.get("items") or []
    except (KeyError, IndexError, json.JSONDecodeError, TypeError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Failed to parse AI Food Scanner response: {exc}",
        ) from exc

    enriched_items: List[ScannedFoodItem] = []
    for raw in raw_items:
        name = str(raw.get("food_name") or "").strip()
        if not name:
            continue
        est_grams_raw = raw.get("estimated_grams")
        est_grams = float(est_grams_raw) if est_grams_raw and float(est_grams_raw) > 0 else None

        catalog_food = resolve_ingredient_in_catalog(name, db)
        if catalog_food is not None and est_grams is not None:
            scale = est_grams / 100.0
            enriched_items.append(
                ScannedFoodItem(
                    food_name=catalog_food.name,
                    estimated_serving_label=str(raw.get("estimated_serving_label") or f"{round(est_grams)} g"),
                    estimated_grams=round(est_grams, 1),
                    calories=round(catalog_food.calories_per_100g * scale, 1),
                    protein_g=round(catalog_food.protein_per_100g * scale, 1),
                    carbs_g=round(catalog_food.carbs_per_100g * scale, 1),
                    fat_g=round(catalog_food.fat_per_100g * scale, 1),
                    fiber_g=(
                        round(catalog_food.fiber_per_100g * scale, 1)
                        if catalog_food.fiber_per_100g is not None
                        else None
                    ),
                    in_catalog=True,
                    food_id=catalog_food.id,
                    data_confidence=catalog_food.data_confidence,
                    notes="Portion weight estimated from photo; macros computed from NutriScan food catalog.",
                )
            )
        else:
            cal = raw.get("estimated_calories")
            pro = raw.get("estimated_protein_g")
            carbs = raw.get("estimated_carbs_g")
            fat = raw.get("estimated_fat_g")
            fib = raw.get("estimated_fiber_g")
            enriched_items.append(
                ScannedFoodItem(
                    food_name=name,
                    estimated_serving_label=str(raw.get("estimated_serving_label") or "1 estimated serving"),
                    estimated_grams=round(est_grams, 1) if est_grams is not None else None,
                    calories=round(float(cal), 1) if cal is not None else None,
                    protein_g=round(float(pro), 1) if pro is not None else None,
                    carbs_g=round(float(carbs), 1) if carbs is not None else None,
                    fat_g=round(float(fat), 1) if fat is not None else None,
                    fiber_g=round(float(fib), 1) if fib is not None else None,
                    in_catalog=False,
                    food_id=None,
                    data_confidence="estimated",
                    notes=str(raw.get("notes") or "Visual AI estimate — confirm and edit serving before saving."),
                )
            )

    return ScannerAnalyzeResponse(
        dish_summary=dish_summary,
        items=enriched_items,
        disclaimer="Visual portion estimates require your confirmation before logging to the daily diary.",
        provider="gemini",
        model=used_model,
    )
