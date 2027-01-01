"""Run real Streamlit interactions with a local HTTP stub and no model costs."""

from pathlib import Path

import httpx
from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).resolve().parents[3] / "src" / "frontend" / "app.py")


def test_preview_buttons(monkeypatch):
    """Reruns and account switches must not trigger a decision or preserve buttons."""
    calls = []

    def respond(client, url, **kwargs):
        """Return an opaque action ID without exposing worker data."""
        calls.append((url, kwargs["json"]))
        return httpx.Response(
            200,
            request=httpx.Request("POST", "http://stub" + url),
            json={
                "answer": "Preview",
                "sources": [],
                "conversation_id": "thread",
                "action_id": "one",
            },
        )

    monkeypatch.setattr(httpx.Client, "post", respond)
    ui = AppTest.from_file(APP).run()
    ui.selectbox[0].select("Samira").run()
    for label in ("Cancel", "Confirm"):
        ui.chat_input[0].set_value("I can't work on Friday").run()
        ui.run()
        next(b for b in ui.button if b.label == label).click().run()
        ui.run()
        assert calls[-1] == (
            "/availability/decision",
            {
                "conversation_id": "thread",
                "action_id": "one",
                "confirm": label == "Confirm",
            },
        )
        assert not ui.session_state["action"]
    ui.chat_input[0].set_value("I can't work on Friday").run()
    ui.selectbox[0].select("Tom").run()
    assert not ui.session_state["action"] and len(calls) == 5
    assert not ui.exception


def test_account_switch_and_reruns(monkeypatch):
    """Check one POST per submission and discard credentials across accounts."""
    calls = []

    def respond(client, url, **kwargs):
        """Record only the UI's outgoing request and simulate a chat response."""
        calls.append((url, kwargs))
        return httpx.Response(
            200,
            request=httpx.Request("POST", "http://stub/chat"),
            json={
                "answer": "Private reply",
                "sources": ["shifts"],
                "conversation_id": "first",
            },
        )

    monkeypatch.setattr(httpx.Client, "post", respond)
    ui = AppTest.from_file(APP).run()
    ui.selectbox[0].select("Samira").run()
    ui.chat_input[0].set_value("My schedule?").run()
    ui.run()
    assert not ui.exception
    assert calls == [
        (
            "/chat",
            {
                "json": {"message": "My schedule?"},
                "headers": {"Authorization": "Bearer test-samira"},
            },
        )
    ]
    assert len(ui.chat_message) == 2
    ui.chat_input[0].set_value("En volgende week?").run()
    assert len(calls) == 2
    assert calls[-1][1]["json"]["conversation_id"] == "first"
    previous = ui.session_state["client"]
    previous.cookies.set("flexpunt_guest", "old")
    ui.selectbox[0].select("Applicant").run()
    assert previous.is_closed
    assert not ui.session_state["client"].cookies
    assert not ui.chat_message and ui.session_state["thread"] is None
    next(
        button for button in ui.button if button.label == "How do I apply?"
    ).click().run()
    assert len(calls) == 3
    assert calls[-1][1] == {"headers": {}, "json": {"message": "How do I apply?"}}
    next(button for button in ui.button if button.label == "New chat").click().run()
    assert not ui.chat_message and ui.session_state["thread"] is None
    assert not ui.exception


def test_unreachable_backend(monkeypatch):
    """Network failures should produce a useful message without leaking details."""

    def offline(*args, **kwargs):
        """Simulate a failed connection with sensitive diagnostic text."""
        raise httpx.ConnectError("private")

    monkeypatch.setattr(httpx.Client, "post", offline)
    ui = AppTest.from_file(APP).run()
    ui.chat_input[0].set_value("Hello").run()
    assert "backend" in ui.error[0].value
    assert "private" not in ui.error[0].value
    assert not ui.exception
