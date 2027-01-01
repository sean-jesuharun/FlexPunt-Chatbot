"""Authorize each turn before loading its bounded LangGraph history."""

import json
from contextlib import contextmanager
from hashlib import sha256
from uuid import UUID, uuid4

from fastapi import HTTPException
from langgraph.checkpoint.base import BaseCheckpointSaver, empty_checkpoint
from redis import Redis

History = list[dict[str, str]]
MAX_MESSAGES = 8  # Four completed turns keep follow-up prompts small.


# Combine the account or guest browser identity with the model profile
# so switching accounts or models cannot carry conversation history over.
def owner_key(worker_id: str | None, guest: str, profile: str) -> str:
    """Separate anonymous browsers, authenticated accounts and model profiles."""
    identity = f"worker:{worker_id}" if worker_id else f"guest:{guest}"
    return sha256(f"{profile}:{identity}".encode()).hexdigest()


# Give the same response for an expired chat and a chat owned by
# someone else so callers cannot tell which conversation IDs are valid.
def unavailable() -> HTTPException:
    """Do not reveal whether another user's conversation exists."""
    return HTTPException(404, "Conversation unavailable. Please start a new chat.")


class Conversations:
    """Publish a checkpoint only after the agent has finished a successful turn."""

    # Keep the Redis client for ownership checks and the checkpoint saver
    # for messages. Convert the idle period to seconds for Redis expiry.
    def __init__(self, client: Redis, saver: BaseCheckpointSaver, minutes: int):
        """Keep the authorization record on the same idle timeout as history."""
        self.client = client
        self.saver = saver
        self.seconds = minutes * 60

    # Open a new chat or restore the owner's latest messages. Hold the
    # conversation lock while the caller handles the turn, then publish
    # the recent history only if the caller finishes successfully.
    @contextmanager
    def turn(self, requested: UUID | None, owner: str):
        """Serialize turns and expose only the last checkpoint committed by this owner."""
        thread = requested or uuid4()
        key = f"chat:owner:{thread}"
        config = {"configurable": {"thread_id": str(thread), "checkpoint_ns": ""}}
        # Only one request may append to this thread. Check ownership before
        # reporting contention so a busy thread is also invisible to outsiders.
        record = self.client.get(key) if requested else None
        if requested and (not record or json.loads(record)["owner"] != owner):
            raise unavailable()
        lock = self.client.lock(f"chat:lock:{thread}", timeout=600, blocking=False)
        if not lock.acquire():
            raise HTTPException(409, "A reply is already in progress.")
        try:
            history: History = []
            if requested:
                # Re-read after locking to avoid racing an expiry or another turn.
                record = self.client.get(key)
                if not record or json.loads(record)["owner"] != owner:
                    raise unavailable()
                config["configurable"]["checkpoint_id"] = json.loads(record)[
                    "checkpoint"
                ]
                checkpoint = self.saver.get(config)
                if not checkpoint:
                    raise unavailable()
                history = checkpoint["channel_values"]["messages"]

            yield thread, history

            # Never persist model internals, tool payloads or authorization headers.
            checkpoint = empty_checkpoint()
            checkpoint["channel_values"] = {"messages": history[-MAX_MESSAGES:]}
            checkpoint["channel_versions"] = {"messages": checkpoint["id"]}
            saved = self.saver.put(
                config, checkpoint, {}, checkpoint["channel_versions"]
            )
            pointer = {
                "owner": owner,
                "checkpoint": saved["configurable"]["checkpoint_id"],
            }
            if not lock.owned():
                raise RuntimeError("Conversation lock expired")
            self.client.set(key, json.dumps(pointer), ex=self.seconds)
        finally:
            lock.release()
