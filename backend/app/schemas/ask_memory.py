from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from app.repositories.ask_memory import MAX_TEXT
from app.schemas.common import ReadModel


class AskMemoryOut(ReadModel):
    id: int
    org_id: int | None = None
    org_name: str | None = None
    kind: Literal["org_profile", "funder_status", "preference"]
    text: str
    saved_at: datetime
    updated_at: datetime
    can_change: bool = False


class AskMemoryUpdate(BaseModel):
    text: str = Field(max_length=MAX_TEXT)

    @field_validator("text")
    @classmethod
    def _not_blank(cls, text: str) -> str:
        if not text.strip():
            raise ValueError("text is empty")
        return text.strip()
