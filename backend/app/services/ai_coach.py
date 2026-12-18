import asyncio
import json
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.api.profile import estimate_daily_calories
from app.core.config import settings
from app.models.food import MealEntry
from app.models.profile import UserProfile
from app.models.user import User
from app.schemas.coach import CoachChatRequest, CoachChatResponse
from app.services.ai_recipe_generator import (
    AIConfigurationError,
    AIProviderUnavailableError,
    AIQuotaExceededError,
    AIResponseParseError,
    _send_gemini_request,
)

GEMINI_COACH_SCHEMA: Dict[str, Any] = {
    "type": "OBJECT",
    "properties": {
        "reply": {"type": "STRING"},
        "suggested_followups": {
            "type": "ARRAY",
            "items": {"type": "STRING"},
        },
    },
    "required": ["reply", "suggested_followups"],
}


def build_coach_context(
    user: User,
    db: Session,
    req: CoachChatRequest,
) -> Tuple[str, bool, bool]:
    """Construct anonymized nutrition context string for Gemini AI Coach."""
    profile: Optional[UserProfile] = user.profile
    used_profile = profile is not None
    lines: List[str] = []

    daily_target: Optional[int] = None
    if profile is not None:
        if all(
            v is not None
            for v in (
                profile.age,
                profile.height_cm,
                profile.weight_kg,
                profile.gender,
                profile.activity_level,
                profile.fitness_goal,
            )
        ):
            try:
                daily_target = estimate_daily_calories(
                    age=profile.age,
                    height_cm=profile.height_cm,
                    weight_kg=profile.weight_kg,
                    gender=profile.gender,
                    activity_level=profile.activity_level,
                    fitness_goal=profile.fitness_goal,
                )
            except Exception:
                daily_target = None

        allergies: List[str] = []
        if profile.health_data_consent and profile.allergies:
            allergies = [a for a in profile.allergies if a]

        lines.append("USER NUTRITION PROFILE (ANONYMIZED):")
        lines.append(f"- Goal: {profile.fitness_goal or 'not specified'}")
        lines.append(f"- Dietary preference: {profile.dietary_preference or 'not specified'}")
        lines.append(f"- Activity level: {profile.activity_level or 'not specified'}")
        lines.append(f"- Allergies/intolerances: {', '.join(allergies) if allergies else 'none reported'}")
        if daily_target is not None:
            lines.append(f"- Estimated daily calorie target: {daily_target} kcal")

    today = datetime.now(timezone.utc).date()
    entries = db.scalars(
        select(MealEntry)
        .options(selectinload(MealEntry.food))
        .where(MealEntry.user_id == user.id, MealEntry.date == today)
    ).all()

    used_diary = len(entries) > 0
    total_cal = 0.0
    total_pro = 0.0
    total_carbs = 0.0
    total_fat = 0.0
    logged_names: List[str] = []
    for entry in entries:
        cal = entry.calories if entry.calories is not None else 0.0
        pro = entry.protein if entry.protein is not None else 0.0
        carbs = entry.carbs if entry.carbs is not None else 0.0
        fat = entry.fat if entry.fat is not None else 0.0
        total_cal += cal
        total_pro += pro
        total_carbs += carbs
        total_fat += fat
        logged_names.append(f"{entry.food_name} ({entry.meal_type})")

    lines.append(f"\nTODAY'S FOOD DIARY ({today.isoformat()}):")
    lines.append(f"- Meals logged: {len(entries)} ({', '.join(logged_names[:8]) if logged_names else 'none yet'})")
    lines.append(
        f"- Consumed so far: {round(total_cal)} kcal | "
        f"Protein: {round(total_pro, 1)}g | Carbs: {round(total_carbs, 1)}g | Fat: {round(total_fat, 1)}g"
    )
    if daily_target is not None:
        lines.append(f"- Remaining calorie budget: {round(daily_target - total_cal)} kcal")
    if req.water_ml_today is not None:
        lines.append(f"- Water intake today: {req.water_ml_today} ml")
    if req.pantry_items:
        lines.append(f"- Pantry items at home: {', '.join(req.pantry_items[:20])}")

    return "\n".join(lines), used_profile, used_diary


async def generate_coach_reply(
    user: User,
    db: Session,
    req: CoachChatRequest,
) -> CoachChatResponse:
    """Call Gemini API for personalized nutrition coaching."""
    if not settings.gemini_api_key:
        raise AIConfigurationError(
            "Gemini API key is not configured on the backend."
        )

    context_block, used_profile, used_diary = build_coach_context(user, db, req)
    system_instruction = (
        "You are NutriScan AI Coach, an evidence-based personalized nutritionist specializing in "
        "Indian home cooking and fitness nutrition. Respect the user's dietary preference and NEVER "
        "suggest foods containing their reported allergies. Be concise, practical, budget-aware, and "
        "do not claim exact lab nutrition for unverified dishes—note estimates clearly.\n\n"
        f"{context_block}"
    )

    contents: List[Dict[str, Any]] = []
    for msg in req.history:
        gemini_role = "model" if msg.role == "assistant" else "user"
        contents.append({"role": gemini_role, "parts": [{"text": msg.content}]})
    contents.append({"role": "user", "parts": [{"text": req.message}]})

    payload = {
        "contents": contents,
        "systemInstruction": {"parts": [{"text": system_instruction}]},
        "generationConfig": {
            "responseMimeType": "application/json",
            "responseSchema": GEMINI_COACH_SCHEMA,
            "temperature": 0.4,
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
        raise AIQuotaExceededError("Gemini API quota exceeded (HTTP 429).")
    if status_code != 200:
        raise AIProviderUnavailableError(f"Gemini API returned HTTP {status_code}.")

    try:
        resp_json = json.loads(body.decode("utf-8"))
        raw_text = resp_json["candidates"][0]["content"]["parts"][0]["text"]
        parsed = json.loads(raw_text)
        reply_text = str(parsed["reply"]).strip()
        followups = [str(f).strip() for f in parsed.get("suggested_followups", []) if str(f).strip()][:3]
    except (KeyError, IndexError, json.JSONDecodeError, TypeError, ValueError) as exc:
        raise AIResponseParseError(f"Failed to parse Gemini coach reply: {exc}") from exc

    return CoachChatResponse(
        reply=reply_text,
        suggested_followups=followups,
        provider="gemini",
        model=used_model,
        used_profile_context=used_profile,
        used_diary_context=used_diary,
    )
