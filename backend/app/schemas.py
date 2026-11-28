
from typing import Literal

from pydantic import BaseModel, Field, ConfigDict


class JobCreate(BaseModel):
    team: str = Field(min_length=1, max_length=100)

    gpus: Literal[1, 2, 4, 8]

    estimated_minutes: float = Field(gt=0)

    priority: Literal["low", "normal", "high"] = "normal"

    idempotency_key: str = Field(
        min_length=1,
        max_length=255
    )


class JobResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    team: str
    gpus: int
    estimated_minutes: float
    priority: str
    status: str
    idempotency_key: str
    submitted_at: int
    started_at: int | None
    completed_at: int | None
    node_id: int | None
    error_message: str | None
