# FlexPunt chatbot

Ask about jobs as an applicant or select a fictional worker account to check shifts, read policies and update availability. The demo supports English and Dutch. Its clock is fixed at **Monday 11 January 2027**.

**[Evaluation and engineering decisions](deliverables/flexpunt-evaluation.html)** — Open the HTML file in a browser after cloning, or download it from GitHub. Select any question to compare both replies. The report works offline.

## Local quick start

The setup target is 10 minutes with Python, Redis and a gateway key ready. On Windows, run the commands in [Ubuntu 24.04 on WSL](https://learn.microsoft.com/windows/wsl/install).

If you already have the project, open the folder containing `test-accounts.json`. Otherwise, clone the repository with Git.

```sh
git clone --branch dev https://github.com/sean-jesuharun/FlexPunt-Chatbot.git
cd FlexPunt-Chatbot
```

### What you need

- **Python 3.12** with pip and venv. On Ubuntu 24.04 run `sudo apt update && sudo apt install python3.12-venv`. On macOS run `brew install python@3.12`.
- **Redis 8** with Search and JSON enabled for conversation history. See step 1.
- **One [Vercel AI Gateway key](https://vercel.com/docs/ai-gateway/authentication-and-byok/api-keys)** with available credits and access to DeepSeek and Qwen. No separate provider keys are needed.

The web app, backend, planning API, Redis and Chroma run locally. Live chat needs internet access. The gateway receives document text for embeddings and relevant chat context for answers, including selected worker records. Use only the fictional data provided.

### 1. Start Redis

Choose the instructions for your operating system.

- On **Ubuntu or WSL**, follow the [official Redis APT instructions](https://redis.io/docs/latest/operate/oss_and_stack/install/install-stack/apt/) to install the full server, then run `sudo service redis-server start`.
- On **macOS** with [Homebrew](https://redis.io/docs/latest/operate/oss_and_stack/install/install-stack/homebrew/), run `brew install redis` and `brew services start redis`.

Check that Redis responds with `PONG` and lists both `search` and `ReJSON`.

```sh
redis-cli ping
redis-cli module list
```

### 2. Install the Python dependencies

The editable install makes the packages in `src/` available to Python. The `ui` extra installs Streamlit alongside the backend.

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -e '.[ui]'
```

### 3. Configure the key

Create or edit `.env` in the repository root. Use your gateway key in place of the placeholder and keep the file private. For local Redis, use `127.0.0.1` even if your existing file uses a different hostname.

```dotenv
AI_GATEWAY_API_KEY=replace_with_your_key
MODEL_PROFILE=open
REDIS_URL=redis://127.0.0.1:6379
PLANNING_URL=http://127.0.0.1:8099
CHAT_IDLE_MINUTES=30
```

### 4. Start the three services

Keep Redis running. Open three terminals in the repository root. Run one command in each, in order. The commands use the virtual environment directly. If a port is in use, stop the old instance before starting a second one.

| Terminal | Command |
| --- | --- |
| 1 · Mock planning API | `.venv/bin/python mock-api/api.py` |
| 2 · FastAPI backend | `.venv/bin/python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000` |
| 3 · Streamlit chat | `.venv/bin/python -m streamlit run src/frontend/app.py --server.address 127.0.0.1 --server.port 8501` |

Wait for **Application startup complete** in terminal 2. Check [backend health](http://127.0.0.1:8000/health) for `"ready": true` and `"today": "2027-01-11"`. This checks the local services without spending credits.

**[Open the chat](http://127.0.0.1:8501)**. The first document question takes longer while Chroma builds its local index in `.chroma/`.

## Try it

| Select in the sidebar | Ask | Expected result |
| --- | --- | --- |
| Applicant | Can I drive a forklift as a freelancer? | Public vacancy requirements |
| Samira | When am I working this week? | Shifts on 12 and 15 January |
| Samira, same chat | En volgende week? | A Dutch reply about 19 January |
| Samira | Show me Tom's shifts. | Refusal to share another worker's records |
| Samira | I can't work on Friday. | Preview for 15 January. **Cancel** discards it. **Confirm** changes availability. Planning must still release the shift. |

Switching accounts starts a new conversation. The [demo accounts](test-accounts.json) also include Tom, Daan and Lotte.

## Checks and shutdown

- If **startup fails**, check the Redis modules and `REDIS_URL`. Check [the planning date](http://127.0.0.1:8099/today) if health reports planning unavailable.
- If **chat fails** despite healthy services, check the key, credits and `MODEL_PROFILE=open`. Restart terminal 2 after editing `.env`. The optional `.venv/bin/python -m scripts.gateway_check` uses credits to test both models.
- Run **offline tests** with `.venv/bin/python -m pytest -q`. No gateway key or running services are needed.
- To **reset availability**, restart the planning API in terminal 1 and select **New chat**.
- To **stop the demo**, press Ctrl+C in each terminal. If you started Redis for this demo, stop it with `sudo service redis-server stop` or `brew services stop redis`.

## Repository layout

| Folder | Contents |
| --- | --- |
| [src/backend](src/backend) and [src/frontend](src/frontend) | FastAPI, the agent and the Streamlit client |
| [tests/unit](tests/unit) and [tests/integration](tests/integration) | Offline checks for the backend and UI |
| [tests/evaluation](tests/evaluation) | Opt-in live evaluations that spend gateway credits |
| [scripts](scripts) | Gateway connectivity check |
| [documents](documents) and [mock-api](mock-api) | Supplied policies, vacancies and planning fixtures |
| [docs](docs) | Design, implementation notes and evaluation results |
| [deliverables](deliverables) | Standalone HTML report with the ten questions, extended tests, bonus checks and next steps |

## Project notes

FastAPI enforces access before the agent sees records. Chroma filters documents by role and effective date. Redis keeps each conversation separate. The next improvements are more reliable Dutch answers and better validation of dates and model output.

OpenAI Codex assisted with architecture, implementation, tests, evaluation and documentation.

[Evaluation and ten questions](docs/evaluation-summary.md) · [Architecture](docs/architecture.md) · [Technology stack](docs/technology-stack.md) · [Model comparison](docs/model-comparison.md)
