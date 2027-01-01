"""Validate test credentials without exposing account records to the agent."""

import json
from pathlib import Path

from fastapi import HTTPException, Request

ACCOUNTS = Path(__file__).resolve().parents[1] / "test-accounts.json"


def validate_credentials(request: Request) -> None:
    """Accept guests and known tokens. Both receive only public tools in Phase 2."""
    headers = request.headers.getlist("authorization")
    if not headers:
        return

    # Never silently reinterpret a malformed or duplicate credential as a guest.
    scheme, _, token = headers[0].partition(" ")
    accounts = json.loads(ACCOUNTS.read_text(encoding="utf-8"))
    if (
        len(headers) != 1
        or scheme.lower() != "bearer"
        or not any(token == account["token"] for account in accounts)
    ):
        raise HTTPException(401, "Invalid test credentials")
