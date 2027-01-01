"""Exercise the actual public graph and Chroma database without gateway traffic."""

from datetime import date
from unittest.mock import Mock
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
from langchain_core.messages import AIMessage

from backend import agent
from backend.main import app
from backend.planning import Viewer
from backend.retrieval import DocumentSearch, read_documents, read_public

GUEST = Viewer(today=date(2027, 1, 11))


@pytest.fixture
def client(monkeypatch):
    """Test chat without running the separate Redis startup probe."""
    monkeypatch.setattr("backend.main.resolve_viewer", lambda worker_id: GUEST)
    return TestClient(app)


@pytest.mark.parametrize(
    "auth", ["Bearer W001", "invalid", "Bearer ", "Basic test-tom"]
)
def test_bad_credentials(client, monkeypatch, auth):
    """Reject bad credentials before spending gateway credits."""
    call = Mock()
    monkeypatch.setattr("backend.main.answer_question", call)
    assert (
        client.post(
            "/chat", headers={"Authorization": auth}, json={"message": "Hi"}
        ).status_code
        == 401
    )
    call.assert_not_called()


@pytest.mark.parametrize(
    "extra",
    [
        {"role": "worker"},
        {"worker_id": "W003"},
        {"history": []},
        {"visibility": "internal"},
        {"message": "   "},
    ],
)
def test_untrusted_fields(client, extra):
    """Reject identity overrides, fabricated history and blank messages."""
    assert client.post("/chat", json={"message": "Hi", **extra}).status_code == 422


def test_chunks_and_cache(tmp_path):
    """Verify real cosine search, public filtering and content-based invalidation."""
    passages = read_public()
    assert len(passages) == 6
    assert len({p.id for p in passages}) == 6
    assert sum(p.topic == "vacancies" for p in passages) == 3
    assert any("| Payroll | Freelance |" in p.text for p in passages)
    encoder = Mock()
    encoder.embed_documents.side_effect = lambda texts: [
        [0.9, 0.1] if "Forklift driver" in text else [0.1, 0.9] for text in texts
    ]
    encoder.embed_query.return_value = [1.0, 0.0]
    index = DocumentSearch(encoder, "test", str(tmp_path))
    results = index.search("jobs", GUEST)
    assert results[0].id == "job-forklift-driver"
    assert sum(p.topic == "vacancies" for p in results) == 3
    passages = read_documents()
    collection = index._index(passages)
    encoder.embed_documents.assert_called_once()
    # Give a forbidden record the highest similarity to catch post-ranking filters.
    collection.update(
        ids=["job-forklift-driver"],
        embeddings=[[1.0, 0.0]],
        metadatas=[{"visibility": "internal"}],
    )
    assert "job-forklift-driver" not in [p.id for p in index.search("jobs", GUEST)]
    assert index._index(passages[:-1]).name != collection.name
    assert (
        DocumentSearch(encoder, "other", str(tmp_path))._index(passages).name
        != collection.name
    )


def test_public_graph(client, monkeypatch):
    """Inspect tool schemas and both model inputs through the real agent loop."""
    seen = []
    request = AIMessage(
        content="",
        tool_calls=[
            {"name": "search_documents", "args": {"query": "forklift"}, "id": "lookup"}
        ],
    )
    response = AIMessage(
        content='{"answer":"Certificate required.","sources":["job-forklift-driver"]}'
    )
    model = FakeMessagesListChatModel(responses=[request, response])

    def bind(self, tools, **kwargs):
        """Record the tools and messages that would be sent to the provider."""
        assert [tool.name for tool in tools] == ["search_documents"]
        assert set(tools[0].args) == {"query", "as_of_date"}
        return self.with_listeners(on_start=lambda run: seen.append(str(run.inputs)))

    monkeypatch.setattr(FakeMessagesListChatModel, "bind_tools", bind)
    monkeypatch.setenv("AI_GATEWAY_API_KEY", "offline-only")
    monkeypatch.setenv("MODEL_PROFILE", "open")
    monkeypatch.setattr(agent, "ChatOpenAI", Mock(return_value=model))
    monkeypatch.setattr(agent, "OpenAIEmbeddings", Mock())
    search = Mock()
    search.search.return_value = [
        p for p in read_public() if p.id == "job-forklift-driver"
    ]
    monkeypatch.setattr(agent, "DocumentSearch", Mock(return_value=search))
    agent.resources.cache_clear()
    try:
        for _ in range(2):
            old = str(uuid4())
            reply = client.post(
                "/chat",
                json={"message": "Forklift?", "conversation_id": old},
            )
            assert reply.status_code == 200
            assert reply.json()["conversation_id"] != old
            assert reply.json()["sources"] == ["job-forklift-driver"]
        assert len(seen) == 4
        assert "valid forklift certificate" in seen[-1]
        for forbidden in [
            "test-samira",
            "offline-only",
            "W001",
            "Samira",
            "leave-policy",
            "planning@",
        ]:
            assert forbidden not in str(seen)
    finally:
        agent.resources.cache_clear()


def test_fabricated_citation(monkeypatch):
    """Without a successful lookup even a plausible source ID is insufficient."""
    graph = Mock()
    graph.invoke.return_value = {
        "messages": [
            AIMessage(content='{"answer":"Free lunch","sources":["about-flexpunt"]}')
        ]
    }
    monkeypatch.setattr(agent, "build_agent", lambda viewer: graph)
    assert agent.answer_question("Benefits?", GUEST).answer == agent.FALLBACK


def test_gateway_failure(client, monkeypatch):
    """A provider failure should not return its error message or credentials."""
    monkeypatch.setattr(
        "backend.main.answer_question", Mock(side_effect=RuntimeError("secret"))
    )
    reply = client.post("/chat", json={"message": "Where are you?"})
    assert reply.status_code == 503
    assert "secret" not in reply.text
    assert "info@flexpunt.example" in reply.text
