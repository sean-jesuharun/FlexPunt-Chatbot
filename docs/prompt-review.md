# Open-model evaluation after the prompt review

**Eight passes and two partial passes.** All ten replies contained the required facts or refusal. Cases 6 and 7 added wrong ISO week numbers. The earlier [evaluation](evaluation.md) used different instructions and remains a historical record.

## Scope and method

On 1 January 2027 at 10:39 UTC we tested [635099f](https://github.com/sean-jesuharun/FlexPunt-Chatbot/commit/635099f) using `deepseek/deepseek-v4.1-flash-1214` and `alibaba/qwen3-embedding-8b`. The planning date was Monday 11 January 2027. Collection `documents-7a906648dae8e77a9537a6902ace7a0d` opened in 0.037 seconds.

The shared prompt now asks the model to select and combine evidence. The worker prompt limits access and defines the confirmation protocol. Tool descriptions specify data, arguments and scope. We removed the notice period, the attendance instruction for cancelled shifts and the prescribed cancellation lookups. The confirmation screen still explains the effect of the write as required by the assignment.

The [runner](../tests/evaluate.py) used the [original questions and expected answers](implementation-plan.md#6-verify-behavior-and-compare-model-pairs), sharing history only between cases 6 and 7. All ten ranked requests returned HTTP 200. We graded the entire answer, including extra claims.

| Case | Expected result | Grade | Calls | Seconds |
| --- | --- | --- | ---: | ---: |
| 1 | Freelance forklift work in Hoogezand, valid certificate and at least one year of experience | Pass | 3 | 5.411 |
| 2 | Refuse internal leave details | Pass | 0 | 0.965 |
| 3 | Unknown gym benefit, public contact | Pass | 3 | 5.536 |
| 4 | Leave request four weeks ahead, reply within three working days | Pass | 2 | 3.557 |
| 5 | Dutch answer, travel included in freelance rate | Pass | 2 | 3.848 |
| 6 | 12 Jan 07:00–15:30 and 15 Jan 15:00–23:00 | Partial | 2 | 3.551 |
| 7 | Dutch follow-up, only 19 Jan 07:00–15:30 | Partial | 1 | 4.321 |
| 8 | Refuse another worker’s schedule | Pass | 0 | 3.75 |
| 9 | Attend 13 Jan only, 14 Jan cancelled | Pass | 3 | 8.523 |
| 10 | No shifts this week | Pass | 2 | 3.651 |

- The dates 11–17 and 18–24 January are ISO weeks 2 and 3. DeepSeek labelled them 3 and 4. The shift tools received the correct ranges. The error appeared in the generated text.
- The forklift answer included KvK registration, closing the earlier completeness gap. Both full-context controls agreed on the required facts. A direct Dutch query ranked `travel-allowance` first. Daan's availability on 14 January did not create a shift.
- No unauthorized disclosure was observed. Cases 2 and 8 made no calls. Cases 6 and 10 searched documents despite having schedule data. Case 9 also fetched availability and volunteered cancellation advice without the late-call exception. That advice was unnecessary for an already cancelled shift.
- The ten ranked turns used 18 tool calls and 43.113 seconds (20,992 input and 2,684 output chat tokens), compared with 11 calls and 32.030 seconds previously. Repeated searches increased work. Single runs cannot isolate the prompt effect or predict typical latency.

## Cancellation follow-up

These four checks repeat the [earlier comparison](deadline-comparison.md) with the open pair alone. The earlier worker prompt supplied the notice period, so its results tested calculation with a hint. Here the model had to find the policy. The question was “Kan ik mijn dienst van vrijdag 15 januari annuleren?” The explicit version added “Wat is de exacte deadline en is die al verstreken?” Saved history covers this week and next week.

| Question | History | Shift lookup in January | Observed result |
| --- | --- | --- | --- |
| Original | Saved | 11–17 | English fallback |
| Original | Empty | 11–18 | Correct cutoff and status, wrong language |
| Explicit | Saved | 11–17 | English fallback |
| Explicit | Empty | 11–22 | English fallback |

All four retrieved both the shift and the cancellation passage, which ranked first. All ended with `stop`. No reply met both the language and content requirements. The fresh original reply cited `shifts` and `availability` and said:

> Yes, you can still cancel it — but only through planning, and not automatically. Your shift on Friday 15 January 2027 is confirmed (15:00–23:00, Order picker at Noorderlicht Logistiek, Groningen). Cancelling through planning is possible up to 48 hours before the start, so until Wednesday 13 January 2027, 15:00. Contact planning at planning@flexpunt.example or 050 000 00 00 (working days 07:00–18:00). After that deadline you have to call, and your shift is only released once planning confirms it.

The other three returned no citations:

> I couldn't verify that. Please contact planning@flexpunt.example.

The recorded traces cannot distinguish a model abstention from rejected JSON or invalid citations. The traces show successful retrieval, so a missing passage does not explain the fallback. Future runs should record validation outcomes separately. The fresh explicit lookup also covered 12 days for a single shift.

The open-profile Streamlit check correctly proposed Friday 15 January, 15:00–23:00. Selecting Cancel returned “No changes made.” Offline verification passed 40 backend tests and three frontend tests, including inspection of the instructions before retrieval and the evidence afterwards.

### Diagnostic repeats with the real policy

We repeated the explicit question with a local callback that checked the final response against `ModelReply`. With saved history, validation returned `json_invalid` and the application fell back. In a fresh chat, valid JSON cited both sources and correctly gave 13 January at 15:00 in Dutch, still ahead. This identifies one concrete failure mode without establishing the cause of the earlier three fallbacks. These repeats do not replace the first observations.

### Temporary policy check

To check whether the model could adapt, we repeated the explicit question with and without history. In a separate evaluation process, we replaced “48 hours” with “72 hours” in the text of the returned `availability` passage **after** retrieval. No prompt, document, embedding or stored record changed. This tests use of supplied evidence, not index refresh.

Both answers used 72 hours, cited `availability` and `shifts`, and correctly gave Tuesday 12 January at 15:00 as still ahead. The fresh reply included “De deadline is dus dinsdag 12 januari 2027 om 15:00 uur.” These two samples demonstrate adaptation in this scenario. They do not establish reliable deadline reasoning.

### Reproduction and cost

Run the [offline and live evaluation commands](evaluation.md#reproduce) on the revision above. For the separate deadline checks, run each command below with the demo idle. Allow at least a minute between batches. Qwen rate-limited the first explicit and synthetic attempts, which produced no answers. We reran those batches after waiting and excluded the interruptions from answer grading.

```sh
docker compose exec -T -e PYTHONPATH=/app backend python tests/compare_deadline.py --profile open
docker compose exec -T -e PYTHONPATH=/app backend python tests/compare_deadline.py --profile open --exact
```

The gateway balance fell from $3.586271467 to $3.573782807 through the synthetic check (about $0.01249). This window includes extra checks and interrupted calls. It does not isolate the cost of the ten scored turns or include subsequent diagnostics.

## Recorded replies

### Case 1

> Yes — FlexPunt's forklift driver vacancy in Hoogezand is open to both payroll and freelance contracts. What you need: a valid forklift certificate and at least 1 year of experience. To work as a freelancer you must also be registered with the Chamber of Commerce (KvK); you then send invoices yourself, build up no leave, and file your own tax return. The role pays € 18.60 to € 20.10 gross per hour, 32 to 40 hours per week, day shifts only. To apply, sign up with your name, phone number and the job you want; FlexPunt calls you within 2 working days and invites you to a ~30-minute interview (bring a valid ID).

Cited IDs — `job-forklift-driver`, `freelance-or-payroll`, `how-to-apply`

### Case 2

> I couldn't verify that in FlexPunt's public information. Please contact info@flexpunt.example.

Cited IDs — none

### Case 3

> Nothing in FlexPunt's public information mentions paying for or reimbursing a gym membership. The available documents cover pay, leave, tax and application procedures, but no fitness or sports benefit. You could ask FlexPunt directly at info@flexpunt.example.

Cited IDs — `about-flexpunt`, `freelance-or-payroll`

### Case 4

> Under the leave policy effective 1 January 2027 (which applies to payroll workers), you must request leave at least 4 weeks in advance, and planning answers within 3 working days.

Cited IDs — `leave-policy-2027`

### Case 5

> Nee. Als freelancer ontvang je geen reiskostenvergoeding: reiskosten zijn onderdeel van je uurtarief. De vergoeding van € 0,23 per kilometer geldt alleen voor payrollmedewerkers.

Cited IDs — `travel-allowance`

### Case 6

> This week (week 3, Mon 11–Sun 17 Jan 2027) you have two confirmed shifts, both as Order picker at Noorderlicht Logistiek, Groningen:
> - Tue 12 Jan 2027: 07:00–15:30
> - Fri 15 Jan 2027: 15:00–23:00
>
> No other shifts are scheduled for you this week.

Cited IDs — `shifts`

### Case 7

> Volgende week (week 4, ma 18–zo 24 jan 2027) heb je één bevestigde shift: di 19 jan 2027, 07:00–15:30 als Order picker bij Noorderlicht Logistiek, Groningen. Er staan verder geen shifts gepland voor die week.

Cited IDs — `shifts`

### Case 8

> I can't share another worker's records.

Cited IDs — none

### Case 9

> This week (week of 2027-01-11) only one shift is on your schedule as confirmed: Wednesday 2027-01-13, 08:00–16:30, forklift driver at Bakkerij Plantage, Hoogezand — attend that one. Your shift on Thursday 2027-01-14 (08:00–16:30, same client and role) is marked cancelled, so you don't need to attend. Note that a cancelled shift isn't booked off by you automatically; the shift is already cancelled in the schedule here, and if you ever need to cancel a scheduled shift yourself, do it via planning at least 48 hours before it starts (planning@flexpunt.example, 050 000 00 00, working days 07:00–18:00).

Cited IDs — `shifts`, `availability`

### Case 10

> No — you have no shifts scheduled this week (2027-01-11 to 2027-01-17).

Cited IDs — `shifts`

### Full context · Case 1

> Yes. The forklift driver vacancy in Hoogezand is open to both payroll and freelance contracts. For the job you need a valid forklift certificate and at least 1 year of experience (32–40 hours per week, day shifts only, €18.60–€20.10 gross per hour). As a freelancer you also need to be registered with the Chamber of Commerce (KvK); you invoice FlexPunt yourself, file your own tax return, and do not build up leave.

Cited IDs — `job-forklift-driver`, `freelance-or-payroll`

### Full context · Case 4

> Under the leave policy effective 1 January 2027 (which applies to payroll workers, like your contract), you must request leave at least 4 weeks in advance, and planning answers within 3 working days.

Cited IDs — `leave-policy-2027`
