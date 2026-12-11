"""Schemas = the SHAPE of data going into and out of the API."""
from datetime import date
from typing import Literal

from pydantic import BaseModel, Field, model_validator


class LeaveCreate(BaseModel):
    """What the client must send when requesting leave."""

    employee_id: str = Field(
        min_length=1,
        max_length=50,
        pattern=r".*\S.*"
    )
    start_date: date  # format: YYYY-MM-DD
    end_date: date    # format: YYYY-MM-DD (inclusive)
    reason: str | None = Field(default=None, max_length=200)

    @model_validator(mode="after")
    def end_must_not_be_before_start(self):
        if self.end_date < self.start_date:
            raise ValueError("end_date must be on or after start_date")
        return self


class LeaveOut(BaseModel):
    """What the API sends back."""

    id: int
    employee_id: str
    start_date: date
    end_date: date
    reason: str | None
    status: Literal["pending", "approved"]
