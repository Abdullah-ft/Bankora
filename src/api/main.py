"""The web server for the chat. It calls the same router as chat.py and has no fee logic of its own.

    .venv/Scripts/python -m uvicorn api.main:app --app-dir src --port 8000      # then http://localhost:8000/docs

POST /chat {"message": "..."}   the answer. The conversation is in a cookie, so follow-up questions work
POST /chat/new                  forgets the conversation
GET  /calculator/options        the banks, accounts and cards of the yearly cost calculator
POST /calculator {"account": "ubl-asaan", ...}   what the account costs in a year, line by line. No language model
POST /calculator/compare {"choices": [{"account": ..., "card": ...}, ...], ...}   the same for two or three accounts, next to each other
POST /calculator/balance {"choices": [...], ...}   from which average balances the costs change, so that the page asks only then
GET  /calculator/abroad         the fee of each bank for a debit card payment abroad
POST /calculator/abroad {"amount": 30000, "filer": true, "region": "Punjab"}   what one such payment costs extra at each bank. Dollars: "currency": "USD" and "rate"
GET  /calculator/abroad/rate    rupees for one dollar, with the date, or null if the source does not answer
GET  /health                    is the search model loaded, does the database answer
Run only one process (no --workers): the conversations are in its memory.
"""
import asyncio
import logging
import os
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from typing import Literal

os.environ.setdefault("HF_HUB_DISABLE_PROGRESS_BARS", "1")  # before the search model is imported
os.environ.setdefault("TQDM_DISABLE", "1")

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

import account_compare
import calculator
import card_abroad
import exchange
import llm
import router
import search
from api.guard import AT_ONCE, Conversations, Rate
from db import ask, remember

COOKIE = "bankora_chat"
MAX_LENGTH = 1000   # characters of a message
TIMEOUT = 90        # seconds for one answer
SUMS = 60           # calculations of one visitor in a minute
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
    # the calculator
    "too many sums": {"en": "Too many calculations. Please try again in {seconds} seconds.", "ur": "Bohat zyada calculations. {seconds} seconds baad dobara koshish karein."},
    "account": {"en": "Please choose an account from the list.", "ur": "List mein se account chunein."},
    "card": {"en": "Please choose a card of this account, or no card.", "ur": "Is account ka card chunein, ya koi card nahi."},
    "new card": {"en": "Please choose which card is new.", "ur": "Kaunsa card naya hai, woh chunein."},
    "atm": {"en": "Cash from an ATM needs a card. Please choose a card.", "ur": "ATM se cash ke liye card chahiye. Card chunein."},
    "leaves": {"en": "Please give the number of leaves in one cheque book.", "ur": "Aik cheque book mein kitne leaves hain, woh likhein."},
    "transfers": {"en": "Please give both the number of transfers and the total amount in a month.", "ur": "Mahine ke transfers ki tadaad aur kul amount, dono likhein."},
    "number": {"en": "One of the numbers can not be used. Please use a whole number that is not below zero and not too large.", "ur": "Aik number theek nahi. Zero ya us se bara, munasib number likhein."},
    "how many": {"en": "Please choose 2 or 3 accounts.", "ur": "2 ya 3 accounts chunein."},
    "same account": {"en": "Please choose different accounts.", "ur": "Alag alag accounts chunein."},
    "type": {"en": "Please choose accounts of the same type.", "ur": "Aik hi qism ke accounts chunein."},
    # the card payment abroad
    "payment amount": {"en": "Please type an amount in rupees that is above zero and not too large.", "ur": "Rupees mein amount likhein, zero se zyada aur munasib."},
    "dollar amount": {"en": "Please type an amount in dollars that is above zero and not too large.", "ur": "Dollars mein amount likhein, zero se zyada aur munasib."},
    "exchange rate": {"en": "Please type the exchange rate: how many rupees one dollar costs.", "ur": "Exchange rate likhein: aik dollar kitne rupees ka hai."},
    "currency": {"en": "Please choose rupees or US dollars.", "ur": "Rupees ya US dollars chunein."},
    "filer": {"en": "Please choose if you are a tax filer.", "ur": "Chunein ke aap tax filer hain ya nahi."},
    "region": {"en": "Please choose a province from the list.", "ur": "List mein se province chunein."},
    "out of date": {"en": "There are no fees and taxes for this day in the data.", "ur": "Is din ki fees aur tax data mein nahi hain."},
    # sent together with an answer
    "limit": {"en": "The language models have reached their limit. This is a simpler answer. Fees still come from the bank lists.",
              "ur": "Language models ki limit poori ho gayi hai. Yeh sada jawab hai. Fees phir bhi bank ki list se hain."},
    "failed": {"en": "The language models did not answer. This is a simpler answer. Fees still come from the bank lists.",
               "ur": "Language models ne jawab nahi diya. Yeh sada jawab hai. Fees phir bhi bank ki list se hain."},
}


class Message(BaseModel):
    message: str = Field(examples=["What does HBL charge for a cheque book?"])


class Choice(BaseModel):
    account: str = Field(max_length=60, examples=["ubl-asaan"])
    card: str | None = Field(None, max_length=100, examples=["UBL PayPak Debit Card"], description="a card from /calculator/options, or null for no card")


class Use(BaseModel):
    """What the visitor does. The amounts are in rupees."""
    new_card: bool = Field(False, description="the card is issued this year")
    sms: bool = True
    cheque_books: int = Field(0, description="in a year")
    leaves: int = Field(0, description="in one cheque book")
    atm_uses: int = Field(0, description="at ATMs of other banks, in a month")
    transfers: int = Field(0, description="to other banks, in a month")
    transfer_amount: float = Field(0, description="of all these transfers together, in a month")
    raast_transfers: int = Field(0, description="in a month")
    balance: float = Field(0, description="the average balance")
    language: Literal["en", "ur"] = "en"


class One(Choice, Use):
    """One account and its use"""


class Several(Use):
    """Some accounts with the same use"""
    choices: list[Choice] = Field(max_length=10)


class Payment(BaseModel):
    """One debit card payment on a foreign website or in a foreign shop"""
    amount: float = Field(description="in the currency below")
    currency: Literal["PKR", "USD"] = "PKR"
    rate: float | None = Field(None, description="rupees for one dollar, only for USD")
    filer: bool
    region: str | None = Field(None, max_length=40, description="a province from GET /calculator/abroad, or null for the default")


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
    search.load()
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
app.state.sums = Rate(most=SUMS)
app.state.pool = ThreadPoolExecutor(AT_ONCE, "answer")


@app.exception_handler(RequestValidationError)
async def _unreadable(request, error):
    if request.url.path == "/calculator/abroad":
        fields = {e["loc"][-1] for e in error.errors()}
        amount = "dollar amount" if isinstance(error.body, dict) and error.body.get("currency") == "USD" else "payment amount"
        order = (("currency", "currency"), ("amount", amount), ("rate", "exchange rate"), ("filer", "filer"), ("region", "region"))
        return problem(422, next((why for field, why in order if field in fields), "bad request"))
    numbers = request.url.path.startswith("/calculator") and all(e["loc"][-1] in calculator.LIMITS for e in error.errors())
    return problem(422, "number" if numbers else "bad request")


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


async def _calculated(request, work):
    """The result of work() in the database thread, or what went wrong"""
    seconds = app.state.sums.wait(visitor(request))
    if seconds:
        return problem(429, "too many sums", {"Retry-After": str(seconds)}, seconds=seconds)

    def all_at_once():
        with remember():  # the same rows are needed several times
            return work()

    try:
        return JSONResponse(jsonable_encoder(await asyncio.to_thread(all_at_once)))
    except calculator.Wrong as e:
        return problem(422, e.args[0])
    except Exception as e:
        log.warning("calculator: %s", type(e).__name__)
        down = not await asyncio.to_thread(database_answers)
        return problem(503, "database") if down else problem(500, "error")


@app.get("/calculator/options")
async def calculator_options(request: Request):
    return await _calculated(request, account_compare.options)


@app.post("/calculator")
async def calculate(body: One, request: Request):
    return await _calculated(request, lambda: calculator.calculate(**body.model_dump()))


@app.post("/calculator/compare")
async def compare_accounts(body: Several, request: Request):
    return await _calculated(request, lambda: account_compare.compare(**body.model_dump()))


@app.post("/calculator/balance")
async def balance_limits(body: Several, request: Request):
    return await _calculated(request, lambda: {"limits": account_compare.balance_limits(**body.model_dump())})


@app.get("/calculator/abroad")
async def abroad_rates(request: Request):
    return await _calculated(request, card_abroad.rates)


@app.post("/calculator/abroad")
async def abroad_payment(body: Payment, request: Request):
    return await _calculated(request, lambda: card_abroad.payment(**body.model_dump()))


@app.get("/calculator/abroad/rate")
async def abroad_dollar(request: Request):
    return await _calculated(request, exchange.dollar.get)
