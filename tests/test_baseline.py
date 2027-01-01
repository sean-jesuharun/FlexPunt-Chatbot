"""Offline checks for startup, dependency failures and gateway spending limits."""

from unittest.mock import Mock

import httpx
import pytest
from fastapi.testclient import TestClient
from redis.exceptions import ConnectionError

from backend.gateway_check import check
from backend.main import app, verify_checkpoint


def test_probe_cleanup_on_mismatch(monkeypatch):
    """A failed round trip must clean up its own thread before stopping startup."""
    saver = Mock()
    saver.get.return_value = None
    monkeypatch.setattr("backend.main.RedisSaver", Mock(return_value=saver))
    with pytest.raises(RuntimeError, match="checkpoint mismatch"):
        verify_checkpoint(Mock())
    thread = saver.put.call_args.args[0]["configurable"]["thread_id"]
    saver.delete_thread.assert_called_once_with(thread)


def test_missing_key(monkeypatch):
    """Give an actionable error before attempting a gateway connection."""
    monkeypatch.setenv("MODEL_PROFILE", "open")
    monkeypatch.delenv("AI_GATEWAY_API_KEY", raising=False)
    with pytest.raises(SystemExit, match="AI_GATEWAY_API_KEY"):
        check()


def test_live_check_rejects_other_profiles(monkeypatch):
    """A profile change must never opt the smoke test into proprietary calls."""
    monkeypatch.setenv("MODEL_PROFILE", "proprietary")
    with pytest.raises(SystemExit, match="restricted"):
        check()


def test_open_pair(monkeypatch):
    """Check the exact model IDs and reject embeddings of the wrong size."""
    chat = Mock()
    embeddings = Mock()
    monkeypatch.setenv("MODEL_PROFILE", "open")
    monkeypatch.setenv("AI_GATEWAY_API_KEY", "test")
    monkeypatch.setattr("backend.gateway_check.ChatOpenAI", chat)
    monkeypatch.setattr("backend.gateway_check.OpenAIEmbeddings", embeddings)
    chat.return_value.bind_tools.return_value.invoke.return_value.tool_calls = [
        {"name": "echo", "args": {"value": "ready"}}
    ]
    embeddings.return_value.embed_query.return_value = [0.1] * 4096
    check()
    assert chat.call_args.kwargs["model"] == "deepseek/deepseek-v4.1-flash-1214"
    assert embeddings.call_args.kwargs["model"] == "alibaba/qwen3-embedding-8b"
    embeddings.return_value.embed_query.return_value = [0.1]
    with pytest.raises(SystemExit, match="Unexpected embedding"):
        check()


@pytest.fixture
def client(monkeypatch):
    """Run FastAPI's real startup flow with Redis replaced by an offline stub."""
    monkeypatch.setenv("PLANNING_URL", "http://planning")
    monkeypatch.setenv("MODEL_PROFILE", "open")
    monkeypatch.setenv("REDIS_URL", "redis://redis")
    monkeypatch.setattr("backend.main.Redis.from_url", Mock(return_value=Mock()))
    monkeypatch.setattr("backend.main.verify_checkpoint", Mock())
    with TestClient(app) as session:
        yield session


def test_health(client, respx_mock):
    """Return the date supplied by the planning API and the active profile."""
    respx_mock.get("http://planning/today").respond(json={"today": "2027-01-11"})
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["today"] == "2027-01-11"
    assert response.json()["profile"] == "open"


def test_unavailable(client, respx_mock):
    """Name both failed services without exposing exception details to callers."""
    app.state.redis.ping.side_effect = ConnectionError("secret")
    respx_mock.get("http://planning/today").mock(
        side_effect=httpx.ReadTimeout("secret")
    )
    response = client.get("/health")
    assert response.status_code == 503
    assert response.json()["unavailable"] == ["redis", "planning"]
    assert "secret" not in response.text
