from starlette.applications import Starlette
from starlette.routing import Route, Mount
from starlette.staticfiles import StaticFiles
from starlette.requests import Request
from starlette.responses import JSONResponse, HTMLResponse

from app import db, agent, churn


async def index(request: Request):
    with open("static/index.html", encoding="utf-8") as f:
        return HTMLResponse(f.read())


async def post_message(request: Request):
    body = await request.json()
    channel = body.get("channel", "whatsapp")
    sender = body.get("sender", "")
    text = body.get("text", "")
    msg_id = db.create_message(channel, sender, text, "new", None, None, None, None, None, 0)
    result = agent.run_agent(channel, sender, text)
    db.set_message_result(
        msg_id,
        result["intent"],
        result["urgency"],
        result["client_id"],
        result["summary"],
        result["draft"],
        result["agent_seconds"],
        result["status"],
    )
    return JSONResponse(db.get_message(msg_id))


async def messages(request: Request):
    if request.method == "POST":
        return await post_message(request)
    return await list_messages(request)


async def approve_message_route(request: Request):
    body = await request.json()
    message_id = request.path_params["message_id"]
    review_seconds = body.get("review_seconds", 0)
    draft_reply = body.get("draft_reply", "")
    db.approve_message(message_id, review_seconds, draft_reply)
    return JSONResponse(db.get_message(message_id))


async def list_clients(request: Request):
    return JSONResponse(churn.score_all())


async def get_client(request: Request):
    return JSONResponse(db.get_client_summary(request.path_params["client_id"]))


async def get_churn(request: Request):
    return JSONResponse(churn.score_all())


async def get_tasks(request: Request):
    return JSONResponse(db.get_open_tasks())


async def get_stats(request: Request):
    return JSONResponse(db.get_stats())


async def reset(request: Request):
    db.reset_db()
    return JSONResponse({"ok": True})


routes = [
    Route("/", index, methods=["GET"]),
    Route("/api/messages", messages, methods=["GET", "POST"]),
    Route("/api/messages/{message_id:int}/approve", approve_message_route, methods=["POST"]),
    Route("/api/clients", list_clients, methods=["GET"]),
    Route("/api/clients/{client_id:int}", get_client, methods=["GET"]),
    Route("/api/churn", get_churn, methods=["GET"]),
    Route("/api/tasks", get_tasks, methods=["GET"]),
    Route("/api/stats", get_stats, methods=["GET"]),
    Route("/api/reset", reset, methods=["POST"]),
    Mount("/static", app=StaticFiles(directory="static"), name="static"),
]

# Create and seed the database on first start.
db.init_db()

app = Starlette(routes=routes)
