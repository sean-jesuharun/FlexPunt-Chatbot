# FlexPunt chatbot architecture

**Status** — Proposed design for the [assessment](../ASSIGNMENT.md). Technology choices and implementation are still open.

## Design assessment

A single language model with a small set of tools fits FlexPunt's two sources of information. A vacancy question needs public documents. A schedule question needs live planning data. A shift cancellation question may need both. The model chooses which information to request. The application decides what the user may see or change.

This design limits the personal data sent to the model. It also introduces two risks. The model can choose the wrong tool, and an extra model call can increase response time. We will test tool selection alongside answer quality. With only ten documents, semantic retrieval may miss useful context that would fit in a single request. We will compare it with supplying all authorized, applicable documents on representative questions.

The four-hour assessment prioritizes permissions, grounded answers, follow-ups and honest handling of unknowns. Start with English, then check Dutch questions against the English sources. Defer historical comparisons and retrieval tuning if they threaten the core work. Attempt the availability update only after all four requirements work.

## Architecture

```mermaid
flowchart TD
    User[Applicant or worker] --> Chat[Chat interface]
    Chat --> Session[Authentication and session]
    Session -->|Allowed tools and conversation context| Agent[Single LLM agent]
    Agent -->|Tool request| Guard[Application authorization]
    Session -->|Verified identity and permissions| Guard
    Guard --> Search[Document search]
    Search --> Filter[Filter by visibility and effective date]
    Filter --> Index[(Document index)]
    Docs[Public and internal documents] --> Ingest[Prepare and label chunks]
    Ingest --> Index
    Guard --> Read[Read own shifts or availability]
    Guard -.-> Confirm[Bonus update with explicit confirmation]
    Read --> Scope[Enforce worker identity]
    Confirm --> Scope
    Scope --> API[Mock planning API]
    API -->|Date and own contract at session start| Session
    API -->|Verify returned records| Results[Authorized evidence]
    Index -->|Relevant passages| Results
    Results --> Agent
    Agent -->|Answer or ask for clarification| Chat
    Chat -->|Response| User
```

Document preparation happens when the collection changes. During a conversation, the agent can request documents, live data, both or neither. A greeting needs no lookup. A factual answer about FlexPunt needs supporting evidence. The application limits tool rounds and falls back safely if it cannot obtain an answer.

## Identity, permissions and conversation history

The application resolves a supplied token using the [test accounts](../test-accounts.json). No token means applicant. An unknown token is rejected. A name or worker ID typed into chat cannot establish identity.

| Capability | Applicant | Authenticated worker |
| --- | --- | --- |
| Search documents | Public only | Public and internal |
| Read shifts and availability | Hidden and denied | Own records only |
| Request an unavailable day | Hidden and denied | Own dates only, with confirmation |

- **Session context.** Read the assignment date from the [planning API](../mock-api/api.py). For workers, select only their contract from the worker list. The model may receive role, date and contract. Tokens, identity mappings and the full worker list stay outside the model.
- **Two permission checks.** Expose only permitted tools to the model. Independently authorize each request in application code, including requests for hidden tools. The application supplies the worker ID and document visibility filter. The model cannot override either.
- **Isolated history.** Bind conversation history and pending actions to the current session and identity. Start fresh on an identity change. Use history to resolve follow-ups and fetch current records for the requested period.
- **Relative dates.** The assignment date is Monday 11 January 2027. This week covers 11–17 January. After Samira asks about this week, “And next week?” should retrieve 18–24 January for Samira and return her confirmed shift on 19 January.

## Document retrieval and policy versions

The [public](../documents/public) and [internal](../documents/internal) collections share one index. Retrieval-augmented generation (RAG) supplies the model with relevant passages from that index.

1. **Preserve meaning.** Keep each short document intact, including tables, conditions and exceptions. Split [vacancies](../documents/public/vacancies.md) by job heading. This gives 12 chunks across ten documents. Keep the parent title and source with each chunk.
2. **Label each chunk.** Record visibility from its folder, topic, source and applicable dates. Group versions of the same policy together. Derive the end of each version from the start of the next.
3. **Filter before matching.** Restrict candidates by role and requested date. Default to the assignment date. Historical questions use the requested date. Apply the same access checks to every historical lookup.
4. **Rank eligible passages.** Embed the chunks once and embed the search query on demand. Compare them using cosine similarity. Check that the selected text actually answers the question. For broad questions such as “Which jobs are open?”, include every relevant vacancy.

| Leave policy | Applicable period | Payroll notice | Planning response |
| --- | --- | --- | --- |
| [2025](../documents/internal/leave-policy-2025.md) | 1 January 2025 through 31 December 2026 | 2 weeks | 5 working days |
| [2027](../documents/internal/leave-policy-2027.md) | From 1 January 2027 | 4 weeks | 3 working days |

For a current question, use only the 2027 policy. For an explicit comparison, look up each period separately and label the answers by year. If no policy covers a requested period, acknowledge the gap. Freelancers report availability instead of requesting payroll leave.

## Live data and safe answers

The mock API does not enforce permissions. Every shift or availability request must include the session's worker ID. Check ownership and the requested dates again before passing records to the model. Use live records for schedules and the documents for rules.

| Situation | Expected behavior |
| --- | --- |
| Tom asks when to work | Report his confirmed shifts. Never present the cancelled 14 January shift as a work obligation. |
| Lotte has no matching shifts | Say no shifts are listed for the requested period. |
| The planning API fails | Say the schedule could not be checked. Suggest contacting planning. |
| A user requests another worker's schedule | Decline without confirming any details about that worker. |
| Evidence is missing | Acknowledge the gap and give an authorized human contact. Applicants can use info@flexpunt.example. |
| The request is ambiguous | Ask a focused follow-up before taking action. |

Support Dutch follow-ups using the same evidence and permission checks. Respond in the user's language. Test that translated answers preserve dates, amounts and policy exceptions.

## Bonus availability change

For “I can't work on Friday”, resolve the date and check the worker's schedule. Explain that planning must release any existing shift. Show the proposed date and change, then ask for explicit confirmation.

The model can propose one date. FastAPI checks the worker's shifts and stores an opaque action ID, owner, date and display language in Redis for up to five minutes under the conversation ID. The only supported change is marking that day unavailable. The agent has no write tool.

Streamlit clears the controls on account changes. A different account cannot use the original conversation. New messages invalidate the old proposal. Confirm and Cancel both consume the exact action once under the conversation lock. Only Confirm sends a PUT using the authenticated worker ID. If the response is unclear, the backend reads availability back before reporting success. It never retries a PUT. Samira's confirmed shift stays scheduled until planning releases it.

## Verification and hand-in

- Test what reaches the model as well as what it says. Check applicant access, invalid tokens, hidden tool requests, mixed-worker API responses and identity changes within a conversation.
- Check current and historical policies, contract differences, cancelled and empty schedules, API failures, Dutch follow-ups and unsupported questions. If the bonus is implemented, verify that declining confirmation causes no write.
- Record ten evaluation questions with expected answers, actual results, pass or fail and explanations of mistakes. Retain failed cases.
- Keep setup under ten minutes. Document the chosen technologies, trade-offs, AI assistance and remaining work in the README once implementation decisions are made.
