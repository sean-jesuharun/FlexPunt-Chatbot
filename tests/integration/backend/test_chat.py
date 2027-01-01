"""Exercise conversation boundaries through independent FastAPI clients."""

from datetime import date
from unittest.mock import Mock
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage
from langgraph.errors import GraphRecursionError
from redis.exceptions import ConnectionError

from backend import agent
from backend.conversations import MAX_MESSAGES
from backend.main import app
from backend.planning import Viewer

SAMIRA = {"Authorization": "Bearer test-samira"}
TOM = {"Authorization": "Bearer test-tom"}


def test_bounded_history_and_failed_turn(conversations):
    """Only the latest four completed exchanges survive a failed request."""
    thread = None
    for index in range(6):
        with conversations.turn(thread, "owner") as (thread, history):
            history.extend(
                [
                    {"role": "user", "content": str(index)},
                    {"role": "assistant", "content": "Answer"},
                ]
            )
    with (
        pytest.raises(TimeoutError),
        conversations.turn(thread, "owner") as (_, history),
    ):
        history.append({"role": "user", "content": "unfinished"})
        raise TimeoutError
    with conversations.turn(thread, "owner") as (_, history):
        assert len(history) == MAX_MESSAGES
        assert [msg["content"] for msg in history[::2]] == ["2", "3", "4", "5"]


@pytest.fixture
def answer(monkeypatch):
    """Record prior messages at the model boundary without making paid calls."""
    monkeypatch.setattr(
        "backend.main.resolve_viewer",
        lambda worker: Viewer(
            today=date(2027, 1, 11),
            worker_id=worker,
            contract="payroll" if worker else None,
        ),
    )
    reply = Mock(return_value=agent.Answer(answer="Verified reply", sources=[]))
    monkeypatch.setattr("backend.main.answer_question", reply)
    return reply


def test_worker_owner_before_history(answer, conversations, monkeypatch):
    """Unknown IDs, account changes and profile changes reveal no thread details."""
    client = TestClient(app)
    first = client.post("/chat", headers=SAMIRA, json={"message": "My shifts?"}).json()
    turn = {"message": "And next week?", "conversation_id": first["conversation_id"]}
    load = Mock(wraps=conversations.saver.get)
    monkeypatch.setattr(conversations.saver, "get", load)
    denied = [
        client.post("/chat", headers=TOM, json=turn),
        client.post("/chat", json=turn),
        client.post(
            "/chat", headers=SAMIRA, json={**turn, "conversation_id": str(uuid4())}
        ),
    ]
    # The conversations fixture resets the test profile after this case.
    app.state.profile = "different"
    denied.append(client.post("/chat", headers=SAMIRA, json=turn))
    assert all(r.status_code == 404 and r.json() == denied[0].json() for r in denied)
    load.assert_not_called()
    answer.assert_called_once()


def test_guest_cookie_isolation(answer, conversations):
    """Knowing another applicant's thread UUID must never be enough."""
    first, second = TestClient(app), TestClient(app)
    start = first.post("/chat", json={"message": "Vacancies?"})
    assert "httponly" in start.headers["set-cookie"].lower()
    turn = {
        "message": "And tomorrow?",
        "conversation_id": start.json()["conversation_id"],
    }
    assert second.post("/chat", json=turn).status_code == 404
    second.post("/chat", json={"message": "Hello"})
    assert second.post("/chat", json=turn).status_code == 404
    reply = first.post("/chat", json=turn)
    assert reply.json()["conversation_id"] == turn["conversation_id"]
    assert answer.call_args.args[2][0]["content"] == "Vacancies?"
    assert conversations.client.set.call_args.kwargs["ex"] == 1800
    conversations.client.get.side_effect = lambda key: None
    assert first.post("/chat", json=turn).status_code == 404


def test_busy_and_unavailable(answer, conversations):
    """An overlapping turn or broken Redis connection must not create a new chat."""
    client = TestClient(app)
    first = client.post("/chat", headers=SAMIRA, json={"message": "Hi"}).json()
    turn = {"message": "Next week?", "conversation_id": first["conversation_id"]}
    conversations.client.lock.return_value.acquire.return_value = False
    assert client.post("/chat", headers=SAMIRA, json=turn).status_code == 409
    conversations.client.get.side_effect = ConnectionError("private")
    error = client.post("/chat", headers=SAMIRA, json=turn)
    assert error.status_code == 503
    assert "private" not in error.text and "planning@" in error.text
    answer.assert_called_once()


def test_current_evidence_only(monkeypatch, answer):
    """A previous shift answer cannot authorize a new answer without a fresh lookup."""
    client = TestClient(app)
    first = client.post("/chat", headers=SAMIRA, json={"message": "My shifts?"}).json()
    graph = Mock()
    graph.invoke.return_value = {
        "messages": [AIMessage(content='{"answer":"Same","sources":["shifts"]}')]
    }
    monkeypatch.setattr(agent, "build_agent", lambda viewer: graph)
    monkeypatch.setattr("backend.main.answer_question", agent.answer_question)
    turn = {"message": "And next week?", "conversation_id": first["conversation_id"]}
    result = client.post("/chat", headers=SAMIRA, json=turn)
    messages = graph.invoke.call_args.args[0]["messages"]
    assert [m["content"] for m in messages] == [
        "My shifts?",
        "Verified reply",
        "And next week?",
    ]
    assert "test-samira" not in str(messages)
    assert result.json()["answer"] == agent.WORKER_FALLBACK
    graph.invoke.side_effect = GraphRecursionError()
    assert (
        client.post("/chat", headers=SAMIRA, json=turn).json()["answer"]
        == agent.WORKER_FALLBACK
    )
