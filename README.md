# FlexPunt chatbot

## Phase 1 · Local services

This milestone brings up FastAPI, Redis and the supplied planning server. Chat and
document search come later. Install Docker Desktop with Linux containers and
Compose v2 or later. Run from the repository root.

    docker compose up --build --wait
    docker compose exec backend python -m pytest -q tests
    docker compose exec backend ruff check backend tests

Open [the readiness endpoint](http://127.0.0.1:8000/health). Expect HTTP 200,
`ready: true`, an empty unavailable list and `today: 2027-01-11`. On startup
the backend initializes the LangGraph Redis indexes, writes a temporary
checkpoint, reads it back and deletes that thread. Health requests check Redis
and the planning date without calling a model. If startup fails, inspect
`docker compose logs backend planning redis`.

Only the backend port is published, on localhost. The planning container shares
the backend's loopback interface. Redis and the future Chroma index have local
volumes. Run `docker compose down` to stop the services and retain the volumes.

### Optional live gateway check

The commands above work without a key. To test the open-weight pair, copy
`.env.example` to `.env` if it doesn't exist, set `AI_GATEWAY_API_KEY` locally
and leave `MODEL_PROFILE=open`. The separate check uses gateway credits.

    docker compose run --rm --build gateway-check

Expect one DeepSeek tool request for a harmless echo and one Qwen embedding
with 4,096 finite values. The check refuses the proprietary profile. Only
the check container receives the key. See [model IDs](docs/technology-stack.md#selected-model-pairs)
and the [implementation plan](docs/implementation-plan.md).

## Where to start reading the code

| File | Responsibility |
| --- | --- |
| [backend/main.py](backend/main.py) | FastAPI lifecycle, temporary Redis checkpoint and local readiness checks |
| [backend/config.py](backend/config.py) | Model pair definitions and profile validation |
| [backend/gateway_check.py](backend/gateway_check.py) | Explicit live verification of tool calling and embeddings |
| [tests/test_baseline.py](tests/test_baseline.py) | Offline tests for service failures, cleanup and model selection |
| [compose.yaml](compose.yaml) | Service boundaries, private networking and persistent storage |

Keep each module focused on one responsibility. Document each function's purpose
and explain decisions that a reader cannot infer from the code, especially around
access checks, model calls, costs and failure handling. When behavior changes,
update the relevant tests and comments together.

## Original starter pack

Everything in this pack is made up. FlexPunt does not exist.

**In this assignment, today is Monday 11 January 2027.** "This week" is 11 to 17 January.

## Contents

| Folder or file | What |
|---|---|
| `ASSIGNMENT.md` | The assignment. Start here |
| `documents/public` | Anyone may see these, also without logging in |
| `documents/internal` | Only for logged-in workers |
| `mock-api/api.py` | Planning system with workers, shifts and availability |
| `mock-api/data.json` | The data behind the API |
| `test-accounts.json` | Tokens that stand in for a logged-in worker |

## Starting the API

You only need Python 3.9 or higher, no packages:

    python mock-api/api.py

The API then runs on http://localhost:8099.

| Method | Path | What |
|---|---|---|
| GET | `/today` | The date in this assignment |
| GET | `/workers` | All workers, with their contract type |
| GET | `/shifts?worker_id=W001` | Shifts. Without `worker_id` you get everyone's |
| GET | `/availability?worker_id=W001` | Availability that workers passed on |
| PUT | `/availability` | Only needed for the bonus. Body: `{"worker_id": "W001", "date": "2027-01-15", "available": false}` |

**Note: the API does not check permissions.** Whoever calls it can see and change everything. That is simply
how FlexPunt's old planning system works. The access control has to live in your code.

Changes stay in memory. Restart the API to start over.

## Simulating a login

You don't need to build a login screen. Send a token from `test-accounts.json` along with a chat message.
No token means: applicant.
