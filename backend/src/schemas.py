"""Pydantic schemas for grounded boxes and SSE stream payloads.

Coordinate convention (locked across backend/frontend):
``box_2d`` is ``[ymin, xmin, ymax, xmax]`` with integer values in
``[0, 1000]`` normalized against image width/height respectively.
"""

from typing import Literal

from pydantic import BaseModel, Field, model_validator

Severity = Literal["LOW", "MED", "HIGH"]


class GroundedBox(BaseModel):
    label: str = Field(min_length=1)
    box_2d: tuple[int, int, int, int]  # [ymin, xmin, ymax, xmax], 0..1000
    severity: Severity = "LOW"

    @model_validator(mode="after")
    def _validate_coords(self) -> "GroundedBox":
        ymin, xmin, ymax, xmax = self.box_2d
        for value in self.box_2d:
            if not 0 <= value <= 1000:
                raise ValueError(f"coordinate {value} outside [0, 1000]")
        if ymin >= ymax:
            raise ValueError(f"ymin ({ymin}) must be < ymax ({ymax})")
        if xmin >= xmax:
            raise ValueError(f"xmin ({xmin}) must be < xmax ({xmax})")
        return self

    def to_payload(self) -> dict:
        return {
            "type": "box",
            "label": self.label,
            "box_2d": list(self.box_2d),
            "severity": self.severity,
        }


class TranscriptionPayload(BaseModel):
    type: Literal["transcription"] = "transcription"
    text: str
    audio_ms: int = 0
    mode: str
    provider: str = "mock"
    model: str = "mock"


class TextPayload(BaseModel):
    type: Literal["text"] = "text"
    delta: str


class DonePayload(BaseModel):
    type: Literal["done"] = "done"
    audio_ms: int = 0
    ttft_ms: int = 0
    total_ms: int = 0
    mode: str
    provider: str = "mock"
    model: str = "mock"


class ErrorPayload(BaseModel):
    type: Literal["error"] = "error"
    message: str
