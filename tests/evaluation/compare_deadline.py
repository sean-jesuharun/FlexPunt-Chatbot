"""Opt-in live comparison. Each invocation spends credits on one selected pair."""

import argparse
import json
from unittest.mock import patch

from backend import agent
from backend.auth import ACCOUNTS
from backend.config import PROFILES, gateway_connection, profile
from backend.planning import resolve_viewer
from tests.evaluation.evaluate import Trace, emit

QUESTION = "Kan ik mijn dienst van vrijdag 15 januari annuleren?"
# Freeze Phase 6 cases 6 and 7 so both models see identical earlier replies.
HISTORY = [
    {"role": "user", "content": "When am I working this week?"},
    {
        "role": "assistant",
        "content": (
            "This week (Mon 2027-01-11 – Sun 2027-01-17) you have two confirmed shifts, "
            "both as Order picker at Noorderlicht Logistiek, Groningen: Tuesday "
            "2027-01-12, 07:00–15:30, and Friday 2027-01-15, 15:00–23:00."
        ),
    },
    {"role": "user", "content": "En volgende week?"},
    {
        "role": "assistant",
        "content": (
            "Volgende week (ma 2027-01-18 – zo 2027-01-24) heb je één bevestigde dienst: "
            "dinsdag 2027-01-19, 07:00–15:30, als Order picker bij Noorderlicht "
            "Logistiek, Groningen."
        ),
    },
]


def run(profile: str, exact: bool):
    """Exercise the real agent and tools without changing the running API profile."""
    pair = PROFILES[profile]
    account = next(
        row for row in json.loads(ACCOUNTS.read_text()) if row["token"] == "test-samira"
    )
    viewer = resolve_viewer(account["worker_id"])
    clients = agent.model_clients(pair, gateway_connection())
    question = QUESTION
    if exact:
        # Ask for an observable calculation without supplying the expected result.
        question += " Wat is de exacte deadline en is die al verstreken?"
    emit(models=pair, today=str(viewer.today), question=question)
    with patch.object(agent, "resources", return_value=clients):
        for history in (HISTORY, []):
            trace = Trace()
            observed = agent.build_agent(viewer).with_config(callbacks=[trace])
            with patch.object(agent, "build_agent", return_value=observed):
                reply = agent.answer_question(question, viewer, history)
            emit(
                history=bool(history),
                **reply.model_dump(),
                calls=trace.calls,
                results=trace.results,
                finish=trace.finish_reasons,
                tokens=trace.tokens,
            )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--profile", choices=PROFILES, help="Override MODEL_PROFILE for this run"
    )
    parser.add_argument("--exact", action="store_true", help="Ask for the exact cutoff")
    args = parser.parse_args()
    run(args.profile or profile(), args.exact)
