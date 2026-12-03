import re
from datetime import UTC, date, time
from uuid import UUID

from app.models import Trip, format_local_time

ICS_CONTROL_CHARACTERS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def export_text(trip: Trip) -> str:
    lines = [trip.name, f"{trip.start_date} – {trip.end_date}"]
    for day in trip.days:
        start = format_local_time(day.start_time)
        end = format_local_time(day.end_time)
        lines.extend(("", f"{day.date}  {start}–{end}"))
        if not day.items:
            lines.append("尚無景點")
        for item in day.items:
            slot = "未定時"
            if item.planned_start is not None:
                slot = format_local_time(item.planned_start)
                if item.planned_end is not None:
                    slot += f"–{format_local_time(item.planned_end)}"
            lines.append(f"{slot}  {item.place.name}")
    return "\n".join(lines) + "\n"


def export_ics(trip: Trip) -> str:
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//TripPlanner//Trip Export//ZH"]
    dtstamp = trip.updated_at.astimezone(UTC).strftime("%Y%m%dT%H%M%SZ")
    if not trip.days:
        lines.extend(event(trip.id, dtstamp, trip.name, trip.start_date))
    for day in trip.days:
        if not day.items:
            lines.extend(event(day.id, dtstamp, trip.name, day.date, day.start_time, day.end_time))
        for item in day.items:
            lines.extend(
                event(
                    item.id,
                    dtstamp,
                    item.place.name,
                    day.date,
                    item.planned_start,
                    item.planned_end,
                )
            )
    lines.append("END:VCALENDAR")
    return "\r\n".join(fold_line(line) for line in lines) + "\r\n"


def event(
    event_id: UUID,
    stamp: str,
    title: str,
    day: date,
    start: time | None = None,
    end: time | None = None,
) -> list[str]:
    safe_title = ICS_CONTROL_CHARACTERS.sub("", title)
    safe_title = (
        safe_title.replace("\\", "\\\\")
        .replace("\r\n", "\n")
        .replace("\r", "\n")
        .replace("\n", "\\n")
        .replace(";", "\\;")
        .replace(",", "\\,")
    )
    day_code = day.isoformat().replace("-", "")
    lines = [
        "BEGIN:VEVENT",
        f"UID:{event_id}@tripplanner",
        f"DTSTAMP:{stamp}",
        f"SUMMARY:{safe_title}",
    ]
    if start is None:
        lines.append(f"DTSTART;VALUE=DATE:{day_code}")
    else:
        start_code = format_local_time(start).replace(":", "")
        lines.append(f"DTSTART:{day_code}T{start_code}00")
        if end is not None:
            end_code = format_local_time(end).replace(":", "")
            if end_code > start_code:
                lines.append(f"DTEND:{day_code}T{end_code}00")
    lines.append("END:VEVENT")
    return lines


def fold_line(line: str) -> str:
    # iCalendar folds by octets, without splitting a UTF-8 character.
    parts = []
    start = width = 0
    for index, character in enumerate(line):
        size = len(character.encode("utf-8"))
        if width + size > 75:
            parts.append(line[start:index])
            start, width = index, 1  # Continuation lines start with a space.
        width += size
    parts.append(line[start:])
    return "\r\n ".join(parts)
