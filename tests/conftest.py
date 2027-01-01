"""Isolate conversation storage between offline API tests."""

from unittest.mock import Mock

import pytest
from langgraph.checkpoint.memory import InMemorySaver

from backend.conversations import Conversations
from backend.main import app


@pytest.fixture(autouse=True)
def conversations(monkeypatch):
    """Exercise real LangGraph serialization without requiring a Redis daemon."""
    records = {}
    client = Mock()
    client.get.side_effect = records.get
    client.delete.side_effect = client.getdel.side_effect = lambda key: records.pop(
        key, None
    )
    client.set.side_effect = lambda key, value, ex: records.update({key: value})
    store = Conversations(client, InMemorySaver(), 30)
    monkeypatch.setattr(app.state, "profile", "open", raising=False)
    monkeypatch.setattr(app.state, "conversations", store, raising=False)
    return store
