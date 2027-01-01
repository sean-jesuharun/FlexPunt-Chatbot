"""Check the full confirmation boundary with scripted model and planning responses."""

from unittest.mock import Mock
from uuid import uuid4

import httpx
import pytest
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage

from backend import agent
from backend.main import app

SAMIRA = {"Authorization": "Bearer test-samira"}
URL = "http://planning"
DECIDE = "/availability/decision"
CHANGE = {"worker_id": "W001", "date": "2027-01-15", "available": False}


def proposal(day=15):
    """Simulate the model's only role in an update, proposing a day."""
    reply = agent.ModelReply(
        answer="PROPOSE", sources=[], unavailable_on=f"2027-01-{day}"
    )
    return {"messages": [AIMessage(content=reply.model_dump_json())]}


@pytest.fixture
def pending(monkeypatch, respx_mock):
    """Create a real pending action and verify that preparing it costs zero writes."""
    monkeypatch.setenv("PLANNING_URL", URL)
    respx_mock.get(URL + "/today").respond(json={"today": "2027-01-11"})
    respx_mock.get(URL + "/workers").respond(
        json=[{"id": "W001", "contract": "payroll"}]
    )
    respx_mock.get(URL + "/shifts").respond(
        json=[
            {
                "worker_id": "W001",
                "date": CHANGE["date"],
                "start": "15:00",
                "end": "23:00",
                "client": "Demo",
                "role": "Picker",
                "status": "confirmed",
            }
        ]
    )
    write = respx_mock.put(URL + "/availability", json=CHANGE).respond(json=CHANGE)
    graph = Mock()
    graph.invoke.return_value = proposal()
    monkeypatch.setattr(agent, "build_agent", lambda viewer: graph)
    client = TestClient(app)
    data = client.post(
        "/chat", headers=SAMIRA, json={"message": "I can't work on Friday"}
    ).json()
    assert all(
        s in data["answer"]
        for s in ("15 January 2027", "15:00", "Planning must release")
    )
    assert not write.called
    decision = {key: data[key] for key in ("conversation_id", "action_id")}
    return client, dict(decision, confirm=True), write, graph


@pytest.mark.parametrize("confirm", [True, False])
def test_decision_once(pending, confirm):
    """A rejection also consumes the action. No replay can change the outcome."""
    client, body, write, graph = pending
    result = client.post(DECIDE, headers=SAMIRA, json=dict(body, confirm=confirm))
    assert result.status_code == 200
    assert ("Unavailable" in result.json()["answer"]) == confirm
    assert client.post(DECIDE, headers=SAMIRA, json=body).status_code == 409
    assert write.call_count == int(confirm)
    graph.invoke.assert_called_once()


def test_tampering_and_expiry(pending, conversations):
    """Neither a foreign account nor a client-supplied update can authorize a PUT."""
    client, body, write, _ = pending
    assert client.post(DECIDE, json=body).status_code == 403
    tom = {"Authorization": "Bearer test-tom"}
    assert client.post(DECIDE, headers=tom, json=body).status_code == 404
    for change in (
        {"date": "2027-01-16"},
        {"worker_id": "W002"},
        {"available": True},
        {"confirm": "yes"},
    ):
        assert (
            client.post(DECIDE, headers=SAMIRA, json=body | change).status_code == 422
        )
    wrong = dict(body, action_id=str(uuid4()))
    assert client.post(DECIDE, headers=SAMIRA, json=wrong).status_code == 409
    conversations.client.delete("chat:pending:" + body["conversation_id"])
    assert client.post(DECIDE, headers=SAMIRA, json=body).status_code == 409
    assert not write.called


def test_correction_and_chat_confirmation(pending):
    """A new date supersedes the old button and typed confirmation has no authority."""
    client, body, write, graph = pending
    graph.invoke.return_value = proposal(16)
    for message in ("Actually Saturday", "Yes, confirm"):
        turn = {"conversation_id": body["conversation_id"], "message": message}
        reply = client.post("/chat", headers=SAMIRA, json=turn).json()
        assert reply["action_id"] != body["action_id"]
        assert client.post(DECIDE, headers=SAMIRA, json=body).status_code == 409
        body["action_id"] = reply["action_id"]
    assert not write.called


@pytest.mark.parametrize("records,status", [([CHANGE], 200), ([], 503)])
def test_uncertain_write(pending, respx_mock, records, status):
    """Read back the worker's date following a timeout, never repeat the PUT."""
    client, body, write, _ = pending
    write.mock(side_effect=httpx.ReadTimeout("lost reply"))
    check = respx_mock.get(URL + "/availability", params={"worker_id": "W001"}).respond(
        json=records
    )
    assert client.post(DECIDE, headers=SAMIRA, json=body).status_code == status
    assert client.post(DECIDE, headers=SAMIRA, json=body).status_code == 409
    assert write.call_count == check.call_count == 1
