# FlexPunt technology stack

This document records the technology choices left open in the [chatbot architecture](architecture.md). It describes the planned prototype. The chat and embedding models are still to be selected.

## Application

| Component | Technology | Why it fits FlexPunt |
| --- | --- | --- |
| Language | Python 3.12 | Keeps the frontend, backend and tests in one language and works with the supplied planning system. |
| Frontend | Streamlit | Provides a chat interface, test account selector and confirmation controls for the demo. |
| UI state | Streamlit Session State | Keeps the selected account and conversation identifier across UI reruns. |
| Backend | FastAPI | Gives the chat interface a separate API and keeps authorization, tool execution and model access in one place. |
| Validation | Pydantic | Checks request bodies, tool arguments and planning records before use. |
| HTTP client | HTTPX | Handles calls from Streamlit to FastAPI and from FastAPI to the mock planning API with explicit timeouts. |

FastAPI resolves the test token and verifies conversation ownership before loading history. It supplies the authenticated worker ID to planning requests. Switching accounts starts a new conversation, so a previous worker's messages cannot carry over.

## Agent, retrieval and memory

| Component | Technology | Why it fits FlexPunt |
| --- | --- | --- |
| Agent orchestration | LangChain with LangGraph | Runs one tool-calling agent that can request policy documents, live records or both. The application controls which tools each role can use. |
| Model access | Vercel AI Gateway via the LangChain OpenAI integration (`langchain-openai`) | Gives the backend a common interface for chat and embeddings while keeping model selection configurable. |
| Document processing | LangChain Text Splitters | Splits Markdown by heading so each vacancy is searchable independently while short policies keep their exceptions together. |
| Vector storage | ChromaDB | Stores document embeddings locally and filters eligible passages by visibility and policy dates before similarity matching. |
| Conversation storage | Redis with the LangGraph Redis checkpointer | Saves agent state by conversation thread so follow-up questions can refer to earlier turns across API requests. |

ChromaDB holds shared document knowledge. Redis holds conversation state. The [mock API](../mock-api/api.py) remains the source of current shifts and availability. For example, when a worker asks “And next week?”, the agent uses conversation history to identify the topic and requests fresh shifts for the new dates.

## Testing and local development

| Technology | Purpose |
| --- | --- |
| pytest | Automate checks for permissions, retrieval, policy versions, conversation isolation and tool behavior. |
| RESPX | Mock HTTPX calls to test timeouts, empty schedules and responses containing another worker's records. |
| python-dotenv | Load local configuration and credentials from a Git-ignored environment file. |
| Ruff | Lint and format Python code consistently. |
| Docker Compose | Coordinate the frontend, backend, Redis and planning system locally. Verify setup against the assessment's ten-minute target. |
| Git and GitHub | Track tested milestones on `dev` and keep `main` for the submission. |

## Open model choices

Select both models from the options available under the project's Vercel AI Gateway credits.

- **Chat model** — Check reliable tool selection, English and Dutch follow-ups, grounded answers and cost per conversation.
- **Embedding model** — Test whether English and Dutch queries retrieve the correct English passages, including similar policies and distinct vacancies.

Reuse stored document embeddings while the content and embedding model remain unchanged. Mock model calls in routine tests and reserve live calls for integration checks, the ten-question evaluation and the demo.
