"""Opt-in live comparison of historical leave policies, one model pair per run."""

import argparse
import json
from datetime import UTC, datetime
from unittest.mock import patch

from backend import agent
from backend.auth import ACCOUNTS
from backend.config import PROFILES, gateway_connection, profile
from backend.planning import resolve_viewer
from tests.evaluation.evaluate import Trace, emit

QUESTION = "How did the leave policy change between 2025 and 2027?"


def run(profile: str) -> None:
    """Start with empty history and let the agent choose its own search dates."""
    account = next(
        row for row in json.loads(ACCOUNTS.read_text()) if row["token"] == "test-samira"
    )
    viewer = resolve_viewer(account["worker_id"])
    pair = PROFILES[profile]
    clients = agent.model_clients(pair, gateway_connection())
    trace = Trace()
    # Scope the selected pair and trace to this process. Keep the API default intact.
    with patch.object(agent, "resources", return_value=clients):
        observed = agent.build_agent(viewer).with_config(callbacks=[trace])
        with patch.object(agent, "build_agent", return_value=observed):
            reply = agent.answer_question(QUESTION, viewer)
    emit(
        utc=datetime.now(UTC).isoformat(),
        models=pair,
        today=str(viewer.today),
        question=QUESTION,
        **reply.model_dump(),
        calls=trace.calls,
        results=trace.results,
        finish=trace.finish_reasons,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--profile", choices=PROFILES, help="Override MODEL_PROFILE for this run"
    )
    run(parser.parse_args().profile or profile())
