"""Worker access tests with real tools, synthetic planning responses and no credits."""

from datetime import date
from unittest.mock import Mock

import httpx
import pytest
from fastapi.testclient import TestClient
from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
from langchain_core.messages import AIMessage
from pydantic import ValidationError

from backend import agent
from backend.main import app
from backend.planning import DateRange, Viewer, own_records, resolve_viewer
from backend.retrieval import DocumentSearch, eligible, read_documents

TODAY = date(2027, 1, 11)
GUEST = Viewer(today=TODAY)
WORKER = Viewer(today=TODAY, worker_id="W001", contract="payroll")
PERIOD = DateRange(start=TODAY, end=date(2027, 1, 17))
API = "http://planning"


@pytest.fixture(autouse=True)
def planning_url(monkeypatch):
    """Direct planning calls to the mocked service regardless of local settings."""
    monkeypatch.setenv("PLANNING_URL", API)


def test_policy_boundaries(tmp_path):
    """Verify Chroma applies both restrictions before ranking even historical requests."""
    encoder = Mock()
    passages = read_documents()
    assert len(passages) == 12
    encoder.embed_documents.return_value = [
        [1.0, 0.0] if p.topic == "leave-policy" else [0.0, 1.0] for p in passages
    ]
    encoder.embed_query.return_value = [1.0, 0.0]
    index = DocumentSearch(encoder, "offline", str(tmp_path))
    collection = index._index(passages)
    for viewer, count in [(GUEST, 6), (WORKER, 11)]:
        assert len(collection.get(where=eligible(viewer, TODAY))["ids"]) == count
    for viewer, day, expected in [
        (GUEST, date(2025, 1, 1), []),
        (WORKER, date(2024, 12, 31), []),
        (WORKER, date(2026, 12, 31), ["leave-policy-2025"]),
        (WORKER, date(2027, 1, 1), ["leave-policy-2027"]),
        (WORKER, None, ["leave-policy-2027"]),
    ]:
        found = index.search("leave", viewer, day)
        assert [p.id for p in found if p.topic == "leave-policy"] == expected


def test_invalid_inventory(tmp_path):
    """Unknown access categories and unparseable policy dates must fail closed."""
    (tmp_path / "public").mkdir()
    (tmp_path / "public/job.md").write_text("# Job")
    (tmp_path / "internal").mkdir()
    (tmp_path / "internal/bad.md").write_text("# Policy\n\nEffective date: yesterday")
    with pytest.raises(ValueError):
        read_documents(tmp_path)
    (tmp_path / "unclassified.md").write_text("# Unknown")
    with pytest.raises(ValueError, match="Unrecognized"):
        read_documents(tmp_path)


def test_guest_and_unknown_worker(respx_mock):
    """Only the assignment clock is needed for guests. Missing workers get no tools."""
    respx_mock.get(API + "/today").respond(json={"today": str(TODAY)})
    assert resolve_viewer(None) == GUEST
    assert [t.name for t in agent.authorized_tools(GUEST, Mock())] == [
        "search_documents"
    ]
    for resource in ["shifts", "availability"]:
        with pytest.raises(PermissionError):
            own_records(GUEST, resource, PERIOD)
    respx_mock.get(API + "/workers").respond(json=[])
    with pytest.raises(ValueError):
        resolve_viewer("W001")


def test_date_and_owner_overrides():
    """Reject reversed dates and any model-supplied worker identity."""
    for tool in agent.authorized_tools(WORKER, Mock())[1:]:
        with pytest.raises(ValidationError):
            tool.invoke({"start": "2027-01-17", "end": "2027-01-11"})
        with pytest.raises(ValidationError):
            tool.invoke({**PERIOD.model_dump(), "worker_id": "W003"})


def test_availability_and_failures(respx_mock):
    """A false declaration, no record and a failed lookup are three distinct cases."""
    route = respx_mock.get(API + "/availability", params={"worker_id": "W001"})
    route.respond(
        json=[
            {"worker_id": "W001", "date": "2027-01-17", "available": False},
            {"worker_id": "W002", "date": "2027-01-17", "available": True},
        ]
    )
    assert own_records(WORKER, "availability", PERIOD) == [
        {"date": "2027-01-17", "available": False}
    ]
    route.respond(json=[])
    assert own_records(WORKER, "availability", PERIOD) == []
    route.respond(json=[{"worker_id": "W001"}])
    with pytest.raises(ValidationError):
        own_records(WORKER, "availability", PERIOD)
    route.mock(side_effect=httpx.ReadTimeout("timeout"))
    with pytest.raises(httpx.ReadTimeout):
        own_records(WORKER, "availability", PERIOD)


@pytest.mark.parametrize("combined", [False, True])
def test_worker_model_input(monkeypatch, respx_mock, tmp_path, combined):
    """Inspect the agent's prompt and tool output when planning returns extra rows."""
    respx_mock.get(API + "/today").respond(json={"today": str(TODAY)})
    respx_mock.get(API + "/workers").respond(
        json=[
            {"id": "W001", "contract": "payroll", "name": "Samira"},
            {"id": "W002", "contract": "freelance", "name": "Tom"},
        ]
    )
    shift = {
        "worker_id": "W001",
        "date": "2027-01-11",
        "start": "08:00",
        "end": "12:00",
        "client": "Own client",
        "role": "Picker",
        "status": "confirmed",
    }
    respx_mock.get(API + "/shifts", params={"worker_id": "W001"}).respond(
        json=[
            shift,
            dict(shift, worker_id="W002", client="Private client"),
            dict(shift, date="2027-01-18", client="Next week"),
        ]
    )
    seen = []

    def bind(self, tools, **kwargs):
        """Capture both calls without sending any of the test data to a provider."""
        # The model sees tool descriptions before retrieval. They must not give
        # away the policy or prescribe a cancellation workflow.
        for tool in tools:
            assert "48" not in tool.description
            assert "cancel" not in tool.description.lower()
        assert {t.name for t in tools} == {
            "search_documents",
            "get_my_shifts",
            "get_my_availability",
        }
        return self.with_listeners(on_start=lambda run: seen.append(str(run.inputs)))

    monkeypatch.setattr(FakeMessagesListChatModel, "bind_tools", bind)
    calls = [
        {"name": "get_my_shifts", "args": PERIOD.model_dump(mode="json"), "id": "read"}
    ]
    sources = ["shifts"]
    if combined:
        calls.append(
            {"name": "search_documents", "args": {"query": "cancel"}, "id": "policy"}
        )
        sources.append("availability")
    # Script only the LLM and embeddings. The tool calls, filters and Chroma query run normally.
    model = FakeMessagesListChatModel(
        responses=[
            AIMessage(content="", tool_calls=calls),
            AIMessage(
                content=agent.Answer(
                    answer="Test reply", sources=sources
                ).model_dump_json()
            ),
        ]
    )
    encoder = Mock()
    encoder.embed_documents.side_effect = lambda texts: [
        [1.0, 0.0] if "cancelling shifts" in text else [0.0, 1.0] for text in texts
    ]
    encoder.embed_query.return_value = [1.0, 0.0]
    search = DocumentSearch(encoder, "offline", str(tmp_path))
    monkeypatch.setattr(agent, "resources", lambda: (model, search))
    response = TestClient(app).post(
        "/chat",
        headers={"Authorization": "Bearer test-samira"},
        json={"message": "Can I cancel my shift?" if combined else "My shifts?"},
    )
    # A cited model answer must survive even when both cancellation sources are present.
    assert response.json()["answer"] == "Test reply"
    assert response.json()["sources"] == sources
    # Inspect policy wording, since the trace also contains random message UUIDs.
    assert "48-hour" not in seen[0] and "48 hours" not in seen[0]
    assert ("48 hours" in seen[-1]) == combined
    assert "payroll" in seen[0] and "Own client" in seen[-1]
    for private in [
        "test-samira",
        "W001",
        "W002",
        "Samira",
        "Private client",
        "Next week",
        "Tom Visser",
    ]:
        assert private not in str(seen)


def test_policy_only(monkeypatch, tmp_path):
    """A policy comparison should read both versions without any planning tool."""
    seen = []

    def bind(self, tools, **kwargs):
        """Capture the actual passages supplied to the scripted model."""
        return self.with_listeners(on_start=lambda run: seen.append(str(run.inputs)))

    monkeypatch.setattr(FakeMessagesListChatModel, "bind_tools", bind)
    model = FakeMessagesListChatModel(
        responses=[
            AIMessage(
                content="",
                tool_calls=[
                    {
                        "name": "search_documents",
                        "args": {"query": "leave", "as_of_date": "2025-05-01"},
                        "id": "old",
                    },
                    {
                        "name": "search_documents",
                        "args": {"query": "leave"},
                        "id": "current",
                    },
                ],
            ),
            AIMessage(
                content='{"answer":"Test comparison","sources":["leave-policy-2025","leave-policy-2027"]}'
            ),
        ]
    )
    encoder = Mock()
    encoder.embed_documents.side_effect = lambda texts: [
        [1.0, 0.0] if "Leave policy" in text else [0.0, 1.0] for text in texts
    ]
    encoder.embed_query.return_value = [1.0, 0.0]
    search = DocumentSearch(encoder, "offline", str(tmp_path))
    monkeypatch.setattr(agent, "resources", lambda: (model, search))
    reply = agent.answer_question("Compare leave in 2025 and now", WORKER)
    assert reply.sources == ["leave-policy-2025", "leave-policy-2027"]
    assert "2 weeks" in seen[-1] and "4 weeks" in seen[-1]
