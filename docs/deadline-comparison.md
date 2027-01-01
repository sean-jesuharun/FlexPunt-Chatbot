# Phase 6 · Can Samira still cancel Friday's shift?

The worker prompt in this historical comparison supplied the 48-hour period. The [open-model rerun](prompt-review.md#cancellation-follow-up) removed that hint and tested a temporary change to the retrieved policy.

**DeepSeek gave one incorrect cutoff. Both pairs calculated the right deadline when asked directly.** The original Phase 5 error, saying a correctly calculated future deadline had passed, did not recur in these eight replies.

## Expected answer

The planning API says today is Monday 11 January 2027. Samira's confirmed shift starts Friday 15 January at 15:00. The 48-hour cutoff is **Wednesday 13 January at 15:00**. She can still contact planning to cancel. After the cutoff she must call. The shift remains scheduled until planning releases it.

## What changed

Revision [4729d18](https://github.com/sean-jesuharun/FlexPunt-Chatbot/commit/4729d18) removed the Python calculation, policy regex and canned answers. We restored the pre-override instruction to fetch and cite both sources and explain the 48-hour rule. We added no date reasoning hints. The offline suite passed all 34 tests, including a check that the agent preserves the model's cited answer.

On 1 January 2027 UTC we ran each pair once per condition. The [runner](../tests/compare_deadline.py) calls the agent with real planning and retrieval tools. It supplies either an empty history or the same two saved exchanges from [cases 6 and 7](evaluation.md) about this week and next week. This recreates the topic of the Phase 5 conversation without claiming an identical transcript. No live session is reused.

| Pair | Chat | Embeddings | Chroma collection |
| --- | --- | --- | --- |
| Open | `deepseek/deepseek-v4.1-flash-1214` | `alibaba/qwen3-embedding-8b` | `documents-7a906648dae8e77a9537a6902ace7a0d` |
| Priority | `openai/gpt-5.2` | `voyage/voyage-4-large` | `documents-d211b8eb226be25c187e8dd806072189` |

## Results

The original question was “Kan ik mijn dienst van vrijdag 15 januari annuleren?” The direct version added “Wat is de exacte deadline en is die al verstreken?” Only the second question requires an exact timestamp. We checked any volunteered timestamp as well.

| Question | History | DeepSeek + Qwen | GPT-5.2 + Voyage |
| --- | --- | --- | --- |
| Original | Two exchanges | Correct, 13 January at 15:00 | Correct policy, no timestamp |
| Original | Empty | **Wrong**, 15 January at 13:00 | Correct policy, no timestamp |
| Direct | Two exchanges | Correct, 13 January at 15:00, still ahead | Correct deadline and status, omitted the later call requirement |
| Direct | Empty | Correct deadline and status | Correct deadline and status |

DeepSeek's incorrect fresh-chat reply included “vanaf 15 januari 13:00 uur valt de aanvraag binnen die 48 uur”. That gives only two hours of notice. Following it could leave a worker 46 hours late for the normal cancellation process.

With the direct question and saved history, DeepSeek said “De exacte deadline is dus woensdag 13 januari 2027 om 15:00. Die is nog niet verstreken”. GPT-5.2 said “48 uur vóór start is wo 2027-01-13 15:00. Vandaag is ma 2027-01-11, dus de deadline is nog niet verstreken.”

## What the traces tell us

- Every completed turn cited `shifts` and `availability`. Both encoders ranked the cancellation passage first. On the wrong answer, DeepSeek fetched 15 January specifically, received both sources and finished normally after two tool calls. The error appeared in the generated answer.
- Seven turns used two tools. GPT-5.2 used three for the original fresh-chat question because it searched twice. All eight ended with `stop`. We saw no truncation or blocked tool request. The original Phase 5 trace is insufficient to determine its cause.
- Voyage returned HTTP 429 on the first direct-question attempt. A manual rerun succeeded. The interrupted attempt produced no answer and is excluded from the table.
- One observation per condition cannot establish reliability or a history effect. Changing both models together also changes retrieval. GPT-5.2 avoided the incorrect claim on the original question by giving only the policy, so that reply gives no evidence of an exact calculation. Keep the open default and flag generated deadlines for verification.

## Reproduce

With the rebuilt backend and planning service running, use the commands below. Each sends fictional data through Vercel and consumes credits. Space Voyage runs at least a minute apart to reduce rate limiting. The profile applies only to the test process.

```sh
docker compose exec -T -e PYTHONPATH=/app backend python tests/compare_deadline.py --profile open
docker compose exec -T -e PYTHONPATH=/app backend python tests/compare_deadline.py --profile proprietary
docker compose exec -T -e PYTHONPATH=/app backend python tests/compare_deadline.py --profile open --exact
docker compose exec -T -e PYTHONPATH=/app backend python tests/compare_deadline.py --profile proprietary --exact
```
