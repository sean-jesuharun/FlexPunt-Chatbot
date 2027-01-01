# FlexPunt chatbot

Ask about jobs as an applicant or select a fictional worker account to check shifts, read policies and update availability. The demo supports English and Dutch. Its clock is fixed at **Monday 11 January 2027**.

**[Evaluation and engineering decisions](deliverables/flexpunt-evaluation.html)** — Open the HTML file in a browser after cloning, or download it from GitHub. Select any question to compare both replies. The report works offline.

## Local quick start

The setup target is 10 minutes with Python, Redis and a gateway key ready. Choose [Windows PowerShell](#windows-powershell) or [Linux and macOS](#linux-and-macos) after configuring the key below.

If you already have the project, open the folder containing `test-accounts.json`. Otherwise, clone the repository with Git.

```sh
git clone https://github.com/sean-jesuharun/FlexPunt-Chatbot.git
cd FlexPunt-Chatbot
```

### What you need

- **Python 3.12** with pip and venv. On Windows install [64-bit Python 3.12](https://www.python.org/downloads/release/python-31210/). On Ubuntu 24.04 run `sudo apt update && sudo apt install python3.12-venv`. On macOS run `brew install python@3.12`.
- **Memurai for Redis 8.2** on Windows or **Redis 8** on Linux/macOS, with Search and JSON enabled.
- **One [Vercel AI Gateway key](https://vercel.com/docs/ai-gateway/authentication-and-byok/api-keys)** with credits and access to both models in your selected profile. No separate provider keys are needed.

The web app, backend, planning API, Redis and Chroma run locally. Live chat needs internet access. The gateway receives document text for embeddings and relevant chat context for answers, including selected worker records. Use only the fictional data provided.

### Configure the local environment

From the repository root, copy [`.env.example`](.env.example) to `.env` if you don't already have one. These commands preserve an existing file.

- **Windows PowerShell** — `if (-not (Test-Path .env)) { Copy-Item .env.example .env }`
- **Linux or macOS** — `cp -n .env.example .env`

Open `.env`, fill in `AI_GATEWAY_API_KEY` with your own key and keep the file private. **If you already have a `.env` file**, check that `REDIS_URL` uses `127.0.0.1` for local Memurai or Redis. The hostname `redis` in older configurations refers to a container service.

```dotenv
AI_GATEWAY_API_KEY=replace_with_your_key
MODEL_PROFILE=open
REDIS_URL=redis://127.0.0.1:6379
PLANNING_URL=http://127.0.0.1:8099
CHAT_IDLE_MINUTES=30
```

### Choose a model pair

| `MODEL_PROFILE` | Chat and tool selection | Document and query embeddings |
| --- | --- | --- |
| `open` (default) | DeepSeek V4.1 Flash | Qwen3 Embedding 8B |
| `proprietary` | GPT-5.2 | Voyage 4 Large |

To switch, set `MODEL_PROFILE=proprietary` or `MODEL_PROFILE=open` in `.env`, restart FastAPI and select **New chat**. Check `profile` in the health response. An existing terminal environment variable overrides `.env`.

Each profile has separate conversation ownership and a separate Chroma index. The first document search with a new encoder uses credits to embed the documents. The gateway check and evaluation scripts use the same profile. The leave and deadline comparisons also accept an explicit `--profile` for one run.

## Windows PowerShell

Tested on 64-bit Windows with [Python 3.12.10](https://www.python.org/downloads/release/python-31210/) and Memurai Developer 8.2.3. No WSL or Docker is required.

### 1. Start Memurai

Download the **Windows Redis 8.2 Developer** MSI from [Memurai](https://www.memurai.com/download). Save it as `MemuraiDeveloper.msi` in Downloads. The following commands extract the files without installing a service. The [JSON and Search modules](https://docs.memurai.com/en/modules) must be loaded explicitly.

```powershell
$msi = "$HOME\Downloads\MemuraiDeveloper.msi"
$dest = "$env:LOCALAPPDATA\FlexPunt\MemuraiLocal"
$setup = Start-Process msiexec.exe -ArgumentList "/a `"$msi`" /qn TARGETDIR=`"$dest`"" -Wait -PassThru
if ($setup.ExitCode -ne 0) { throw "Check the MSI path and extraction permissions." }
```

Run this each time you start the demo. Leave this terminal open.

```powershell
Set-Location "$env:LOCALAPPDATA\FlexPunt\MemuraiLocal\Memurai"
.\memurai.exe --bind 127.0.0.1 --port 6379 --loadmodule rejson.dll --loadmodule redisearch.dll
```

### 2. Install dependencies

In another PowerShell terminal at the repository root, check that the first command lists both `search` and `ReJSON`, then install the project.

```powershell
& "$env:LOCALAPPDATA\FlexPunt\MemuraiLocal\Memurai\memurai-cli.exe" MODULE LIST
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e '.[ui]'
```

If `py -3.12` is unavailable, use the full path to your Python 3.12 executable instead.

### 3. Start the three services

Use three PowerShell terminals in the repository root. Windows uses ports 18100 and 18501 to avoid conflicts with services on the default ports.

| Terminal | Command |
| --- | --- |
| 1 · Mock planning API | `.\.venv\Scripts\python.exe mock-api/api.py` |
| 2 · FastAPI backend | `.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 18100` |
| 3 · Streamlit chat | `$env:BACKEND_URL='http://127.0.0.1:18100'; .\.venv\Scripts\python.exe -m streamlit run src/frontend/app.py --server.address 127.0.0.1 --server.port 18501` |

Check [backend health](http://127.0.0.1:18100/health) for `"ready": true` and `"today": "2027-01-11"`. **[Open the chat](http://127.0.0.1:18501)** and [try the sample questions](#try-it). The first document search builds the local Chroma index.

## Linux and macOS

### 1. Start Redis

Choose the instructions for your operating system.

- On **Ubuntu**, follow the [official Redis APT instructions](https://redis.io/docs/latest/operate/oss_and_stack/install/install-stack/apt/) to install the full server, then run `sudo service redis-server start`.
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

### 3. Start the three services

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

Switching accounts starts a new conversation. The [demo accounts](test-accounts.json) also include Tom, Daan and Lotte. DeepSeek can ask for clarification or give an incorrect ISO week number even when the shift dates are correct.

## Checks and shutdown

- **`Checkpoint setup failed`** — Keep Memurai or Redis running and verify that `MODULE LIST` includes `search` and `ReJSON`. Set `REDIS_URL=redis://127.0.0.1:6379` in `.env`. A value already set in the terminal takes precedence, so open a fresh terminal if needed and restart FastAPI.
- If health reports **planning unavailable**, check [the planning date](http://127.0.0.1:8099/today) and confirm the mock API is running in terminal 1.
- If **chat fails** despite healthy services, check the key, credits and access to both selected models. Restart terminal 2 after editing `.env`. The optional gateway check uses credits. Replace `-m pytest -q` below with `-m scripts.gateway_check` to test the selected pair.
- Run **offline tests** with `.\.venv\Scripts\python.exe -m pytest -q` on Windows or `.venv/bin/python -m pytest -q` on Linux/macOS. No gateway key or running services are needed.
- To **reset availability**, restart the planning API in terminal 1 and select **New chat**.
- To **stop the demo**, press Ctrl+C in each terminal, including Memurai on Windows. If you started Redis on Linux/macOS for this demo, stop it with `sudo service redis-server stop` or `brew services stop redis`.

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
