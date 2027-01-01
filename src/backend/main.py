"""FastAPI startup checks and local service readiness."""

import json
import logging
import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import date
from secrets import token_urlsafe
from uuid import UUID, uuid4

import httpx
from fastapi import Cookie, Depends, FastAPI, HTTPException, Response
from fastapi.responses import JSONResponse
from langgraph.checkpoint.base import empty_checkpoint
from langgraph.checkpoint.redis import RedisSaver
from pydantic import BaseModel, ConfigDict, Field, StrictBool
from redis import Redis
from redis.exceptions import RedisError

from backend.agent import Answer, Proposal, answer_question
from backend.auth import resolve_worker
from backend.config import profile
from backend.conversations import Conversations, owner_key
from backend.planning import mark_unavailable, resolve_viewer


# Write and read back a temporary conversation before accepting traffic.
# This catches Redis setups that respond to a ping but cannot store
# the history needed for follow-up questions.
def verify_checkpoint(client: Redis, minutes: int = 30) -> RedisSaver:
    """Exercise the actual saver once at startup, then remove only our test thread."""
    saver = RedisSaver(redis_client=client, ttl={"default_ttl": minutes})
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
    return saver


# Validate the chat settings and prepare a shared conversation store
# before FastAPI accepts requests. Close its Redis connection when
# the application stops or setup fails.
@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Verify Redis before serving requests and release the pool on shutdown."""
    app.state.profile = profile()
    minutes = int(os.getenv("CHAT_IDLE_MINUTES", "30"))
    if minutes < 1:
        raise ValueError("CHAT_IDLE_MINUTES must be positive")
    client = None
    try:
        client = Redis.from_url(
            os.environ["REDIS_URL"], socket_timeout=3, socket_connect_timeout=3
        )
        saver = verify_checkpoint(client, minutes)
        app.state.conversations = Conversations(client, saver, minutes)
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


class ChatRequest(BaseModel):
    """Only user text and an optional thread reference may come from the UI."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    message: str = Field(min_length=1, max_length=2000)
    conversation_id: UUID | None = None


class ChatResponse(Answer):
    """Return a reusable reference to this owner's conversation."""

    conversation_id: UUID
    action_id: UUID | None = None


class Decision(BaseModel):
    """The client can accept or reject a proposal but cannot edit its payload."""

    model_config = ConfigDict(extra="forbid")
    conversation_id: UUID
    action_id: UUID
    confirm: StrictBool


# Process the worker's decision once so repeated clicks cannot repeat
# an update. Cancel discards the proposal. Confirm marks the worker
# unavailable on the date stored by the server.
@app.post("/availability/decision")
def decide(
    request: Decision, worker_id: str | None = Depends(resolve_worker)
) -> Answer:
    """Consume a proposal under the same ownership check and lock as chat."""
    if not worker_id:
        raise HTTPException(403, "Worker access required.")
    store = app.state.conversations
    owner = owner_key(worker_id, "", app.state.profile)
    try:
        with store.turn(request.conversation_id, owner) as (thread, history):
            key = f"chat:pending:{thread}"
            raw = store.client.get(key)
            pending = json.loads(raw) if raw else {}
            if pending.get("id") != str(request.action_id) or pending["owner"] != owner:
                raise HTTPException(409, "Proposal expired or replaced.")
            # Consume before contacting planning, even if the response is lost.
            if store.client.getdel(key) != raw:
                raise HTTPException(409, "Proposal expired or replaced.")
            day = date.fromisoformat(pending["day"])
            dutch = pending["dutch"]
            text = "Niets gewijzigd." if dutch else "No changes made."
            if request.confirm:
                viewer = resolve_viewer(worker_id)
                if day < viewer.today:
                    raise HTTPException(409, "Proposal expired.")
                if not mark_unavailable(viewer, day):
                    raise HTTPException(503, "Update unverified. Contact planning.")
                text = (
                    f"Niet beschikbaar op {day:%d-%m-%Y}. Je diensten blijven staan totdat de planning ze vrijgeeft."
                    if dutch
                    else f"Unavailable on {day:%d %B %Y}. Scheduled shifts remain until planning releases them."
                )
            history.extend(
                [
                    {
                        "role": "user",
                        "content": "Confirm" if request.confirm else "Cancel",
                    },
                    {"role": "assistant", "content": text},
                ]
            )
            return Answer(
                answer=text, sources=["availability-records"] if request.confirm else []
            )
    except (httpx.HTTPError, RedisError, ValueError, TypeError, KeyError, RuntimeError):
        raise HTTPException(503, "Decision unverified. Contact planning.") from None


# Run one message in the caller's conversation and save the visible
# exchange. If the agent suggests an availability change, return an
# expiring reference so the worker can review it before any update.
@app.post("/chat")
def chat(
    request: ChatRequest,
    response: Response,
    worker_id: str | None = Depends(resolve_worker),
    guest: str | None = Cookie(default=None, alias="flexpunt_guest"),
) -> ChatResponse:
    """Validate ownership before lookup and save only the user-visible exchange."""
    if worker_id and guest:
        response.delete_cookie("flexpunt_guest", path="/chat")
    if not worker_id and not guest:
        guest = token_urlsafe(32)
        response.set_cookie(
            "flexpunt_guest", guest, httponly=True, samesite="strict", path="/chat"
        )
    try:
        owner = owner_key(worker_id, guest or "", app.state.profile)
        with app.state.conversations.turn(request.conversation_id, owner) as (
            thread,
            history,
        ):
            # A correction or any subsequent turn supersedes the old proposal.
            store = app.state.conversations
            key = f"chat:pending:{thread}"
            store.client.delete(key)
            action_id = None
            reply = answer_question(request.message, resolve_viewer(worker_id), history)
            if worker_id and isinstance(reply, Proposal):
                action_id = uuid4()
                pending = {
                    "owner": owner,
                    "id": str(action_id),
                    "day": reply.day.isoformat(),
                    "dutch": reply.dutch,
                }
                store.client.set(key, json.dumps(pending), ex=min(300, store.seconds))
            history.extend(
                [
                    {"role": "user", "content": request.message},
                    {"role": "assistant", "content": reply.answer},
                ]
            )
    except HTTPException:
        raise
    except Exception as exc:  # noqa: BLE001 - keep gateway errors and credentials private
        logging.getLogger(__name__).warning("Chat failed (%s)", type(exc).__name__)
        # A failed lookup is never evidence that someone has no work scheduled.
        if worker_id:
            raise HTTPException(
                503,
                "I couldn't verify your information. Please contact planning@flexpunt.example.",
            ) from None
        raise HTTPException(
            503,
            "Chat unavailable. Please contact info@flexpunt.example.",
        ) from None
    return ChatResponse(
        **reply.model_dump(), conversation_id=thread, action_id=action_id
    )


# Check Redis and the planning clock so a local setup problem can be
# traced to the affected service without spending model credits.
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
