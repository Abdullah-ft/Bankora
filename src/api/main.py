"""The web server for the chat. It calls the same router as chat.py and has no fee logic of its own.

    .venv/Scripts/python -m uvicorn api.main:app --app-dir src --port 8000      # then http://localhost:8000/docs

POST /chat {"message": "..."}   the answer. The conversation is in a cookie, so follow-up questions work
POST /chat/new                  forgets the conversation
GET  /health                    is the search model loaded, does the database answer
Run only one process (no --workers): the conversations are in its memory.
"""
import asyncio
import logging
import os
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager

os.environ.setdefault("HF_HUB_DISABLE_PROGRESS_BARS", "1")  # before the search model is imported
os.environ.setdefault("TQDM_DISABLE", "1")

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

import llm
import router
import search
from api.guard import AT_ONCE, Conversations, Rate
from db import ask

COOKIE = "bankora_chat"
MAX_LENGTH = 1000   # characters of a message
TIMEOUT = 90        # seconds for one answer
OWN = {"127.0.0.1", "::1"}  # the website runs next to this server and tells the address of the visitor
log = logging.getLogger("uvicorn.error")

# What the visitor reads. The text of an error can name the server or a key, so it is never sent.
MESSAGES = {
    "empty": {"en": "Please type a question.", "ur": "Apna sawal likhein."},
    "too long": {"en": f"The message is too long. Please use at most {MAX_LENGTH} characters.", "ur": f"Message bohat lamba hai. Zyada se zyada {MAX_LENGTH} characters likhein."},
    "bad request": {"en": "The request could not be read.", "ur": "Request parhi nahi ja saki."},
    "too many": {"en": "Too many messages. Please try again in {seconds} seconds.", "ur": "Bohat zyada messages. {seconds} seconds baad dobara koshish karein."},
    "one at a time": {"en": "The last question is still being answered. Please wait.", "ur": "Pichle sawal ka jawab abhi aa raha hai. Thora intezar karein."},
    "busy": {"en": "Many people are asking at the moment. Please try again in a minute.", "ur": "Is waqt bohat log pooch rahe hain. Ek minute baad dobara koshish karein."},
    "timeout": {"en": "The answer took too long. Please try again.", "ur": "Jawab mein bohat waqt laga. Dobara koshish karein."},
    "database": {"en": "The fee data can not be reached at the moment. Please try again later.", "ur": "Fees ka data is waqt nahi mil raha. Baad mein dobara koshish karein."},
    "error": {"en": "Something went wrong. Please try again.", "ur": "Kuch ghalat ho gaya. Dobara koshish karein."},
    # sent together with an answer
    "limit": {"en": "The language models have reached their limit. This is a simpler answer. Fees still come from the bank lists.",
              "ur": "Language models ki limit poori ho gayi hai. Yeh sada jawab hai. Fees phir bhi bank ki list se hain."},
    "failed": {"en": "The language models did not answer. This is a simpler answer. Fees still come from the bank lists.",
               "ur": "Language models ne jawab nahi diya. Yeh sada jawab hai. Fees phir bhi bank ki list se hain."},
}


class Message(BaseModel):
    message: str = Field(examples=["What does HBL charge for a cheque book?"])


def forget(chat):
    router.app().checkpointer.delete_thread(chat)


def problem(status, why, headers=None, **values):
    text = {language: m.format(**values) for language, m in MESSAGES[why].items()}
    return JSONResponse({"error": why, "message": text}, status, headers)


def database_answers():
    try:
        ask("select 1 as ok")
        return True
    except Exception:
        return False


def _load():
    """The model and the lists that the first question needs"""
    search.embed(["ready"])
    try:
        router.service_groups()
    except Exception as e:  # the server starts all the same, and /health says it
        log.warning("The database does not answer (%s)", type(e).__name__)


@asynccontextmanager
async def lifespan(app):
    began = time.time()
    await asyncio.to_thread(_load)
    log.info("The search model is loaded (%.0f s)", time.time() - began)
    yield
    app.state.pool.shutdown(wait=False, cancel_futures=True)


app = FastAPI(title="Bankora", lifespan=lifespan)
app.state.conversations = Conversations(forget)
app.state.rate = Rate()
app.state.pool = ThreadPoolExecutor(AT_ONCE, "answer")


@app.exception_handler(RequestValidationError)
async def _unreadable(request, error):
    return problem(422, "bad request")


def visitor(request):
    """The address of the visitor. X-Forwarded-For counts only if the website on this computer sends it; its last entry is the one that the website adds."""
    address = request.client.host if request.client else "unknown"
    forwarded = request.headers.get("x-forwarded-for", "").split(",")[-1].strip()
    return forwarded if forwarded and address in OWN else address


def _remember(response, request, chat):
    secure = request.url.scheme == "https" or request.headers.get("x-forwarded-proto") == "https"
    response.set_cookie(COOKIE, chat, httponly=True, samesite="lax", secure=secure, path="/")
    return response


@app.get("/health")
async def health():
    database = await asyncio.to_thread(database_answers)
    return JSONResponse({"ready": database, "model": True, "database": database}, 200 if database else 503)


@app.post("/chat/new")
async def new_chat(request: Request):
    app.state.conversations.close(request.cookies.get(COOKIE))
    response = JSONResponse({"ok": True})
    response.delete_cookie(COOKIE, path="/")
    return response


@app.post("/chat")
async def chat(body: Message, request: Request):
    text = body.message.strip()
    if not text:
        return problem(422, "empty")
    if len(text) > MAX_LENGTH:
        return problem(422, "too long")
    seconds = app.state.rate.wait(visitor(request))
    if seconds:
        return problem(429, "too many", {"Retry-After": str(seconds)}, seconds=seconds)

    conversations, old = app.state.conversations, request.cookies.get(COOKIE)
    chat_id, new = conversations.open(old)
    why = conversations.start(chat_id)
    if why:
        return problem(409 if why == "one at a time" else 503, why)
    began = time.time()

    def work():
        try:
            return router.reply(text, chat_id)
        finally:  # also after a timeout: only then can the next message of this conversation be answered
            conversations.done(chat_id)

    job = app.state.pool.submit(work)
    try:
        state = await asyncio.wait_for(asyncio.shield(asyncio.wrap_future(job)), TIMEOUT)
    except asyncio.TimeoutError:
        if job.cancel():  # it had not even begun
            conversations.done(chat_id)
        log.warning("chat: timeout")
        return _remember(problem(504, "timeout"), request, chat_id)
    except Exception as e:
        log.warning("chat: %s", type(e).__name__)
        down = not await asyncio.to_thread(database_answers)
        return _remember(problem(503, "database") if down else problem(500, "error"), request, chat_id)

    lost = llm.unanswered(state["log"])
    models = [line.split(", ", 1)[1].split(" (")[0] for line in state["log"] if ": ok" in line]
    log.info("chat: %s, %.1f s, %s", state["route"], time.time() - began, ", ".join(models) or f"no model ({lost})")  # never the message itself
    return _remember(JSONResponse({
        "reply": state["reply"], "sections": state["sections"], "language": state["language"], "route": state["route"],
        "question": bool(state.get("pending")), "status": "simple" if lost else "ok", "notice": MESSAGES[lost] if lost else None,
        "new_conversation": new, "expired": new and bool(old)}), request, chat_id)
