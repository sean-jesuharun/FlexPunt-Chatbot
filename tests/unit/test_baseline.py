"""Offline checks for startup, dependency failures and gateway spending limits."""

from unittest.mock import Mock

import httpx
import pytest
from fastapi.testclient import TestClient
from redis.exceptions import ConnectionError

from backend import agent
from backend.main import app, verify_checkpoint
from scripts.gateway_check import check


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


def test_unknown_profile(monkeypatch):
    """Typos fail before either client can make a request."""
    monkeypatch.setenv("MODEL_PROFILE", "unknown")
    with pytest.raises(ValueError, match="Unknown MODEL_PROFILE"):
        agent.resources()
    with pytest.raises(SystemExit, match="Unknown MODEL_PROFILE"):
        check()


@pytest.mark.parametrize(
    "name, chat_id, encoder_id, size",
    [
        (
            "open",
            "deepseek/deepseek-v4.1-flash-1214",
            "alibaba/qwen3-embedding-8b",
            4096,
        ),
        ("proprietary", "openai/gpt-5.2", "voyage/voyage-4-large", 1024),
    ],
)
def test_gateway_pair(monkeypatch, name, chat_id, encoder_id, size):
    """Check the exact model IDs and reject embeddings of the wrong size."""
    chat = Mock()
    embeddings = Mock()
    monkeypatch.setenv("MODEL_PROFILE", name)
    monkeypatch.setenv("AI_GATEWAY_API_KEY", "test")
    monkeypatch.setattr("scripts.gateway_check.ChatOpenAI", chat)
    monkeypatch.setattr("scripts.gateway_check.OpenAIEmbeddings", embeddings)
    chat.return_value.bind_tools.return_value.invoke.return_value.tool_calls = [
        {"name": "echo", "args": {"value": "ready"}}
    ]
    embeddings.return_value.embed_query.return_value = [0.1] * size
    check()
    assert chat.call_args.kwargs["model"] == chat_id
    assert embeddings.call_args.kwargs["model"] == encoder_id
    embeddings.return_value.embed_query.return_value = [0.1]
    with pytest.raises(SystemExit, match="Unexpected embedding"):
        check()


# Exercise the real client constructors offline and check which encoder
# the retrieval layer receives when moving between profiles.
def test_agent_switches_both_clients(monkeypatch, tmp_path):
    """Start with no setting, switch pairs and return to the default."""
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("MODEL_PROFILE", raising=False)
    monkeypatch.setenv("AI_GATEWAY_API_KEY", "offline-only")
    agent._cached_clients.cache_clear()
    try:
        chat, search = agent.resources()
        assert chat.model_name == "deepseek/deepseek-v4.1-flash-1214"
        assert search.model == search.encoder.model == "alibaba/qwen3-embedding-8b"
        assert agent.resources()[0] is chat

        monkeypatch.setenv("MODEL_PROFILE", "proprietary")
        priority, other = agent.resources()
        assert priority.model_name == "openai/gpt-5.2"
        assert other.model == other.encoder.model == "voyage/voyage-4-large"
        assert other is not search

        monkeypatch.setenv("MODEL_PROFILE", "open")
        restored, original = agent.resources()
        assert restored.model_name == chat.model_name
        assert original.model == search.model
    finally:
        agent._cached_clients.cache_clear()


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
