"""Streamlit chat client for the FlexPunt demo."""

import json
import os
from pathlib import Path

import httpx
import streamlit as st

st.set_page_config(page_title="FlexPunt · Chat", page_icon=":material/forum:")
state = st.session_state


# Build the demo selector from the test accounts. Show readable names
# and keep the corresponding tokens in Streamlit for backend requests.
def account_options() -> dict[str, str]:
    """Expose friendly fixture names in the selector and keep tokens server-side."""
    path = Path(__file__).resolve().parents[2] / "test-accounts.json"
    accounts = json.loads(path.read_text(encoding="utf-8"))
    return {
        "Applicant": "",
        **{
            item["token"].removeprefix("test-").title(): item["token"]
            for item in accounts
        },
    }


# Start a clean session when the user changes accounts or opens a new
# chat. Replace the HTTP client and clear pending actions so the next
# user cannot inherit cookies or approve an earlier request.
def reset_chat() -> None:
    """Discard the previous account's transcript, cookies, draft and thread together."""
    if "client" in state:
        state.client.close()
    # A global client would share anonymous cookies across browser sessions.
    state.client = httpx.Client(
        base_url=os.getenv("BACKEND_URL", "http://127.0.0.1:8000"),
        timeout=httpx.Timeout(150, connect=5),
        trust_env=False,
    )
    state.thread = None
    state.action = None
    state.messages = []
    state.generation = state.get("generation", 0) + 1


# Send the new message with the current conversation ID so the backend
# can resolve follow-ups. Keep the reply, sources and any pending
# decision for the next screen refresh.
def submit(message: str, token: str) -> None:
    """Send one turn, preserving the backend-issued ID only for this conversation."""
    state.action = None
    payload = {"message": message}
    if state.thread:
        payload["conversation_id"] = state.thread
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    try:
        response = state.client.post("/chat", json=payload, headers=headers)
        response.raise_for_status()
        result = response.json()
    except httpx.HTTPStatusError as exc:
        errors = {
            401: "Account unavailable. Select another test account.",
            404: "This conversation has expired. Start a new chat.",
            409: "A reply is already in progress. Please wait.",
            422: "Please enter a question of up to 2,000 characters.",
        }
        st.error(
            errors.get(
                exc.response.status_code, "Chat is unavailable. Please try again later."
            )
        )
        return
    except (httpx.RequestError, ValueError):
        st.error("Couldn't reach FlexPunt. Check the backend service and try again.")
        return
    state.thread = result["conversation_id"]
    state.action = result.get("action_id")
    state.messages.append(("assistant", result["answer"], result["sources"]))
    st.rerun()


# Send the worker's choice for the displayed proposal and remove its
# buttons immediately. If the outcome is uncertain, direct the worker
# to planning instead of automatically submitting the change again.
def decide(token: str, confirm: bool) -> None:
    """Send one button decision without accepting an editable date or worker ID."""
    payload = {
        "conversation_id": state.thread,
        "action_id": state.action,
        "confirm": confirm,
    }
    # Never replay a decision after a timeout or a Streamlit rerun.
    state.action = None
    try:
        response = state.client.post(
            "/availability/decision",
            json=payload,
            headers={"Authorization": f"Bearer {token}"},
        )
        response.raise_for_status()
        result = response.json()
        state.messages.append(("assistant", result["answer"], result["sources"]))
    except httpx.HTTPStatusError as exc:
        text = (
            "Proposal unavailable. Please ask again."
            if exc.response.status_code in (404, 409)
            else "Could not verify the decision. Check availability with planning."
        )
        state.messages.append(("assistant", text, []))
    except (httpx.RequestError, ValueError):
        state.messages.append(
            ("assistant", "Check availability with planning before retrying.", [])
        )
    st.rerun()


# Display the current account's conversation and route new messages
# or button clicks to the backend. Show confirmation controls only
# when a worker has a pending availability change.
def main() -> None:
    """Render saved turns without repeating their HTTP calls on widget reruns."""
    if "client" not in state:
        reset_chat()
    accounts = account_options()
    with st.sidebar:
        st.subheader("FlexPunt")
        account = st.selectbox("Demo account", list(accounts), on_change=reset_chat)
        st.button(
            "New chat",
            icon=":material/add_comment:",
            on_click=reset_chat,
            width="stretch",
        )
        st.caption("Switching accounts starts a new conversation.")
        st.divider()
        st.caption("Fictional staffing demo · Groningen")
        st.caption("Please use test data only. Never send a copy of your ID.")

    token = accounts[account]
    st.title("FlexPunt chat")
    st.caption(f"{account}  ·  English / Nederlands")
    message = None
    if not state.messages:
        st.subheader("How can I help?")
        prompts = (
            [
                "When am I working this week?",
                "Hoe vraag ik verlof aan?",
                "Can I cancel my Friday shift?",
                "I can't work on Friday.",
            ]
            if token
            else [
                "Which jobs are open?",
                "Kan ik als freelancer werken?",
                "How do I apply?",
            ]
        )
        for question in prompts:
            if st.button(question, icon=":material/arrow_forward:", width="stretch"):
                message = question
                break
    for role, text, sources in state.messages:
        with st.chat_message(role):
            # Plain text prevents a chat message from loading remote Markdown images.
            st.text(text)
            if sources:
                st.caption(
                    "Sources · "
                    + " · ".join(s.replace("-", " ").capitalize() for s in sources)
                )

    # A chat input is a one-run event. Never resubmit the last stored message.
    typed = st.chat_input(
        "Ask a question · Stel een vraag",
        max_chars=2000,
        key=f"chat-{state.generation}",
    )
    message = (typed or message or "").strip()
    if message:
        state.messages.append(("user", message, []))
        st.chat_message("user").text(message)
        with st.spinner("Checking FlexPunt…"):
            submit(message, token)
        return
    if token and state.action:
        # Bind widget identity to this preview so an old click cannot approve a new date.
        with st.container(horizontal=True):
            if st.button("Confirm", key=f"confirm-{state.action}", type="primary"):
                decide(token, True)
            if st.button("Cancel", key=f"cancel-{state.action}"):
                decide(token, False)
        st.caption("Expires in 5 minutes. Sending a new message replaces this request.")


main()
