"""FastAPI startup checks and local service readiness."""

import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import date
from uuid import uuid4

import httpx
from fastapi import FastAPI
from fastapi.responses import JSONResponse
from langgraph.checkpoint.base import empty_checkpoint
from langgraph.checkpoint.redis import RedisSaver
from redis import Redis
from redis.exceptions import RedisError

from backend.config import profile


def verify_checkpoint(client: Redis) -> None:
    """Exercise the actual saver once at startup, then remove only our test thread."""
    saver = RedisSaver(redis_client=client)
    # PING alone cannot verify the search indexes and JSON support LangGraph needs.
    saver.setup()
    # A unique thread keeps concurrent startups from deleting each other's probes.
    thread = f"health-{uuid4()}"
    config = {"configurable": {"thread_id": thread, "checkpoint_ns": ""}}
    checkpoint = empty_checkpoint()
    checkpoint["channel_values"] = {"probe": thread}
    checkpoint["channel_versions"] = {"probe": "1"}
    try:
        saved = saver.put(config, checkpoint, {}, {"probe": "1"})
        restored = saver.get(saved)
        if not restored or restored["channel_values"].get("probe") != thread:
            raise RuntimeError("Redis checkpoint mismatch")
    finally:
        saver.delete_thread(thread)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Verify Redis before serving requests and release the pool on shutdown."""
    app.state.profile = profile()
    client = None
    try:
        client = Redis.from_url(
            os.environ["REDIS_URL"], socket_timeout=3, socket_connect_timeout=3
        )
        verify_checkpoint(client)
    except Exception:  # noqa: BLE001 - hide connection URLs in startup diagnostics
        if client is not None:
            client.close()
        raise RuntimeError(
            "Checkpoint setup failed. Check REDIS_URL and Redis modules."
        ) from None
    app.state.redis = client
    try:
        yield
    finally:
        client.close()


app = FastAPI(lifespan=lifespan)


@app.get("/health")
def health() -> JSONResponse:
    """Report local dependencies independently, without invoking the gateway."""
    failed = []
    today = None
    try:
        app.state.redis.ping()
    except RedisError:
        failed.append("redis")
    try:
        # The planning server owns the simulated date. Never use the host clock.
        url = os.environ["PLANNING_URL"].rstrip("/")
        response = httpx.get(f"{url}/today", timeout=2, trust_env=False)
        response.raise_for_status()
        today = date.fromisoformat(response.json()["today"]).isoformat()
    except (KeyError, TypeError, ValueError, httpx.HTTPError):
        failed.append("planning")
    return JSONResponse(
        {
            "ready": not failed,
            "unavailable": failed,
            "today": today,
            "profile": app.state.profile,
        },
        status_code=503 if failed else 200,
    )
