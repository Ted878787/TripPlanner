from datetime import date, datetime, time
from typing import Annotated, Literal
from uuid import UUID
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    PlainSerializer,
    WithJsonSchema,
    field_validator,
    model_validator,
)
from pydantic.alias_generators import to_camel

Pace = Literal["relaxed", "medium", "packed"]
Name = Annotated[str, Field(min_length=1)]
Version = Annotated[int, Field(ge=1)]
StayMinutes = Annotated[int, Field(ge=1, le=2_147_483_647, strict=True)]
Priority = Annotated[int, Field(ge=1, le=3, strict=True)]
Latitude = Annotated[float, Field(ge=-90, le=90, strict=True)]
Longitude = Annotated[float, Field(ge=-180, le=180, strict=True)]
LOCAL_TIME_PATTERN = r"^(?:[01][0-9]|2[0-3]):[0-5][0-9]$"
CLOSING_TIME_PATTERN = r"^(?:(?:[01][0-9]|2[0-3]):[0-5][0-9]|24:00)$"
Weekday = Literal["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
ClosedDate = Annotated[str, Field(pattern=r"^[0-9]{2}-[0-9]{2}$")]


def format_local_time(value: time) -> str:
    return value.isoformat(timespec="minutes")


LocalTime = Annotated[
    time,
    PlainSerializer(format_local_time, when_used="json"),
    WithJsonSchema({"type": "string", "pattern": LOCAL_TIME_PATTERN}, mode="serialization"),
]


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
    planned_start: LocalTime | None = None
    planned_end: LocalTime | None = None


class TripDay(ApiModel):
    id: UUID
    date: date
    start_time: LocalTime
    end_time: LocalTime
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


class OpeningHours(ApiModel):
    model_config = ConfigDict(validate_by_name=False, extra="forbid", strict=True)

    tz: str | None = None
    all_day: bool
    open: Annotated[str, Field(pattern=LOCAL_TIME_PATTERN)] | None
    close: Annotated[str, Field(pattern=CLOSING_TIME_PATTERN)] | None
    closed_weekdays: list[Weekday]
    closed_dates: list[ClosedDate]
    note: str | None = None

    @field_validator("tz")
    @classmethod
    def validate_timezone(cls, value: str | None) -> str | None:
        if value is not None:
            try:
                ZoneInfo(value)
            except (ValueError, ZoneInfoNotFoundError) as exc:
                raise ValueError("tz 必須是有效的 IANA 時區") from exc
        return value

    @field_validator("closed_dates")
    @classmethod
    def validate_closed_dates(cls, values: list[str]) -> list[str]:
        for value in values:
            # A recurring closure can include February 29.
            date.fromisoformat(f"2000-{value}")
        return values

    @model_validator(mode="after")
    def validate_time_range(self):
        if self.all_day:
            if self.open is not None or self.close is not None:
                raise ValueError("全天營業時 open 和 close 必須為 null")
        elif self.open is None or self.close is None or self.close <= self.open:
            raise ValueError("非全天營業時須提供 open 和 close，且 close 必須晚於 open")
        return self


class PlaceCoordinates(InputModel):
    lat: Latitude | None = None
    lon: Longitude | None = None

    @model_validator(mode="after")
    def validate_coordinate_pair(self):
        if (self.lat is None) != (self.lon is None):
            raise ValueError("lat 和 lon 必須同時提供")
        return self


class PlacePatch(PlaceCoordinates):
    city: Name | None = None
    district: str | None = None
    name: Name | None = None
    suggested_stay_minutes: StayMinutes | None = None
    priority: Priority | None = None
    opening_hours: OpeningHours | None = None
    archived: Annotated[bool, Field(strict=True)] | None = None


class PlaceInput(PlaceCoordinates):
    city: Name
    district: str | None = None
    name: Name
    suggested_stay_minutes: StayMinutes
    priority: Priority = 2
    opening_hours: OpeningHours | None = None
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
