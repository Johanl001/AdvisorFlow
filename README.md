# AdvisorFlow

AI assistant for mutual fund distributors. An advisor pastes a client message; the agent finds the client, logs the interaction, creates a follow-up task, and drafts a reply — nothing is sent until the advisor clicks Approve. Includes a rule-based churn-risk list and an hours-saved dashboard.

## Setup (4 commands)

```bash
pip install -r requirements.txt
cp .env.example .env
# edit .env and paste your OpenRouter API key
uvicorn app.main:app --reload
```

Open `http://localhost:8000`.

## Demo flow

1. **Inbox:** paste a client message (or click a sample button) and submit. The agent shows the detected client, intent, urgency, summary, and a draft reply in an editable box.
2. Click **Approve**. The draft is saved but not sent; the message status becomes `approved`.
3. Paste an ambiguous "Rahul" message — it returns `needs_clarification` and creates no interaction or task.
4. **Clients:** table with churn label; click a row for holdings, SIPs, transactions, interactions.
5. **Churn risk:** ranked at-risk clients with reasons.
6. **Hours saved:** stats from `/api/stats` plus the savings formula.

## Baselines

`app/config.py` holds `BASELINE_MINUTES` (manual minutes per CRM step). Replace these with times you measured yourself, then the hours-saved tab reflects real numbers.

## Evaluation

```bash
python eval.py
```

Copies the database to a temp file, runs the agent over the 15 cases in `eval/cases.json`, and prints client-match accuracy, intent accuracy, and a failure list. Exits cleanly with a message if `OPENROUTER_API_KEY` is missing.

## Reset

Click "Reset demo data" in the UI, or call `POST /api/reset`, to re-seed the database.

## Model

Powered by OpenRouter (OpenAI-compatible). Set `OPENROUTER_API_KEY` and `OPENROUTER_MODEL` in `.env` (default `nvidia/nemotron-550b`). Synthetic data only — no real client information.
