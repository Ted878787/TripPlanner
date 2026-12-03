from datetime import date
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Path, Query, Response

from app.database import Database, Db
from app.models import Trip, TripInput, TripPatch, Version
from app.problems import ProblemError
from app.trip_export import export_ics, export_text

router = APIRouter(prefix="/trips")

TripId = Annotated[UUID, Path(alias="tripId")]

# Build a consistent snapshot in one statement, including days with no items.
TRIP_DETAILS = """
SELECT trip.*, COALESCE((
    SELECT jsonb_agg(jsonb_build_object(
        'id', day.id,
        'date', day.day_date,
        'start_time', day.start_time,
        'end_time', day.end_time,
        'items', COALESCE((
            SELECT jsonb_agg(jsonb_build_object(
                'id', item.id,
                'place_id', item.place_id,
                'place', jsonb_build_object(
                    'id', place.id, 'name', place.name, 'city', place.city,
                    'district', place.district
                ),
                'seq', item.seq,
                'locked', item.locked,
                'planned_start', item.planned_start,
                'planned_end', item.planned_end
            ) ORDER BY item.seq)
            FROM day_item AS item
            JOIN place ON place.id = item.place_id
            WHERE item.day_id = day.id
        ), '[]'::jsonb)
    ) ORDER BY day.day_date)
    FROM trip_day AS day
    WHERE day.trip_id = trip.id
), '[]'::jsonb) AS days
FROM trip
"""


@router.get("", response_model=list[Trip], response_model_exclude_none=True)
def list_trips(db: Db):
    return db.execute(TRIP_DETAILS + "ORDER BY start_date, id").fetchall()


@router.get("/{tripId}", response_model=Trip, response_model_exclude_none=True)
def get_trip(trip_id: TripId, db: Db):
    return trip_details(db, trip_id)


@router.get(
    "/{tripId}/export",
    response_class=Response,
    responses={
        200: {
            "content": {
                "text/calendar": {"schema": {"type": "string"}},
                "text/plain": {"schema": {"type": "string"}},
            },
        },
    },
)
def export_trip(
    trip_id: TripId,
    db: Db,
    output_format: Annotated[Literal["ics", "text"], Query(alias="format")] = "ics",
) -> Response:
    trip = Trip.model_validate(trip_details(db, trip_id))
    if output_format == "ics":
        content, media_type, extension = export_ics(trip), "text/calendar", "ics"
    else:
        content, media_type, extension = export_text(trip), "text/plain", "txt"
    return Response(
        content,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="trip-{trip.id}.{extension}"'},
    )


@router.post("", status_code=201, response_model=Trip, response_model_exclude_none=True)
def create_trip(body: TripInput, db: Db):
    validate_dates(body.start_date, body.end_date)
    row = db.execute(
        """
        INSERT INTO trip (name, start_date, end_date, pace)
        VALUES (%s, %s, %s, %s) RETURNING id
        """,
        (body.name, body.start_date, body.end_date, body.pace),
    ).fetchone()
    assert row is not None
    add_missing_days(db, row["id"], body.start_date, body.end_date)
    return trip_details(db, row["id"])


@router.patch("/{tripId}", response_model=Trip, response_model_exclude_none=True)
def update_trip(trip_id: TripId, body: TripPatch, db: Db):
    current = lock_trip(db, trip_id, body.version)
    changes = body.model_dump(by_alias=False, exclude_unset=True, exclude={"version"})
    updated = current | changes
    start_date = updated["start_date"]
    end_date = updated["end_date"]
    validate_dates(start_date, end_date)

    if (start_date, end_date) != (current["start_date"], current["end_date"]):
        # Lock removed days before checking their items so inserts cannot race the check.
        removed = db.execute(
            """
            SELECT id FROM trip_day
            WHERE trip_id = %s AND day_date NOT BETWEEN %s AND %s
            FOR UPDATE
            """,
            (trip_id, start_date, end_date),
        ).fetchall()
        if removed:
            ids = [day["id"] for day in removed]
            if db.execute(
                "SELECT 1 FROM day_item WHERE day_id = ANY(%s) LIMIT 1", (ids,)
            ).fetchone():
                raise ProblemError(422, "trip_days_in_use", "新日期區間會移除已有景點的日期")
            db.execute("DELETE FROM trip_day WHERE id = ANY(%s)", (ids,))
        add_missing_days(db, trip_id, start_date, end_date)

    if changes:
        db.execute(
            """
            UPDATE trip
            SET name = %(name)s, start_date = %(start_date)s, end_date = %(end_date)s,
                pace = %(pace)s, version = version + 1, updated_at = now()
            WHERE id = %(id)s
            """,
            updated,
        )
    return trip_details(db, trip_id)


@router.delete("/{tripId}", status_code=204, response_class=Response)
def delete_trip(trip_id: TripId, version: Annotated[Version, Query()], db: Db) -> Response:
    lock_trip(db, trip_id, version)
    db.execute("DELETE FROM trip WHERE id = %s", (trip_id,))
    return Response(status_code=204)


def trip_details(db: Database, trip_id: UUID):
    row = db.execute(TRIP_DETAILS + "WHERE trip.id = %s", (trip_id,)).fetchone()
    if row is None:
        raise ProblemError(404, "trip_not_found", "找不到行程")
    return row


def lock_trip(db: Database, trip_id: UUID, version: int):
    row = db.execute("SELECT * FROM trip WHERE id = %s FOR UPDATE", (trip_id,)).fetchone()
    if row is None:
        raise ProblemError(404, "trip_not_found", "找不到行程")
    if row["version"] != version:
        raise ProblemError(409, "version_conflict", "行程已被更新", currentVersion=row["version"])
    return row


def validate_dates(start_date: date, end_date: date) -> None:
    if end_date < start_date:
        raise ProblemError(422, "invalid_trip_dates", "結束日期不得早於開始日期")


def add_missing_days(db: Database, trip_id: UUID, start_date: date, end_date: date) -> None:
    db.execute(
        """
        INSERT INTO trip_day (trip_id, day_date)
        SELECT %(id)s, %(start)s::date + day_offset
        FROM generate_series(0, %(days)s) AS day_offset
        ON CONFLICT (trip_id, day_date) DO NOTHING
        """,
        {"id": trip_id, "start": start_date, "days": (end_date - start_date).days},
    )
