from datetime import date, datetime, time
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator
from pydantic.alias_generators import to_camel

Pace = Literal["relaxed", "medium", "packed"]
Name = Annotated[str, Field(min_length=1)]
Version = Annotated[int, Field(ge=1)]
StayMinutes = Annotated[int, Field(ge=1, le=2_147_483_647, strict=True)]
Priority = Annotated[int, Field(ge=1, le=3, strict=True)]
Latitude = Annotated[float, Field(ge=-90, le=90, strict=True)]
Longitude = Annotated[float, Field(ge=-180, le=180, strict=True)]


class ApiModel(BaseModel):
    model_config = ConfigDict(
        alias_generator=to_camel,
        validate_by_name=True,
        serialize_by_alias=True,
    )


class InputModel(ApiModel):
    model_config = ConfigDict(validate_by_name=False)

    @field_validator("*", mode="before")
    @classmethod
    def reject_null(cls, value: object) -> object:
        if value is None:
            raise ValueError("欄位不可為 null")
        return value


class TripInput(InputModel):
    name: Name
    start_date: date
    end_date: date
    pace: Pace = "medium"


class TripPatch(InputModel):
    version: Annotated[Version, Field(strict=True)]
    name: Name | None = None
    start_date: date | None = None
    end_date: date | None = None
    pace: Pace | None = None


class PlaceSummary(ApiModel):
    id: UUID
    name: str
    city: str
    district: str | None = None


class DayItem(ApiModel):
    id: UUID
    place_id: UUID
    place: PlaceSummary
    seq: int
    locked: bool
    planned_start: time | None = None
    planned_end: time | None = None


class TripDay(ApiModel):
    id: UUID
    date: date
    start_time: time
    end_time: time
    items: list[DayItem]


class Trip(ApiModel):
    id: UUID
    name: str
    start_date: date
    end_date: date
    pace: Pace
    version: int
    days: list[TripDay]
    created_at: datetime
    updated_at: datetime


class PlacePatch(InputModel):
    city: Name | None = None
    district: str | None = None
    name: Name | None = None
    lat: Latitude | None = None
    lon: Longitude | None = None
    suggested_stay_minutes: StayMinutes | None = None
    priority: Priority | None = None
    opening_hours: dict[str, object] | None = None
    archived: Annotated[bool, Field(strict=True)] | None = None


class PlaceInput(InputModel):
    city: Name
    district: str | None = None
    name: Name
    lat: Latitude | None = None
    lon: Longitude | None = None
    suggested_stay_minutes: StayMinutes
    priority: Priority = 2
    opening_hours: dict[str, object] | None = None
    source: str | None = None
    source_id: str | None = None


class Place(PlaceSummary):
    lat: float | None = None
    lon: float | None = None
    suggested_stay_minutes: int
    priority: int
    opening_hours: dict[str, object] | None = None
    source: str | None = None
    source_id: str | None = None
    archived: bool
    created_at: datetime
    updated_at: datetime
