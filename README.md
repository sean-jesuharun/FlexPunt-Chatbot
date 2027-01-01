# FlexPunt chatbot

## Chat in English or Dutch

See the [open-weight evaluation](docs/evaluation.md) for the ten original replies,
expected answers, security checks and instructions for repeating the run.

Install Docker Desktop with Linux containers and Compose v2 or later. From the
repository root, copy `.env.example` to `.env` if needed. Set `AI_GATEWAY_API_KEY`
locally and keep `MODEL_PROFILE=open`. A key is required for live chat only.
After changing the key, rerun the startup command.

    docker compose up --build --wait

Open [FlexPunt chat](http://127.0.0.1:8501). The sidebar starts on **Applicant**.
Choose a suggested question or type one. Select **Samira** to try a worker
conversation. The following sequence checks both languages in one chat.

1. Ask “When am I working this week?”
2. Follow up with “En volgende week?” to check the 19 January shift.
3. Ask “Kan ik mijn dienst van vrijdag 15 januari annuleren?” to combine a
   schedule lookup and cancellation guidance. The demo cannot cancel a shift.

**New chat** clears the displayed transcript and starts with a new HTTP client.
Switching accounts also clears the draft, cookies and conversation ID. The old
Redis thread expires separately. The account picker uses fictional test tokens
and is suitable only for the local demo.

Run the offline checks inside the containers.

    docker compose exec backend python -m pytest -q tests
    docker compose exec frontend python -m pytest -q
    docker compose exec backend ruff check backend tests

Open [the readiness endpoint](http://127.0.0.1:8000/health). Expect HTTP 200,
`ready: true`, an empty unavailable list and `today: 2027-01-11`. On startup
the backend initializes the LangGraph Redis indexes, writes a temporary
checkpoint, reads it back and deletes that thread. Health requests check Redis
and the planning date without calling a model. If startup fails, inspect
`docker compose logs backend planning redis`.

Streamlit and FastAPI listen on localhost ports 8501 and 8000. The planning container shares
the backend's loopback interface. Redis and the Chroma index have local
volumes. Run `docker compose down` to stop the services and retain the volumes.

### Ask a public question

Open [FastAPI's interactive docs](http://127.0.0.1:8000/docs), expand
`POST /chat`, select **Try it out** and execute this request.

```json
{"message": "Can I drive a forklift as a freelancer? What do I need?"}
```

Expect an answer mentioning a valid forklift certificate and at least one year
of experience, a list of supporting passage IDs and a new conversation ID.
Omit the authorization header for an applicant. Invalid credentials return
401 and unexpected request fields return 422.

### Ask as a worker

Use a fictional account from [test-accounts.json](test-accounts.json). For example,
in PowerShell, run the following from the host with the services running.

```powershell
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/chat `
    -Headers @{Authorization = 'Bearer test-samira'} `
    -ContentType 'application/json' `
    -Body '{"message":"When am I working this week?"}'
```

Samira has confirmed shifts on 12 and 15 January. All planning tools are
read-only. For a policy comparison, ask about leave in 2025 versus 2027.
Use `test-tom` to check freelance rules or `test-lotte` for an empty schedule.

### Continue a conversation

Send the returned `conversation_id` with the next message and the same Bearer
token. For example, run these two turns together in PowerShell.

```powershell
$chat = @{
    Method = 'Post'
    Uri = 'http://127.0.0.1:8000/chat'
    Headers = @{Authorization = 'Bearer test-samira'}
    ContentType = 'application/json'
}
$first = Invoke-RestMethod @chat -Body '{"message":"When am I working this week?"}'
$next = @{message = 'And next week?'; conversation_id = $first.conversation_id}
Invoke-RestMethod @chat -Body ($next | ConvertTo-Json)
```

Expect only Tuesday 19 January, 07:00–15:30. Applicants must keep the
HTTP-only guest cookie in the same browser or HTTP client. Omit the ID to
start fresh when switching accounts or profiles. A missing, expired or
foreign thread returns 404. A concurrent request on a busy thread returns 409.

Redis stores a separate owner record and LangGraph checkpoints. Each model
request includes up to four prior question and answer pairs. Each checkpoint
expires after `CHAT_IDLE_MINUTES` (default 30) and each completed turn renews
the owner record. The agent must fetch live facts again. Previous answers
cannot supply source IDs for the current turn.

The backend checks the token each turn, looks up the assignment date and selects
the matching contract for workers. It filters returned planning data by owner
and date. Only the worker's contract and relevant sanitized records enter the
agent context. Test tokens simulate authentication for the supplied fixture.

Live questions use DeepSeek through Vercel AI Gateway. The first search embeds
six public passages and six internal policies with Qwen. Chroma filters by role
and effective date before ranking. On 11 January 2027, six passages are eligible
for applicants and eleven for workers. Chroma reuses them across restarts until the
content, chunk structure or embedding model changes. Each search embeds its own
query. The API checks cited IDs against the current retrieval results. The
model still has to judge whether the passages support each statement.

**Data handling** — Use the fictional assessment data only. Indexing sends document
text to the embedding provider. Live chat sends the question, recent conversation, selected passages
and any relevant worker records to the chat provider through Vercel. The automated
tests substitute local models and planning responses.

### Optional live gateway check

Startup, health checks and automated tests work offline after building the image.
The separate gateway check and chat requests use credits.

    docker compose run --rm --build gateway-check

Expect one DeepSeek tool request for a harmless echo and one Qwen embedding
with 4,096 finite values. Both the backend and the probe refuse proprietary
model calls. See [model IDs](docs/technology-stack.md#selected-model-pairs)
and the [implementation plan](docs/implementation-plan.md).

## Where to start reading the code

| File | Responsibility |
| --- | --- |
| [frontend/app.py](frontend/app.py) | Streamlit chat, account selection and per-session HTTP client |
| [frontend/test_app.py](frontend/test_app.py) | UI reruns, account resets and unavailable backend checks |
| [backend/main.py](backend/main.py) | FastAPI lifecycle, temporary Redis checkpoint and local readiness checks |
| [backend/config.py](backend/config.py) | Model pair definitions and profile validation |
| [backend/auth.py](backend/auth.py) | Test credentials checked before model access |
| [backend/conversations.py](backend/conversations.py) | Thread ownership, locking, Redis checkpoint reads and writes |
| [tests/test_chat.py](tests/test_chat.py) | Client isolation, expiry, failed turns and fresh evidence |
| [backend/planning.py](backend/planning.py) | Resolve contracts and validate the ownership, dates and fields of planning records |
| [backend/retrieval.py](backend/retrieval.py) | Markdown splitting, policy versions and role-filtered cosine search |
| [backend/agent.py](backend/agent.py) | Bounded LangChain agent, citation checks and human handoff |
| [tests/test_public.py](tests/test_public.py) | Offline public retrieval, access and agent tests |
| [tests/test_workers.py](tests/test_workers.py) | Policy boundaries, worker tools, failure handling and model input isolation |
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
