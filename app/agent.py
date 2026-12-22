import json
import time

import httpx
from openai import OpenAI

from app import config, repos, tools

TODAY = "2026-12-07"

SYSTEM_PROMPT = f"""You help an Indian mutual fund distributor's team handle incoming client messages.
Today's date is {TODAY}. Use it when setting due dates.

Rules:
1. You never place orders, never promise or predict returns, never recommend funds, and never state NAVs or return figures.
2. Always call find_client first. If there is more than one plausible match, or none, do NOT guess. Call finish with intent "needs_clarification" and a summary of who the advisor should ask. Do not log interactions or create tasks in that case.
3. Otherwise: call get_client_summary, then log_interaction, then create_task with a sensible due date (today for high urgency, within 2 days for medium, within 5 for low), then draft_reply, then finish.
4. Draft replies are short, warm, plain English, 3 to 5 sentences. If the client asks for investment advice, the draft says their advisor will call them, and the task is high priority.

intents: sip_change, redemption_request, statement_request, kyc_update, complaint, new_lead, general_query, needs_clarification
urgency: low | medium | high
"""

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "find_client",
            "description": "Find a client by name, email, or phone (case-insensitive). Returns up to 5 matches.",
            "parameters": {
                "type": "object",
                "properties": {"query": {"type": "string"}},
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_client_summary",
            "description": "Get a client's profile, holdings, SIPs, recent transactions, and recent interactions.",
            "parameters": {
                "type": "object",
                "properties": {"client_id": {"type": "integer"}},
                "required": ["client_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "log_interaction",
            "description": "Log an interaction with a client.",
            "parameters": {
                "type": "object",
                "properties": {
                    "client_id": {"type": "integer"},
                    "channel": {"type": "string"},
                    "summary": {"type": "string"},
                },
                "required": ["client_id", "channel", "summary"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "create_task",
            "description": "Create a follow-up task for a client.",
            "parameters": {
                "type": "object",
                "properties": {
                    "client_id": {"type": "integer"},
                    "title": {"type": "string"},
                    "due_date": {"type": "string"},
                    "priority": {"type": "string"},
                },
                "required": ["client_id", "title", "due_date", "priority"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "draft_reply",
            "description": "Draft a reply to the client. Not sent until the advisor approves it.",
            "parameters": {
                "type": "object",
                "properties": {
                    "client_id": {"type": "integer"},
                    "text": {"type": "string"},
                },
                "required": ["client_id", "text"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "finish",
            "description": "Finish handling the message with a classification.",
            "parameters": {
                "type": "object",
                "properties": {
                    "intent": {
                        "type": "string",
                        "enum": [
                            "sip_change",
                            "redemption_request",
                            "statement_request",
                            "kyc_update",
                            "complaint",
                            "new_lead",
                            "general_query",
                            "needs_clarification",
                        ],
                    },
                    "urgency": {"type": "string", "enum": ["low", "medium", "high"]},
                    "summary": {"type": "string"},
                    "client_id": {"type": ["integer", "null"]},
                },
                "required": ["intent", "urgency", "summary", "client_id"],
            },
        },
    },
]

TOOL_FUNCS = {
    "find_client": tools.find_client,
    "get_client_summary": tools.get_client_summary,
    "log_interaction": tools.log_interaction,
    "create_task": tools.create_task,
    "draft_reply": tools.draft_reply,
}


def run_agent(account_id, channel, sender, text):
    if not config.OPENROUTER_API_KEY:
        return {
            "status": "new",
            "intent": None,
            "urgency": None,
            "client_id": None,
            "summary": "OPENROUTER_API_KEY is not set. Configure it and restart.",
            "draft": "",
            "agent_seconds": 0,
            "clarification": "Missing API key",
        }

    client = OpenAI(
        base_url=config.OPENROUTER_BASE_URL,
        api_key=config.OPENROUTER_API_KEY,
        timeout=httpx.Timeout(connect=10.0, read=60.0, write=30.0, pool=30.0),
    )
    start = time.time()
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": f"Message from {sender} ({channel}): {text}"},
    ]

    result = None
    last_draft = ""
    try:
        for _ in range(8):
            response = client.chat.completions.create(
                model=config.OPENROUTER_MODEL,
                messages=messages,
                tools=TOOLS,
                tool_choice="required",
            )
            choice = response.choices[0]
            msg = choice.message
            messages.append(msg)

            if not msg.tool_calls:
                break

            for call in msg.tool_calls:
                name = call.function.name
                args = json.loads(call.function.arguments or "{}")
                if name == "finish":
                    result = args
                    break
                func = TOOL_FUNCS[name]
                # Inject account_id server-side; the LLM never supplies it.
                if name in ("find_client", "get_client_summary", "log_interaction", "create_task"):
                    args = {"account_id": account_id, **args}
                output = func(**args)
                if name == "draft_reply":
                    last_draft = output.get("draft", "")
                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": call.id,
                        "name": name,
                        "content": json.dumps(output, default=str),
                    }
                )
            if result is not None:
                break
    except Exception as exc:  # keep the server alive; UI shows the error  # noqa: BLE001
        return {
            "status": "new",
            "intent": None,
            "urgency": None,
            "client_id": None,
            "summary": f"Agent error: {exc}",
            "draft": "",
            "agent_seconds": round(time.time() - start, 2),
            "clarification": str(exc),
        }

    agent_seconds = round(time.time() - start, 2)

    status = (
        "processed"
        if result and result["intent"] != "needs_clarification"
        else "needs_clarification"
    )
    repos.audit.write_audit(
        account_id,
        f"account:{account_id}",
        "agent_finish",
        "message",
        result.get("client_id") if result else None,
        {
            "intent": result["intent"] if result else "needs_clarification",
            "urgency": result["urgency"] if result else "low",
            "status": status,
            "agent_seconds": agent_seconds,
        },
    )

    if result is None:
        return {
            "status": "needs_clarification",
            "intent": "needs_clarification",
            "urgency": "low",
            "client_id": None,
            "summary": "The agent could not classify the message within the step limit.",
            "draft": "",
            "agent_seconds": agent_seconds,
            "clarification": "Step limit reached",
        }

    return {
        "status": status,
        "intent": result["intent"],
        "urgency": result["urgency"],
        "client_id": result.get("client_id"),
        "summary": result.get("summary", ""),
        "draft": last_draft if result["intent"] != "needs_clarification" else "",
        "agent_seconds": agent_seconds,
        "clarification": result.get("summary") if result["intent"] == "needs_clarification" else None,
    }
