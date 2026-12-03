"""Parse ICS/iCal feeds into normalized event dicts with RRULE expansion."""

from __future__ import annotations

import hashlib
import logging
from datetime import UTC, date, datetime, timedelta
from typing import Any

from dateutil.rrule import rrulestr
from icalendar import Calendar

logger = logging.getLogger(__name__)


def _stable_source_id(feed_id: str, uid: str) -> str:
    digest = hashlib.sha256(f"{feed_id}:{uid}".encode()).hexdigest()
    return digest[:16]


def _ics_status_to_event_status(status: str | None) -> tuple[str | None, float | None]:
    if not status:
        return "confirmed", 0.9
    normalized = status.strip().upper()
    if normalized == "CANCELLED":
        return None, None
    if normalized == "TENTATIVE":
        return "tentative", 0.5
    return "confirmed", 0.9


def _to_date(value: date | datetime) -> date:
    if isinstance(value, datetime):
        if value.tzinfo is not None:
            return value.astimezone(UTC).date()
        return value.date()
    return value


def _to_datetime(value: date | datetime) -> datetime:
    if isinstance(value, datetime):
        if value.tzinfo is None:
            return value.replace(tzinfo=UTC)
        return value.astimezone(UTC)
    return datetime.combine(value, datetime.min.time(), tzinfo=UTC)


def _format_when_raw(start: date | datetime, end: date | datetime | None) -> str:
    if isinstance(start, datetime):
        start_s = start.isoformat()
    else:
        start_s = start.isoformat()
    if end is None:
        return start_s
    if isinstance(end, datetime):
        return f"{start_s} — {end.isoformat()}"
    return f"{start_s} — {end.isoformat()}"


def _parse_location(location: str | None) -> tuple[str | None, list[str] | None]:
    if not location or not location.strip():
        return None, None
    lines = [line.strip() for line in location.replace("\\n", "\n").split("\n") if line.strip()]
    if not lines:
        return None, None
    if len(lines) == 1:
        return lines[0], [lines[0]]
    return lines[0], lines


def _geo_coords(component: Any) -> tuple[float | None, float | None]:
    geo = component.get("GEO")
    if geo is None:
        return None, None
    try:
        lat, lon = geo.decoded
        return float(lat), float(lon)
    except (TypeError, ValueError, AttributeError):
        return None, None


def _expand_instances(
    component: Any,
    *,
    window_start: date,
    window_end: date,
) -> list[tuple[date | datetime, date | datetime | None]]:
    dtstart_prop = component.get("DTSTART")
    if dtstart_prop is None:
        return []
    dtstart = dtstart_prop.dt
    dtend_prop = component.get("DTEND")
    dtend = dtend_prop.dt if dtend_prop is not None else None

    duration: timedelta | None = None
    if dtend is not None:
        duration = _to_datetime(dtend) - _to_datetime(dtstart)

    rrule = component.get("RRULE")
    if rrule is None:
        inst_start = dtstart
        inst_end = dtend
        inst_date = _to_date(inst_start)
        if window_start <= inst_date <= window_end:
            return [(inst_start, inst_end)]
        return []

    rule_str_parts = []
    if isinstance(dtstart, datetime):
        if dtstart.tzinfo is not None:
            rule_str_parts.append(f"DTSTART:{_to_datetime(dtstart).strftime('%Y%m%dT%H%M%SZ')}")
        else:
            rule_str_parts.append(f"DTSTART:{dtstart.strftime('%Y%m%dT%H%M%S')}")
    else:
        rule_str_parts.append(f"DTSTART;VALUE=DATE:{dtstart.strftime('%Y%m%d')}")
    rule_str_parts.append(f"RRULE:{rrule.to_ical().decode()}")
    rule_str = "\n".join(rule_str_parts)
    try:
        rule = rrulestr(rule_str, ignoretz=True)
    except (ValueError, TypeError) as exc:
        logger.debug("RRULE parse failed uid=%s: %s", component.get("UID"), exc)
        inst_date = _to_date(dtstart)
        if window_start <= inst_date <= window_end:
            return [(dtstart, dtend)]
        return []

    window_end_dt = datetime.combine(window_end, datetime.max.time())
    window_start_dt = datetime.combine(window_start, datetime.min.time())
    if isinstance(dtstart, datetime) and dtstart.tzinfo is not None:
        window_end_dt = window_end_dt.replace(tzinfo=UTC)
        window_start_dt = window_start_dt.replace(tzinfo=UTC)
    occurrences = rule.between(window_start_dt, window_end_dt, inc=True)

    instances: list[tuple[date | datetime, date | datetime | None]] = []
    for occ in occurrences:
        if isinstance(dtstart, date) and not isinstance(dtstart, datetime):
            occ_end = None
            if duration is not None:
                occ_end = _to_date(_to_datetime(occ) + duration)
            instances.append((occ.date() if isinstance(occ, datetime) else occ, occ_end))
        else:
            occ_end = None
            if duration is not None:
                occ_end = _to_datetime(occ) + duration
            instances.append((occ, occ_end))
    return instances


def parse_ics_content(
    content: bytes,
    *,
    feed_id: str,
    feed_url: str,
    city: str,
    state: str,
    geo_cell: str,
    category: str,
    horizon_months: int = 24,
    today: date | None = None,
) -> list[dict[str, Any]]:
    base = today or date.today()
    window_start = base
    window_end = base + timedelta(days=max(1, horizon_months) * 31)

    try:
        calendar = Calendar.from_ical(content)
    except (ValueError, TypeError) as exc:
        logger.warning("ICS parse failed feed_id=%s: %s", feed_id, exc)
        return []

    events: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()

    for component in calendar.walk("VEVENT"):
        status_raw = component.get("STATUS")
        status_str = str(status_raw).strip() if status_raw is not None else None
        event_status, confidence = _ics_status_to_event_status(status_str)
        if event_status is None:
            continue

        uid_raw = component.get("UID")
        uid = str(uid_raw).strip() if uid_raw is not None else ""
        if not uid:
            continue

        summary_raw = component.get("SUMMARY")
        title = str(summary_raw).strip() if summary_raw is not None else ""
        if not title:
            continue

        location_raw = component.get("LOCATION")
        location = str(location_raw).strip() if location_raw is not None else None
        venue, address = _parse_location(location)

        description_raw = component.get("DESCRIPTION")
        description = str(description_raw).strip() if description_raw is not None else None

        url_raw = component.get("URL")
        link = str(url_raw).strip() if url_raw is not None else None

        lat, lon = _geo_coords(component)

        rrule_raw = component.get("RRULE")
        recurrence_rule = rrule_raw.to_ical().decode() if rrule_raw is not None else None
        is_recurring = recurrence_rule is not None

        source_id = _stable_source_id(feed_id, uid)

        for inst_start, inst_end in _expand_instances(
            component,
            window_start=window_start,
            window_end=window_end,
        ):
            instance_date = _to_date(inst_start)
            dedupe_key = (source_id, instance_date.isoformat())
            if dedupe_key in seen:
                continue
            seen.add(dedupe_key)

            start_date_iso = instance_date.isoformat()
            end_date_iso = _to_date(inst_end).isoformat() if inst_end is not None else None
            when_raw = _format_when_raw(inst_start, inst_end)

            events.append(
                {
                    "feed_id": feed_id,
                    "feed_url": feed_url,
                    "city": city,
                    "state": state,
                    "geo_cell": geo_cell,
                    "category": category,
                    "source_id": source_id,
                    "series_uid": uid,
                    "title": title,
                    "event_status": event_status,
                    "confidence": confidence,
                    "recurrence_rule": recurrence_rule,
                    "is_recurring": is_recurring,
                    "instance_date": start_date_iso,
                    "start_date": start_date_iso,
                    "end_date": end_date_iso,
                    "start_date_raw": when_raw,
                    "when_raw": when_raw,
                    "venue": venue,
                    "address": address,
                    "link": link,
                    "description": description,
                    "lat": lat,
                    "lon": lon,
                    "raw": {
                        "uid": uid,
                        "status": status_str,
                        "summary": title,
                        "location": location,
                    },
                }
            )

    return events
