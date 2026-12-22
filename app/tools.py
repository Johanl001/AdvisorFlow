from app import repos


def find_client(account_id, query):
    matches = repos.clients.find_clients(account_id, query)
    return {
        "matches": [{"id": m["id"], "name": m["name"]} for m in matches],
        "count": len(matches),
    }


def get_client_summary(account_id, client_id):
    return repos.clients.get_client_summary(account_id, client_id)


def log_interaction(account_id, client_id, channel, summary):
    repos.messages.log_interaction(account_id, client_id, channel, summary)
    return {"logged": True}


def create_task(account_id, client_id, title, due_date, priority):
    repos.messages.create_task(account_id, client_id, title, due_date, priority)
    return {"created": True}


def draft_reply(client_id, text):
    return {"draft": text}
