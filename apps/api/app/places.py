from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Path, Query, Response
from psycopg import errors, sql
from psycopg.types.json import Jsonb

from app.database import Db
from app.models import Place, PlaceInput, PlacePatch
from app.problems import ProblemError

router = APIRouter(prefix="/places")
PlaceId = Annotated[UUID, Path(alias="placeId")]


@router.get("", response_model=list[Place], response_model_exclude_none=True)
def list_places(
    db: Db,
    city: str | None = None,
    district: str | None = None,
    include_archived: Annotated[bool, Query(alias="includeArchived")] = False,
):
    return db.execute(
        """
        SELECT * FROM place
        WHERE (%(city)s::text IS NULL OR city = %(city)s)
          AND (%(district)s::text IS NULL OR district = %(district)s)
          AND (%(include_archived)s OR NOT archived)
        ORDER BY city, district, name, id
        """,
        {"city": city, "district": district, "include_archived": include_archived},
    ).fetchall()


@router.get("/{placeId}", response_model=Place, response_model_exclude_none=True)
def get_place(place_id: PlaceId, db: Db):
    row = db.execute("SELECT * FROM place WHERE id = %s", (place_id,)).fetchone()
    if row is None:
        raise ProblemError(404, "place_not_found", "找不到景點")
    return row


@router.post("", status_code=201, response_model=Place, response_model_exclude_none=True)
def create_place(body: PlaceInput, db: Db):
    try:
        return db.execute(
            """
            INSERT INTO place (
                city, district, name, lat, lon, suggested_stay_minutes,
                priority, opening_hours, source, source_id
            )
            VALUES (
                %(city)s, %(district)s, %(name)s, %(lat)s, %(lon)s, %(suggested_stay_minutes)s,
                %(priority)s, %(opening_hours)s, %(source)s, %(source_id)s
            )
            RETURNING *
            """,
            place_values(body),
        ).fetchone()
    except errors.UniqueViolation as exc:
        if exc.diag.constraint_name != "place_source_uniq":
            raise
        raise ProblemError(409, "duplicate_place_source", "景點來源識別碼已存在") from exc


@router.patch("/{placeId}", response_model=Place, response_model_exclude_none=True)
def update_place(place_id: PlaceId, body: PlacePatch, db: Db):
    changes = place_values(body, exclude_unset=True)
    if not changes:
        return get_place(place_id, db)

    assignments = sql.SQL(", ").join(
        sql.SQL("{} = {}").format(sql.Identifier(field), sql.Placeholder(field))
        for field in changes
    )
    row = db.execute(
        sql.SQL("UPDATE place SET {}, updated_at = now() WHERE id = %(id)s RETURNING *").format(
            assignments
        ),
        {**changes, "id": place_id},
    ).fetchone()
    if row is None:
        raise ProblemError(404, "place_not_found", "找不到景點")
    return row


@router.delete("/{placeId}", status_code=204, response_class=Response)
def delete_place(place_id: PlaceId, db: Db) -> Response:
    try:
        row = db.execute("DELETE FROM place WHERE id = %s RETURNING id", (place_id,)).fetchone()
    except errors.ForeignKeyViolation as exc:
        if exc.diag.constraint_name != "day_item_place_id_fkey":
            raise
        raise ProblemError(409, "place_in_use", "景點仍被行程使用，可改為封存") from exc
    if row is None:
        raise ProblemError(404, "place_not_found", "找不到景點")
    return Response(status_code=204)


def place_values(body: PlaceInput | PlacePatch, *, exclude_unset: bool = False):
    values = body.model_dump(by_alias=False, exclude_unset=exclude_unset, exclude={"opening_hours"})
    if body.opening_hours is not None:
        values["opening_hours"] = Jsonb(
            body.opening_hours.model_dump(by_alias=True, exclude_unset=True)
        )
    elif not exclude_unset:
        values["opening_hours"] = None
    return values
