from __future__ import annotations

import re
from datetime import date, datetime
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

INITIAL_SEED_MIN_DATE = date(2026, 12, 20)

SLUG_PATTERN = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*-\d{4}$")

LOW_SIGNAL_PATTERNS = [
    re.compile(r"\bmcq\b", re.IGNORECASE),
    re.compile(r"multiple[- ]choice", re.IGNORECASE),
    re.compile(r"\bquiz\b", re.IGNORECASE),
    re.compile(r"\bwebinar\b", re.IGNORECASE),
    re.compile(r"paid\s+workshop", re.IGNORECASE),
    re.compile(r"\bworkshop\b", re.IGNORECASE),
    re.compile(r"case\s+study", re.IGNORECASE),
    re.compile(r"case\s+competition", re.IGNORECASE),
    re.compile(r"\bhr\s+(?:challenge|competition|case|quiz)\b", re.IGNORECASE),
    re.compile(r"business\s+(?:case|plan|pitch)", re.IGNORECASE),
    re.compile(r"\bb-?plan\b", re.IGNORECASE),
    re.compile(r"aptitude\s+test", re.IGNORECASE),
    re.compile(r"online\s+assessment", re.IGNORECASE),
    re.compile(r"treasure\s+hunt", re.IGNORECASE),
    re.compile(r"trading\s+competition", re.IGNORECASE),
]

PlatformType = Literal["devfolio", "unstop", "hack2skill", "luma", "campus", "other"]
ModeType = Literal["online", "offline", "hybrid"]


class EventDates(BaseModel):
    model_config = ConfigDict(extra="forbid")

    start_date: date
    end_date: date

    @model_validator(mode="after")
    def check_date_order(self) -> "EventDates":
        if self.end_date < self.start_date:
            raise ValueError("event_dates.end_date cannot be earlier than event_dates.start_date")
        return self


class TeamSize(BaseModel):
    model_config = ConfigDict(extra="forbid")

    min: int = Field(ge=1, le=20)
    max: int = Field(ge=1, le=20)

    @model_validator(mode="after")
    def check_bounds(self) -> "TeamSize":
        if self.max < self.min:
            raise ValueError("team_size.max cannot be smaller than team_size.min")
        return self


class HackathonRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(..., description="Deterministic slug: organizer-title-year")
    title: str = Field(..., min_length=3, max_length=160)
    organizer: str = Field(..., min_length=2, max_length=120)
    platform: PlatformType
    mode: ModeType
    city: Optional[str] = Field(default=None, max_length=80)
    state: Optional[str] = Field(default=None, max_length=80)
    is_campus_circuit: bool = False
    is_official_flagship_campus: bool = False
    archived: bool = False
    registration_deadline: date
    event_dates: EventDates
    team_size: TeamSize
    prize_pool_inr: Optional[int] = Field(default=None, ge=0)
    entry_fee_inr: int = Field(default=0, ge=0)
    is_verified_buildathon: bool
    registration_url: str
    tags: list[str] = Field(default_factory=list, max_length=12)
    raw_snippet: Optional[str] = Field(default=None, max_length=500)
    last_verified_at: datetime

    @field_validator("id")
    @classmethod
    def validate_id_slug(cls, value: str) -> str:
        if not SLUG_PATTERN.match(value):
            raise ValueError(
                f"Invalid id '{value}': must be lowercase kebab-case ending in -YYYY (organizer-title-year)"
            )
        return value

    @field_validator("registration_url")
    @classmethod
    def validate_https_url(cls, value: str) -> str:
        trimmed = value.strip()
        if not trimmed.startswith("https://"):
            raise ValueError("registration_url must be a valid HTTPS URL")
        host_part = trimmed.removeprefix("https://").split("/")[0]
        if "." not in host_part or " " in trimmed:
            raise ValueError(f"registration_url '{value}' is not a valid direct link")
        return trimmed

    @field_validator("tags")
    @classmethod
    def normalize_tags(cls, value: list[str]) -> list[str]:
        cleaned: list[str] = []
        seen: set[str] = set()
        for tag in value:
            norm = tag.strip().lower()
            if norm and norm not in seen:
                seen.add(norm)
                cleaned.append(norm)
        return cleaned

    @model_validator(mode="after")
    def enforce_quality_gate(self) -> "HackathonRecord":
        min_active_date = max(INITIAL_SEED_MIN_DATE, date.today())
        if not self.archived and self.registration_deadline < min_active_date:
            raise ValueError(
                f"Active record registration_deadline {self.registration_deadline.isoformat()} "
                f"must be >= {min_active_date.isoformat()} (or set archived: true)"
            )

        if self.mode in ("offline", "hybrid") and not (self.city or self.state):
            raise ValueError("Offline or hybrid hackathons must specify city or state")

        if self.entry_fee_inr > 0 and not (self.is_official_flagship_campus and self.is_campus_circuit):
            raise ValueError(
                f"Entry fee ₹{self.entry_fee_inr} rejected by quality gate: "
                "paid entries require both is_campus_circuit=true and is_official_flagship_campus=true"
            )

        searchable = " ".join(
            part for part in [self.title, self.raw_snippet or "", " ".join(self.tags)] if part
        )
        for pattern in LOW_SIGNAL_PATTERNS:
            match = pattern.search(searchable)
            if match:
                raise ValueError(
                    f"Rejected by hard quality gate: matched disallowed term '{match.group(0)}' in record text"
                )

        return self
