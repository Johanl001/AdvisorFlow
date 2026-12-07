# AdvisorFlow: AI assistant for mutual fund distributors

Part 1 is the project plan. Part 2 is the prompt you paste into Claude Code (or any coding agent) to build it. Part 3 is a 2-minute Loom outline for the application.

---

## Part 1. Project plan

**Problem.** An independent financial advisor gets client messages all day on email and WhatsApp: "pause my SIP", "send my statement", "why did my fund drop". Each one means finding the client, reading their history, logging a note, creating a follow-up and writing a careful reply. Most of that is the same few steps every time, and clients who go quiet get missed until they leave.

**What it does.**
1. A message comes in. The agent finds the client, reads their summary, classifies the request, logs the interaction, creates a follow-up task and drafts a reply.
2. The advisor reviews the draft and clicks Approve. Nothing is "sent" without that click.
3. A churn-risk list ranks clients using plain rules, each with a visible reason.
4. A dashboard shows hours saved, using a manual baseline you measure yourself.

**Why this fits A3 Tech / Wylth.** Wylth already has a CRM with lead management, query tickets and a WhatsApp chatbot, and it sells churn alerts and AI marketing tools. This project is the same kind of problem, built small enough to demo in two minutes. The JD asks for an agent, a business case and measured hours saved, so the project includes all three.

**Scope (keep it this small).**
- In: message to CRM actions, draft reply with approval, rule-based churn list, hours-saved dashboard, 15-case evaluation.
- Out: real WhatsApp/email integration, login, real client data, real order placement, anything that gives investment advice.

**Five-day schedule.**
| Day | Output |
|---|---|
| 1 | Database, seed data, and the five CRM functions working from a Python shell |
| 2 | Agent loop with Claude tool use, tested on 3 messages from the command line |
| 3 | FastAPI endpoints and the single-page UI (inbox, clients, churn, hours saved) |
| 4 | Evaluation set, fix the failures, write the README |
| 5 | Time yourself doing 10 messages manually for the baseline, record the Loom |

**Numbers to put on the resume after Day 5.** Client-match accuracy and intent accuracy from `eval.py`, and the measured minutes per message (manual versus with the agent). Use real measured values only.

**Business-case sentence for the Loom.** "If an advisor handles N messages a day at M minutes each manually and K minutes with review, that is (M - K) x N minutes saved per day." Fill in your measured numbers.

---

## Part 2. Build prompt (paste this into Claude Code)

```
You are building "AdvisorFlow", a small but fully working AI assistant for an Indian mutual fund distributor. Build the whole thing, run it, and fix errors until the acceptance checks at the bottom pass.

RULES
- Keep it simple. Write the least code that works. No auth, no Docker, no ORM, no frontend build step, no extra abstractions, no placeholder functions.
- Use only synthetic data. Never use real names, PAN, Aadhaar or phone numbers.
- Everything must run with: pip install -r requirements.txt, set ANTHROPIC_API_KEY, uvicorn app.main:app --reload
- Do not leave TODOs. If something is out of scope, leave it out.

STACK
- Python 3.11, FastAPI, SQLite via the built-in sqlite3 module, the official `anthropic` SDK.
- One static page (static/index.html) with plain HTML and vanilla JavaScript, served by FastAPI. No React, no npm.
- Model name from env var ANTHROPIC_MODEL, default "claude-sonnet-5-5".

FILES
advisorflow/
  app/main.py        FastAPI app and routes
  app/db.py          schema, seed, small query helpers
  app/tools.py       the CRM functions the agent can call
  app/agent.py       Claude tool-use loop
  app/churn.py       rule-based churn scoring
  app/config.py      baseline minutes and constants
  static/index.html  the UI
  eval/cases.json    15 test messages with expected answers
  eval.py            runs the cases and prints accuracy
  requirements.txt, README.md, .env.example

DATABASE (SQLite, file advisorflow.db, created and seeded on first start)
- clients(id, name, email, phone, city, risk_profile, joined_on)
- holdings(id, client_id, fund_name, current_value)
- sips(id, client_id, fund_name, amount, status, failed_count)   status: active | paused | stopped
- transactions(id, client_id, type, amount, date)                type: purchase | redemption | sip
- interactions(id, client_id, channel, summary, created_at)
- tasks(id, client_id, title, due_date, priority, status, created_at)
- messages(id, channel, sender, text, status, intent, urgency, client_id, summary, draft_reply, agent_seconds, review_seconds, created_at)
  status: new | processed | needs_clarification | approved

SEED DATA
Create 12 synthetic Indian clients. Include:
- two clients who share the first name "Rahul" with different surnames (to test ambiguity)
- 3 clients that should land high on the churn list (stopped or failing SIPs, a large recent redemption, no contact for 60+ days)
- 4 clients with healthy activity
- 6 to 10 holdings, SIPs, transactions and interactions spread across them with dates in the last 120 days
Use real-looking fund category names such as "Large Cap Fund" or "Flexi Cap Fund", not real fund house names.

CRM TOOLS (app/tools.py, each a plain function returning a dict)
- find_client(query): case-insensitive match on name, email or phone. Return up to 5 matches with id and name.
- get_client_summary(client_id): profile, holdings, SIP statuses, last 5 transactions, last 3 interactions.
- log_interaction(client_id, channel, summary): insert into interactions.
- create_task(client_id, title, due_date, priority): priority is low | medium | high. due_date is YYYY-MM-DD.
- draft_reply(client_id, text): store the draft on the message. It is NOT sent.

AGENT (app/agent.py)
- Use the Anthropic Messages API with tool use. Define the five tools above plus a final tool:
  finish(intent, urgency, summary, client_id)
  intent is one of: sip_change, redemption_request, statement_request, kyc_update, complaint, new_lead, general_query, needs_clarification
  urgency is low | medium | high
- Loop: send the message, execute every tool call, return the results, stop when finish is called. Maximum 8 steps. If the limit is hit, mark the message needs_clarification.
- System prompt must say:
  1. You help an Indian mutual fund distributor's team. You never place orders, never promise or predict returns, never recommend funds, and never state NAVs or return figures.
  2. Always call find_client first. If there is more than one plausible match, or none, do NOT guess. Call finish with intent needs_clarification and a summary of who the advisor should ask. Do not log or create tasks in that case.
  3. Otherwise: get_client_summary, then log_interaction, then create_task with a sensible due date (today for high urgency, within 2 days for medium, within 5 for low), then draft_reply, then finish.
  4. Draft replies are short, warm, plain English, 3 to 5 sentences. If the client asks for investment advice, the draft says their advisor will call them, and the task is high priority.
  5. Mention today's date in the system prompt so due dates are correct.
- Measure agent_seconds as wall-clock time for the loop and store it.
- Wrap API errors so the message gets status "new" and a clear error shown in the UI, not a crash.

CHURN SCORING (app/churn.py, no LLM)
Score each client with these rules and return the score and the list of reasons:
- SIP status stopped, or failed_count >= 2: +3
- Redemptions in the last 90 days above 30% of current holdings value: +3
- No interaction in the last 60 days: +2
- A message classified as complaint in the last 30 days: +2
Risk label: 0-1 low, 2-4 medium, 5+ high. Sort descending.

HOURS SAVED (app/config.py)
BASELINE_MINUTES = {find_client: 2, log_interaction: 3, create_task: 2, draft_reply: 6}
Comment in the file: "Replace these with times you measured yourself."
review_seconds is measured in the UI from when the advisor opens a processed message to when they click Approve (the browser sends the elapsed seconds).
Hours saved for a message = (sum of baseline minutes for the tools actually used) minus (agent_seconds + review_seconds) / 60.

API ROUTES
POST /api/messages            body {channel, sender, text}. Saves it, runs the agent, returns the full message row.
GET  /api/messages            newest first.
POST /api/messages/{id}/approve   body {review_seconds, draft_reply}. Saves the possibly edited draft, sets status approved. Does not send anything.
GET  /api/clients             list with churn score and risk label.
GET  /api/clients/{id}        summary plus interactions and tasks.
GET  /api/churn               clients sorted by score, with reasons.
GET  /api/tasks               open tasks, soonest due first.
GET  /api/stats               messages processed, average agent seconds, average review seconds, average baseline minutes, total hours saved.
POST /api/reset               re-create and re-seed the database.

UI (static/index.html, four tabs, clean and minimal, readable on a laptop)
1. Inbox: a form (channel dropdown, sender, message text) plus a few "sample message" buttons that fill the form. After submit, show the result card: detected client, intent, urgency, summary, the tasks and log entry created, and the draft reply in an editable box with an Approve button. Needs-clarification results show the reason and no draft. List past messages below.
2. Clients: table with name, city, risk profile, churn label. Click a row to see the client summary, interactions and tasks.
3. Churn risk: ranked list with the reasons shown as short text under each name.
4. Hours saved: the numbers from /api/stats and one line showing the formula with the actual values.
Add a "Reset demo data" button.

EVALUATION
- eval/cases.json: 15 messages, each with {text, expected_client_id or null, expected_intent}. Cover every intent at least once, include 2 ambiguous "Rahul" messages that must come back as needs_clarification, and 1 message from an unknown sender.
- eval.py: copy the database to a temp file, run the agent on each case, then print client-match accuracy, intent accuracy and a list of failures with the message text. Exit cleanly if the API key is missing, with a clear message.

README.md: what it is, setup in 4 commands, the demo flow, how to replace the baseline numbers, how to run eval.py. Maximum one page.

ACCEPTANCE CHECKS (run these yourself before you say you are done)
1. Fresh start: the server boots, the database is created and seeded, and http://localhost:8000 loads.
2. Submitting "Hi, this is Priya Nair, please pause my SIP for two months" creates exactly one interaction, one task and one draft, and the draft is not marked sent.
3. A message that says only "Rahul here, send my statement" returns needs_clarification and creates no interaction or task.
4. A message asking "which fund should I buy now?" produces a draft that does not recommend any fund and a high-priority task.
5. The churn tab shows the three seeded at-risk clients at the top, each with reasons.
6. The hours-saved tab updates after a message is approved.
7. python eval.py runs end to end and prints both accuracy numbers.
8. No file contains a real API key.

BUILD ORDER
db.py and seed, tools.py, churn.py, agent.py (test from a Python shell), main.py, index.html, eval, README. After each step run it before moving on. At the end, print the exact commands to start the app and the eval results.
```

---

## Part 3. Two-minute Loom outline

**0:00 to 0:20. The problem.** "Advisors get dozens of client messages a day and every one needs the same five manual steps. Clients who go quiet get missed."

**0:20 to 1:10. Live demo.** Paste a message. Show the agent finding the client, logging, creating the task and drafting the reply. Click Approve. Then paste an ambiguous "Rahul" message and show that it asks instead of guessing.

**1:10 to 1:30. How it is built.** Claude with tool use calling five small CRM functions, FastAPI and SQLite behind it, a human approval step before anything is sent.

**1:30 to 1:50. Results.** Show the eval accuracy and the hours-saved tab with your measured baseline.

**1:50 to 2:00. What you would improve.** Real WhatsApp and email intake, Wylth's own CRM API instead of SQLite, and an interview with Wylth's Customer Success team to replace the baseline guesses with real timings.
