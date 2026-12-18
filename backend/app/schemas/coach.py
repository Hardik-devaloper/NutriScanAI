from typing import List, Literal, Optional

from pydantic import BaseModel, Field


class CoachHistoryMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(..., min_length=1, max_length=4000)


class CoachChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=2000)
    history: List[CoachHistoryMessage] = Field(default_factory=list, max_length=16)
    pantry_items: List[str] = Field(default_factory=list, max_length=30)
    water_ml_today: Optional[int] = Field(None, ge=0, le=20000)


class CoachChatResponse(BaseModel):
    reply: str
    suggested_followups: List[str] = Field(default_factory=list)
    provider: str
    model: str
    used_profile_context: bool
    used_diary_context: bool
