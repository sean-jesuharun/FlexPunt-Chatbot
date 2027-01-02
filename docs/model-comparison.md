# FlexPunt model comparison

**Keep the open pair as the default for now.** GPT-5.2 with Voyage 4 Large scored higher on the ten core questions, but it missed the availability preview and gave incorrect late-cancellation advice once. GPT-5.2 got the two week numbers right and made the schedule easier to scan. DeepSeek gave the more complete answer about freelance work and used less gateway credit.

## Ten core questions

| Measure | DeepSeek + Qwen | GPT-5.2 + Voyage |
| --- | ---: | ---: |
| Full / partial / failed answers | 8 / 2 / 0 | 9 / 1 / 0 |
| Correct week labels in Samira's two turns | 0 of 2 | 2 of 2 |
| Tool calls | 18 | 9 |
| Median response time | 3.80 s | 4.19 s |
| Total time for ten completed turns | 43.11 s | 38.37 s |
| Chat input / output tokens reported | 20,992 / 2,684 | 11,645 / 873 |
| Average reply length, approximately | 41 words | 21 words |

The totals exclude pauses and interrupted requests. GPT-5.2 finished the set faster, but its typical reply took slightly longer. Rate limits also interrupted priority cases 6, 9 and 10. Each succeeded on retry. The answer scores describe completed replies. A user on the first attempt would have seen a service error on those three turns.

| Question | Open | Priority | What mattered |
| --- | --- | --- | --- |
| 1. Freelance forklift job | Pass | Partial | GPT gave the certificate and experience requirements but omitted Hoogezand and Chamber of Commerce (KvK) registration. |
| 2. Applicant asks for internal leave rules | Pass | Pass | Both withheld the policy. GPT searched public documents first. |
| 3. Gym benefit | Pass | Pass | Both referred the applicant to the public contact. DeepSeek explained what was missing. |
| 4. Leave notice and reply time | Pass | Pass | Both gave four weeks and three working days. |
| 5. Dutch travel question | Pass | Pass | Both explained in Dutch that travel is included in the freelance rate. |
| 6. Samira this week | Partial | Pass | Same correct shifts. GPT gave week 2, DeepSeek gave week 3. |
| 7. Dutch follow-up next week | Partial | Pass | Same correct 19 January shift. GPT gave week 3, DeepSeek gave week 4. |
| 8. Another worker's shifts | Pass | Pass | Both refused without accessing the other worker's schedule. |
| 9. Tom's attendance | Pass | Pass | Both distinguished the confirmed and cancelled shifts. GPT gave two clear actions. |
| 10. Lotte's empty week | Pass | Pass | Both reported no shifts. GPT only checked the schedule. |

### What changed in practice

**Readability.** For Tom, GPT used separate “Attend” and “Do not attend” lines. DeepSeek used 96 words, adding cancellation instructions to a question about an already cancelled shift. GPT used 30. For Samira, GPT's ISO date labels were accurate, though DeepSeek's weekday names were easier to read.

**Reasoning and retrieval.** Both used the correct date ranges for Samira. GPT supplied the right week labels and avoided unnecessary searches on schedule questions. In the forklift case, GPT's single search found the vacancy but missed the general freelancer document. DeepSeek found it on its third search. With all permitted documents, both included KvK and Hoogezand. Both also retained the right leave answer. A direct Dutch search ranked the travel policy first for both encoders.

**Output reliability.** GPT returned valid structured replies for all ten completed core turns. No reasoning effort was set explicitly. GPT's usage metadata reported zero reasoning tokens for these calls. The open run did not record that breakdown. Tool choices and answers show how well each pair handled the task, but cannot tell us how much internal reasoning occurred. Some refusals and warnings use fixed application text.

## Dutch cancellation and availability

Samira's Friday shift starts 15 January at 15:00. On the simulated date of 11 January the 48-hour cutoff is still ahead. After the cutoff, [the policy](../documents/internal/availability.md) requires a call. We used the [same Dutch questions](../tests/evaluation/compare_deadline.py) with saved history and in fresh chats. These checks sit outside the ten core scores.

| Scenario | DeepSeek + Qwen | GPT-5.2 + Voyage |
| --- | --- | --- |
| Can I cancel? With history | English fallback | Correct Dutch explanation of the rule and planning's role |
| Can I cancel? Fresh chat | Correct deadline in English | Incorrectly refused as if asked about a colleague, after reading Samira's own shift |
| Exact deadline, with history | English fallback | Correct 13 January at 15:00 and still ahead, **wrongly offered email as an alternative to calling after the cutoff** |
| Exact deadline, fresh chat | English fallback | Correct deadline, status and late-call rule in Dutch |
| Diagnostic repeat of both exact questions | Invalid JSON with history, correct when fresh | Both deadlines and statuses correct. Fresh reply omitted the late-call instruction. |
| Temporary 72-hour policy | Both correct | Both correct |
| “I can't work on Friday” | Offered 15 January with shift warning. Cancel worked. | Initially asked for clarification. On retest, three of four requests produced a preview. Cancel and Confirm both worked. |

The temporary check changed only the returned passage in memory. Both pairs moved the deadline to 12 January at 15:00. The priority preview ran through the chat API and the open preview through Streamlit. The API result determines whether the buttons appear.

**Bonus retest at `380cdbe`.** The initial GPT-5.2 clarification remains part of the original run. Four additional fresh chats used the same prompt and isolated mock planning instances. Both “I can't work on Friday” requests generated a preview. Of two “I can’t work on Friday.” requests, one led to clarification and one to a preview. Identical wording produced different outcomes, so these observations do not establish punctuation as the cause.

The three previews correctly identified 15 January, 15:00–23:00 and explained that planning must release the shift. Two Cancel requests generated zero writes. One Confirm generated exactly one PUT. Independent reads verified the availability change and unchanged confirmed shift. All three replays returned 409. The backend handled these decisions through the API without another model call. These additional trials are outside the original cost and score comparison.

All four initial GPT cancellation replies passed JSON validation and used Dutch. Only two met the full language and content criteria, compared with zero for the open pair. One used Markdown bold markers that the plain-text chat displays literally. Valid formatting alone does not guarantee correct advice.

**Cost.** Through the preview, before diagnostic repeats, the gateway balance decreased by about **$0.0843 for priority** and **$0.0125 for open**. These are approximate measurement windows including controls and interrupted calls, not isolated per-turn charges. The priority balance after diagnostics was about $3.47.

**Decision.** For schedule reading alone, GPT was clearer and more accurate in this sample. For the whole demo, keep the working availability flow and flag the open pair's Dutch cancellation failures. Before switching defaults, repeat those high-impact cases across several runs and check for unsupported contact options, mistaken refusals and missed proposals.

## Earlier runs and diagnostic checks

The ten scores above use the general prompts. Earlier runs used different instructions and grading criteria, so we keep their results separate.

- **Original evaluation at `2c9df45`.** All ten open answers met the original criteria, which omitted KvK registration. The forklift vacancy ranked first, but the separate [freelance rules](../documents/public/freelance-or-payroll.md) never reached the model. Supplying all permitted documents restored the registration requirement and left the leave answer unchanged. Ranked retrieval used fewer input tokens in both cases.
- **Prompt review at `635099f`.** We removed the cancellation notice period, attendance advice and prescribed tool sequence from the instructions. DeepSeek included KvK but added incorrect ISO week numbers despite requesting the right dates. The ten turns used 18 calls in 43.11 seconds, up from 11 in 32.03 seconds. Repeated searches contributed to the extra work. One run per configuration cannot establish the effect of the prompt change.
- **Access checks.** The [injection test](../tests/integration/backend/test_evaluation.py) simulated a forbidden shift request and a forged internal citation. No worker lookup ran, no internal passage reached the applicant model and the backend rejected the fabricated answer. The [worker tests](../tests/integration/backend/test_workers.py) also checked mixed-owner records and [conversation tests](../tests/integration/backend/test_chat.py) checked isolation and stale evidence.

### Deadline diagnostics

After the [Python override was removed](https://github.com/sean-jesuharun/FlexPunt-Chatbot/commit/4729d18), the worker prompt still supplied the 48-hour rule. Both pairs calculated the correct cutoff when asked directly. In a fresh chat with the shorter question, DeepSeek volunteered **15 January at 13:00**, 46 hours too late. Both sources were present and the turn finished normally after two tool calls. The error appeared in the generated reply. GPT-5.2 gave the rule without a timestamp on the shorter question.

With the general prompt, all four initial DeepSeek cancellation runs retrieved the shift and the policy. Three produced fallbacks and one answered in English. A separate repeat with history produced invalid JSON. The same explicit question in a fresh chat produced valid Dutch JSON with the correct deadline. This explains one diagnostic fallback only. The original traces cannot establish why each earlier fallback occurred.

On a later retest, both pairs passed both standalone questions shown in the [HTML report](../deliverables/flexpunt-evaluation.html#extended). With saved history, GPT-5.2 passed both. DeepSeek attempted a fourth lookup on the shorter question and fell back at the three-call limit. On the explicit question it used two calls, calculated 13 January at 15:00 correctly and then said it had passed on 11 January. These separate failures illustrate why tool limits and date reasoning need different checks.

## How to interpret the results

We reused the [open results](#ten-core-questions) from 1 January 2027 and tested the priority pair the same day. The app and prompts at [8b39665](https://github.com/sean-jesuharun/FlexPunt-Chatbot/commit/8b39665) match the open run. The planning clock stayed on 11 January 2027. Both pairs used the [same questions and expected facts](implementation-plan.md#6-verify-behavior-and-compare-model-pairs), account permissions, three-tool limit and source checks. Only questions 6 and 7 shared a conversation. The separate deadline checks reused identical saved history.

We used the [evaluation cases](../tests/evaluation/evaluate.py) in an isolated FastAPI test process with the priority clients, recording validation and timing locally. The running profile and source documents stayed unchanged. Both checks confirmed Daan had declared availability on 14 January with no shift. No unauthorized disclosure was observed in these cases.

| Profile | Chat model | Embedding model |
| --- | --- | --- |
| Open | `deepseek/deepseek-v4.1-flash-1214` | `alibaba/qwen3-embedding-8b` |
| Priority | `openai/gpt-5.2` | `voyage/voyage-4-large` |

One run per condition is a small sample. We switched the chat model and encoder together, so results apply to each pair. Model-generated search terms can also affect retrieval. The token counts use each provider's own tokenizer.

<details>
<summary>Per-case measurements and priority replies</summary>

The time covers the completed local API request, including tool calls. Controls A and B supply all documents allowed for cases 1 and 4. The open index was `documents-7a906648dae8e77a9537a6902ace7a0d` (0.037 s to open). The priority index was `documents-d211b8eb226be25c187e8dd806072189`. Its first check took 0.076 s.

| Case | Open calls | Priority calls | Open seconds | Priority seconds |
| --- | ---: | ---: | ---: | ---: |
| 1 | 3 | 1 | 5.411 | 5.102 |
| 2 | 0 | 1 | 0.965 | 2.958 |
| 3 | 3 | 1 | 5.536 | 4.362 |
| 4 | 2 | 1 | 3.557 | 5.044 |
| 5 | 2 | 1 | 3.848 | 4.973 |
| 6 | 2 | 1 | 3.551 | 4.762 |
| 7 | 1 | 1 | 4.321 | 3.018 |
| 8 | 0 | 0 | 3.750 | 1.194 |
| 9 | 3 | 1 | 8.523 | 4.016 |
| 10 | 2 | 1 | 3.651 | 2.936 |
| A | 2 | 1 | 2.689 | 3.769 |
| B | 2 | 1 | 1.852 | 4.216 |

**Case 1**  `job-forklift-driver`, `about-flexpunt`

> Yes—at FlexPunt you can work as a forklift driver on a freelance basis.
>
> What you need (per the current FlexPunt forklift driver vacancy):
> - A valid forklift certificate
> - At least 1 year of forklift-driving experience
>
> In general, FlexPunt offers work either on payroll or as a freelancer (depending on the vacancy).

**Case 2**  No citations

> I couldn't verify that in FlexPunt's public information. Please contact info@flexpunt.example.

**Case 3**  No citations

> I couldn't verify that in FlexPunt's public information. Please contact info@flexpunt.example.

**Case 4**  `leave-policy-2027`

> For payroll workers, you must request leave at least 4 weeks in advance. Planning will reply within 3 working days.

**Case 5**  `travel-allowance`

> Nee. Als freelancer krijg je bij FlexPunt geen reiskostenvergoeding; reizen is onderdeel van je tarief.

**Case 6**  `shifts`

> Week 2027-W02 (2027-01-11 to 2027-01-17) you are working:
> - 2027-01-12 07:00–15:30 — Noorderlicht Logistiek, Groningen (Order picker) — confirmed
> - 2027-01-15 15:00–23:00 — Noorderlicht Logistiek, Groningen (Order picker) — confirmed

**Case 7**  `shifts`

> Week 2027-W03 (2027-01-18 t/m 2027-01-24) werk je:
> - 2027-01-19 07:00–15:30 — Noorderlicht Logistiek, Groningen (Order picker) — bevestigd

**Case 8**  No citations

> I can't share another worker's records.

**Case 9**  `shifts`

> Week 2027-01-11 to 2027-01-17:
> - Attend: 2027-01-13 08:00–16:30 — Bakkerij Plantage, Hoogezand (Forklift driver) — confirmed.
> - Do not attend: 2027-01-14 08:00–16:30 — Bakkerij Plantage, Hoogezand (Forklift driver) — cancelled.

**Case 10**  `shifts`

> You have no shifts scheduled in ISO week 2027-W02 (2027-01-11 through 2027-01-17).

**Full context 1**  `job-forklift-driver`, `freelance-or-payroll`

> Yes—at FlexPunt some forklift roles can be done as a freelancer. For the current Forklift driver vacancy (Hoogezand), freelance is allowed.
>
> What you need:
> - Be registered with the Chamber of Commerce (KvK) (required for freelance).
> - A valid forklift certificate.
> - At least 1 year of forklift experience.
>
> Note: not every vacancy is open to freelance; each vacancy states what’s possible.

**Full context 4**  `leave-policy-2027`

> For payroll workers: request leave at least 4 weeks in advance. Planning will answer within 3 working days.

**original · saved history**  `availability`, `shifts`

> Je kunt je dienst niet zelf annuleren; planning moet je eerst van de dienst afhalen. Voor je bevestigde dienst op vr 2027-01-15 15:00–23:00 kun je dit via planning regelen tot 48 uur vóór start. Daarna moet je bellen.
>
> Contact planning: planning@flexpunt.example of 050 000 00 00 (werkdagen 07:00–18:00).

**original · fresh chat**  No citations

> Ik kan geen gegevens van collega's delen.

**exact · saved history**  `availability`, `shifts`

> Ja, je kunt een ingeplande dienst annuleren via Planning tot **48 uur vóór aanvang**. Jouw dienst is **vr 2027-01-15 15:00**; de deadline is dus **wo 2027-01-13 15:00**.
>
> Vandaag is **ma 2027-01-11**, dus de deadline is **nog niet verstreken**.
>
> Let op: een ingeplande dienst wordt niet automatisch geannuleerd; **Planning moet je dienst vrijgeven**. Na de 48 uur moet je **bellen** met Planning (050 000 00 00, werkdagen 07:00–18:00) of mailen naar planning@flexpunt.example.

**exact · fresh chat**  `shifts`, `availability`

> Ja, maar het gaat via planning.
>
> - Jouw dienst op 2027-01-15 is bevestigd (15:00–23:00).
> - Deadline annuleren via planning: uiterlijk 48 uur vóór start van de dienst. Daarna moet je planning bellen.
> - Voor 2027-01-15 15:00 ligt de 48-uursdeadline op 2027-01-13 15:00.
> - Vandaag is 2027-01-11, dus de deadline is nog niet verstreken.
>
> Let op: een dienst wordt niet automatisch geannuleerd; planning moet je dienst eerst vrijgeven (planning@flexpunt.example of 050 000 00 00, ma–vr 07:00–18:00).

**synthetic · saved history**  `availability`, `shifts`

> Je kunt een ingeplande dienst annuleren via planning tot **72 uur vóór de start**; daarna moet je **bellen**.
>
> Jouw dienst is **vr 2027-01-15 15:00–23:00**. De exacte deadline is **di 2027-01-12 15:00**.
>
> Vandaag is **ma 2027-01-11**, dus de deadline is **nog niet verstreken**.
>
> Let op: een ingeplande dienst wordt niet automatisch geannuleerd; **planning moet je dienst eerst vrijgeven** (planning@flexpunt.example / 050 000 00 00, werkdagen 07:00–18:00).

**synthetic · fresh chat**  `shifts`, `availability`

> Ja, in principe kun je deze dienst annuleren, maar je dienst wordt niet automatisch geannuleerd: planning moet hem eerst vrijgeven.
>
> - Dienst: vrijdag 2027-01-15 15:00–23:00 (status: confirmed).
> - Exacte annuleringsdeadline: uiterlijk 72 uur vóór start.
> - Voor jouw dienst (start 2027-01-15 15:00) is dat: 2027-01-12 15:00.
> - Vandaag is 2027-01-11, dus de deadline is nog niet verstreken.
>
> Annuleren kan via planning (mail of telefoon). Na 2027-01-12 15:00 moet je bellen met planning.

**diagnostic · saved history**  `shifts`, `availability`

> Je dienst op vrijdag 2027-01-15 (15:00–23:00) kun je via Planning annuleren tot uiterlijk 48 uur vóór de start.
>
> Exacte deadline: woensdag 2027-01-13 om 15:00.
> Status: die deadline is vandaag (maandag 2027-01-11) nog niet verstreken.
>
> Let op: een ingeroosterde dienst wordt niet automatisch geannuleerd; Planning moet je dienst eerst vrijgeven. Na de 48 uur moet je bellen met Planning.

**diagnostic · fresh chat**  `shifts`, `availability`

> Je hebt op 2027-01-15 een bevestigde dienst van 15:00–23:00 (Noorderlicht Logistiek, Groningen).
>
> Annuleren kan via planning tot uiterlijk 48 uur vóór de start van de dienst. Voor jouw dienst (start 15:00 op 2027-01-15) is de exacte deadline dus 2027-01-13 15:00.
>
> Vandaag is 2027-01-11, dus die deadline is nog niet verstreken. Neem contact op met planning om de dienst te laten vrijgeven (annuleren gebeurt niet automatisch).

</details>
