"""Validate test credentials without exposing account records to the agent."""

import json
from pathlib import Path

from fastapi import HTTPException, Request

ACCOUNTS = Path(__file__).resolve().parents[2] / "test-accounts.json"


# Match the bearer token to a test account before granting access to
# worker records. A missing header allows public access, while invalid
# credentials stop the request.
def resolve_worker(request: Request) -> str | None:
    """Only the test-account mapping can supply an authenticated worker ID."""
    headers = request.headers.getlist("authorization")
    if not headers:
        return None

    # Never silently reinterpret a malformed or duplicate credential as a guest.
    scheme, _, token = headers[0].partition(" ")
    accounts = json.loads(ACCOUNTS.read_text(encoding="utf-8"))
    if len(headers) == 1 and scheme.lower() == "bearer":
        for account in accounts:
            if token and token == account["token"] and account["worker_id"]:
                return account["worker_id"]
    raise HTTPException(401, "Invalid test credentials")
