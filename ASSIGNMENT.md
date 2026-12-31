# AI/ML engineer assessment

You build a prototype chatbot for a staffing agency, with two kinds of users who must not see the same things.

## The situation

FlexPunt is a fictional staffing agency in Groningen, the Netherlands. Its planning team gets the same questions
all day, by phone, email and WhatsApp. FlexPunt wants a chatbot that answers most of them.

| User | Logged in | Typical question | May see |
|---|---|---|---|
| Applicant | No | Can I work as a freelancer? | Public information only |
| Worker | Yes | When do I work this week? | Public and internal information, and only their own shifts |

A wrong answer has consequences: someone does not show up, or sees a colleague's schedule.

## The assignment

Build the chatbot. A bare web page, an API or a terminal is enough: we do not assess looks. Language, framework
and model are your choice, but the conversation must run on a language model. You decide what the model does and
what your code does.

1. **Permissions.** An applicant never gets internal information. A worker only sees their own shifts. Enforce
   this in your code, not only in the prompt.
2. **Documents and live data.** Rules come from the documents, shifts come from the mock API.
3. **Follow-up questions.** "And next week?" works within the same conversation.
4. **Not knowing.** If the answer is not there, the bot says so and points to a human.

The documents are in English, but some workers write in Dutch. The documents are not perfect, just like real
client material, so read them carefully.

Out of scope: a login screen, deployment and a polished interface.

### Bonus

Only if the four parts above work. A worker says "I can't work on Friday". The bot marks them as not available
through the mock API, but only after an explicit confirmation. It also makes clear that a scheduled shift is not
cancelled automatically.

## What you get

Everything is in this folder. `README.md` explains how to start.

- Four public and six internal documents
- A mock API with workers, shifts and availability
- Four test accounts, so you do not need to build a login

In this assignment, today is Monday 11 January 2027. The mock API does not check permissions itself: that is
your job.

No API key for a language model? Let us know and we will arrange one. A local model is fine too.

## What you hand in

- A Git repository with your code
- A README that gets us running within 10 minutes
- A test set of 10 questions, with the expected answer per question and whether your bot got it right
- A few lines on your main choices and what you would do next

Leave mistakes in your test set and explain where they come from. That tells us more than a score of 10 out of 10.

## What we look at

| Part | Points |
|---|---|
| Permissions and safety | 25 |
| Testing and handling not knowing | 25 |
| Working solution | 20 |
| Code quality | 20 |
| Choices and explanation | 10 |

The bonus can earn up to 10 extra points.

## Practical

- **Time:** spend at most four hours on this assessment, including any bonus work. We value prioritisation over
  completeness. Not finished? Write down what you would still do.
- **Hand-in:** reply to our email with the link to your work.
- **AI tools:** allowed. Say in your README what you used them for. You must be able to explain every line of code.
- **Questions:** ask them. A good question never counts against you.
- **Your work stays yours:** we only use it to assess you.

## The follow-up interview

We plan 45 minutes: you give a 10-minute demo, then we ask questions for 20 minutes. In the last 15 minutes
we change something in your code together.
