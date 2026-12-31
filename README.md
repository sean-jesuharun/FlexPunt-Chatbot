# Starter pack: AI/ML engineer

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
