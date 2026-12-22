from datetime import UTC, datetime, timedelta

from app import repos

NOW = datetime.now(UTC).replace(tzinfo=None)


def _parse(value):
    if not value:
        return None
    try:
        return datetime.strptime(value[:10], "%Y-%m-%d")
    except (ValueError, TypeError):
        return None


def score_client(account_id, client_id):
    profile = repos.clients.get_client(account_id, client_id)
    if not profile:
        return None
    summary = repos.clients.get_client_summary(account_id, client_id)
    score = 0
    reasons = []

    holdings_value = sum(h["current_value"] for h in summary["holdings"])

    for sip in summary["sips"]:
        if sip["status"] == "stopped":
            score += 3
            reasons.append(f"SIP '{sip['fund_name']}' stopped")
            break
    for sip in summary["sips"]:
        if sip["failed_count"] >= 2:
            score += 3
            reasons.append(f"SIP '{sip['fund_name']}' has {sip['failed_count']} failures")
            break

    ninety_days_ago = NOW - timedelta(days=90)
    recent_redemptions = [
        t for t in summary["transactions"]
        if t["type"] == "redemption" and _parse(t["date"]) and _parse(t["date"]) >= ninety_days_ago
    ]
    redemption_total = sum(t["amount"] for t in recent_redemptions)
    if holdings_value > 0 and redemption_total > 0.30 * holdings_value:
        score += 3
        reasons.append(f"Redemptions {redemption_total:.0f} exceed 30% of holdings {holdings_value:.0f} in last 90 days")

    sixty_days_ago = NOW - timedelta(days=60)
    recent_interactions = [
        i for i in summary["interactions"]
        if _parse(i["created_at"]) and _parse(i["created_at"]) >= sixty_days_ago
    ]
    if not recent_interactions:
        score += 2
        reasons.append("No interaction in last 60 days")

    thirty_days_ago = NOW - timedelta(days=30)
    recent_complaints = [
        m for m in repos.messages.get_messages(account_id)
        if m["client_id"] == client_id
        and m["intent"] == "complaint"
        and m["created_at"]
        and _parse(m["created_at"]) and _parse(m["created_at"]) >= thirty_days_ago
    ]
    if recent_complaints:
        score += 2
        reasons.append("Complaint in last 30 days")

    if score <= 1:
        label = "low"
    elif score <= 4:
        label = "medium"
    else:
        label = "high"

    return {"score": score, "label": label, "reasons": reasons}


def score_all(account_id):
    clients = repos.clients.get_clients(account_id)
    results = []
    for c in clients:
        r = score_client(account_id, c["id"])
        if r:
            results.append({**c, **r})
    results.sort(key=lambda x: x["score"], reverse=True)
    return results
