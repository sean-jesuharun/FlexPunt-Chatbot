"""Worker-scoped boundary around the planning server, which trusts every caller."""

import os
from datetime import date, time
from typing import Literal, Self

import httpx
from pydantic import BaseModel, ConfigDict, StrictBool, model_validator


class DateRange(BaseModel):
    """Inclusive dates supplied by the agent, with no identity override."""

    model_config = ConfigDict(extra="forbid")
    start: date
    end: date

    # Check the dates before looking up records. A reversed range is a
    # request error and could otherwise look like a week with no shifts.
    @model_validator(mode="after")
    def chronological(self) -> Self:
        """Reject reversed ranges instead of reporting an empty schedule."""
        if self.end < self.start:
            raise ValueError("End must be on or after start")
        return self


class Shift(BaseModel):
    """Allow only the fields required to describe a scheduled shift."""

    date: date
    start: time
    end: time
    client: str
    role: str
    status: Literal["confirmed", "cancelled"]


class Availability(BaseModel):
    """A missing declaration differs from an explicit false value."""

    date: date
    available: StrictBool


class Viewer(BaseModel):
    """Immutable, request-local identity. Never serialize it into model messages."""

    model_config = ConfigDict(frozen=True)
    today: date
    worker_id: str | None = None
    contract: Literal["payroll", "freelance"] | None = None


# Read JSON from the planning service with a short timeout. Let failed
# requests reach the caller so it can report that records are unavailable.
def _get(path: str, **params: str):
    """Fail on HTTP errors before interpreting any response as business data."""
    url = os.environ["PLANNING_URL"].rstrip("/")
    response = httpx.get(f"{url}/{path}", params=params, timeout=3, trust_env=False)
    response.raise_for_status()
    return response.json()


# Use the planning calendar for relative dates such as "next Friday".
# For a signed-in worker, also look up the contract that determines
# which policy terms apply to their question.
def resolve_viewer(worker_id: str | None) -> Viewer:
    """Use the assignment clock and discard the roster after selecting one contract."""
    today = date.fromisoformat(_get("today")["today"])
    if not worker_id:
        return Viewer(today=today)
    matches = [w["contract"] for w in _get("workers") if w["id"] == worker_id]
    if len(matches) != 1 or not matches[0]:
        raise ValueError("Cannot resolve worker contract")
    return Viewer(today=today, worker_id=worker_id, contract=matches[0])


# Fetch shifts or availability for the signed-in worker, then check
# each record's owner and date locally because the mock service does
# not enforce account permissions.
def own_records(viewer: Viewer, resource: str, period: DateRange) -> list[dict]:
    """Enforce ownership on both sides of the call, even if the API ignores filters."""
    schema = {"shifts": Shift, "availability": Availability}.get(resource)
    if not viewer.worker_id or not viewer.contract or schema is None:
        raise PermissionError("Worker access required")
    rows = _get(resource, worker_id=viewer.worker_id)
    if not isinstance(rows, list):
        raise TypeError("Expected planning records")
    records = []
    for row in rows:
        if not row["worker_id"]:
            raise ValueError("Missing record owner")
        if row["worker_id"] != viewer.worker_id:
            continue
        record = schema.model_validate(row)
        if period.start <= record.date <= period.end:
            records.append(record.model_dump(mode="json"))
    return sorted(records, key=lambda r: (r["date"], r.get("start", "")))


# Record a confirmed day of unavailability without changing any shifts.
# If the response is unclear, read the day back to check whether the
# first request succeeded before reporting the outcome.
def mark_unavailable(viewer: Viewer, day: date) -> bool:
    """Send one confirmed change. A lost response must never trigger a second PUT."""
    if not viewer.worker_id or not viewer.contract or day < viewer.today:
        raise PermissionError("A current worker and date are required")
    expected = {"date": day.isoformat(), "available": False}
    payload = {"worker_id": viewer.worker_id, **expected}
    url = os.environ["PLANNING_URL"].rstrip("/")
    try:
        response = httpx.put(
            f"{url}/availability", json=payload, timeout=3, trust_env=False
        )
        response.raise_for_status()
        reply = response.json()
        if reply == payload and reply["available"] is False:
            return True
    except (httpx.HTTPError, ValueError):
        # Planning may have committed the change before the connection failed.
        pass
    return own_records(viewer, "availability", DateRange(start=day, end=day)) == [
        expected
    ]
