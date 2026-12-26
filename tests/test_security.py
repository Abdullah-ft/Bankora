"""Tests the protection of the web server: limits, daily caps, the key of the website, headers, logs. Offline: no model, no database, no keys.

    python -m tests.test_security
"""
import json
import logging
import os
import sys
from types import SimpleNamespace

from fastapi.testclient import TestClient

import db
import llm
import router
import settings
from api import guard, logs, main

NAMES = ("BANKORA_PROXY_KEY", "BANKORA_DOCS", "BANKORA_SHARED", "BANKORA_DAY_VISITOR", "BANKORA_DAY_CALLS")
HOME = ("127.0.0.1", 50000)
STATE = {"reply": "ok", "sections": [], "language": "en", "route": "fee", "pending": None, "log": ["understand, gemini-3.5-flash-lite (gemini): ok, 1.0 s, 900 tokens"]}
KEY = "a-made-up-key-for-this-test"
failed = done = 0


def show(ok, text, problem=""):
    global failed, done
    done += 1
    failed += not ok
    print(f"[{'PASS' if ok else 'FAIL'}] {text}" + (f": {str(problem)[:400]}" if problem and not ok else ""), flush=True)


class Lines(logging.Handler):
    """Catches what the server writes to its log"""
    def __init__(self):
        super().__init__()
        self.lines = []

    def emit(self, record):
        self.lines.append(self.format(record))


class Setup:
    """A server with these settings, a router that answers at once, and its log"""
    def __init__(self, reply=lambda text, chat: STATE, client=HOME, **values):
        self.values, self.reply, self.client = values, reply, client

    def __enter__(self):
        self.old = {name: os.environ.pop(name, None) for name in NAMES}
        os.environ.update({k: str(v) for k, v in self.values.items()})
        self.router, router.reply, self.asks, main.ask = router.reply, self.reply, main.ask, lambda sql: [{"ok": 1}]
        self.catch = Lines()
        self.loggers = [logging.getLogger(n) for n in ("bankora", "uvicorn.error", "uvicorn.access", "")]
        for one in self.loggers:
            one.addHandler(self.catch)
        main.limits(main.app)
        main.conversations(main.app)
        return SimpleNamespace(client=TestClient(main.app, client=self.client, raise_server_exceptions=False), log=self.log, text=lambda: "\n".join(self.catch.lines))

    def log(self):
        return [json.loads(line) for line in self.catch.lines if line.startswith("{")]

    def __exit__(self, *_):
        for one in self.loggers:
            one.removeHandler(self.catch)
        router.reply, main.ask = self.router, self.asks
        for name in NAMES:
            os.environ.pop(name, None)
        os.environ.update({k: v for k, v in self.old.items() if v is not None})
        main.limits(main.app)
        main.conversations(main.app)


def ask(client, message="HBL cheque book fee?", **more):
    return client.post("/chat", json={"message": message}, **more)


def test_limits():
    for method, path, most in (("POST", "/chat/new", main.LIGHT), ("GET", "/health", main.LIGHT), ("GET", "/no-such-page", main.LIGHT), ("GET", "/calculator/nothing", main.SUMS)):
        with Setup() as s:
            codes = [s.client.request(method, path).status_code for _ in range(most + 1)]
            last = s.client.request(method, path)
            show(429 not in codes[:-1] and codes[-1] == 429 and 0 < int(last.headers["retry-after"]) <= 61 and set(last.json()["message"]) == {"en", "ur"}, f"{method} {path}: at most {most} in a minute", codes[-3:])
            show(ask(s.client).status_code == 200, "    and the chat has its own limit")
    with Setup() as s:
        codes = [s.client.post("/chat", json={}).status_code for _ in range(guard.PER_MINUTE + 1)]
        show(codes[-1] == 429, "requests that can not be read count too", codes)
    asked = []
    with Setup(lambda text, chat: asked.append(text) or STATE, BANKORA_DAY_VISITOR=3) as s:
        answers = [ask(s.client) for _ in range(4)]
        show([a.status_code for a in answers] == [200, 200, 200, 429] and answers[3].json()["error"] == "daily" and answers[3].json()["message"]["ur"] and len(asked) == 3, "chat: a limit for one visitor in a day", answers[3].text)
        show(int(answers[3].headers["retry-after"]) > 0 and ask(s.client, headers={"x-bankora-visitor": "9.9.9.9"}).status_code == 200, "    another visitor can still ask")
        show(s.client.get("/calculator/nothing").status_code == 404, "    and the calculator still works")
    with Setup():
        waits = [main.app.state.day.wait("a") for _ in range(51)]
        show(not any(waits[:50]) and waits[50] > 0, "    50 messages if BANKORA_DAY_VISITOR is not set", waits[-2:])
    now = [0.0]
    day = guard.Rate(lambda: now[0], most=1, seconds=main.DAY)
    first, second = day.wait("a"), day.wait("a")
    now[0] = 3600
    later = day.wait("a")
    now[0] = main.DAY + 1
    show(not first and second > 86000 and 82000 < later < 83000 and not day.wait("a"), "    it ends after a day, not after a minute", (first, second, later))
    show(main.short("2001:db8:1:2:3:4:5:6") == main.short("2001:db8:1:2::9") != main.short("2001:db8:1:3::9") and main.short("::ffff:1.2.3.4") == "1.2.3.4" and main.short("nonsense; drop") == "unknown",
         "an IPv6 visitor is one network, because one home has very many addresses")


def test_model_cap():
    """The cap counts real requests to the models, not messages"""
    sent, post, key = [], llm.httpx.post, llm._key
    good = SimpleNamespace(status_code=200, json=lambda: {"choices": [{"message": {"content": "hello"}, "finish_reason": "stop"}], "usage": {"total_tokens": 5}})
    llm.httpx.post = lambda *a, **k: sent.append(a) or good
    llm._key = lambda at: "x"
    try:
        with Setup(BANKORA_DAY_CALLS=2):
            got = [llm.complete("s", "u") for _ in range(3)]
            show([g[0] for g in got] == ["hello", "hello", None] and len(sent) == 2, "after the cap of the day no model is asked", got)
            show(llm.unanswered([f"understand, {line}" for line in got[2][1]]) == "limit", "    and the visitor reads that the limit is reached", got[2][1])
        with Setup():
            show(llm.complete("s", "u")[0] == "hello", "    new counters start at zero")
        old, llm.before = llm.before, None
        show(llm.complete("s", "u")[0] == "hello", "    the chat in the terminal has no cap")
        llm.before = old
    finally:
        llm.httpx.post, llm._key = post, key


def test_shared():
    """The same counting in the database, for more than one server"""
    calls = []

    def take(name, who, most, seconds):
        calls.append((name, who, most, seconds))
        return 7
    rate = guard.Rate(most=5, seconds=60, name="chat", store=take)
    show(rate.wait("9.9.9.9") == 7 and calls[0][0] == "chat" and calls[0][2:] == (5, 60), "with a store, the store counts", calls)
    show("9.9.9.9" not in str(calls) and len(calls[0][1]) >= 32, "    and it gets no address, only a code made from it", calls)
    broken = guard.Rate(most=1, seconds=60, name="chat", store=lambda *_: 1 / 0)
    show(broken.wait("a") == 0 and broken.wait("a") > 0, "    if the store fails, the memory counts")
    with Setup():
        show(main.app.state.rate.store is None, "the store is off unless BANKORA_SHARED is set")
    with Setup(BANKORA_SHARED=1):
        show(main.app.state.rate.store and main.app.state.day.store and main.app.state.calls.store, "    then all limits use it")
        run = guard.db.run
        guard.db.run = lambda work: work(SimpleNamespace(execute=lambda sql, values: SimpleNamespace(fetchone=lambda: {"wait": 3} if "api_take(" in sql and len(values) == 4 else None)))
        try:
            got = guard.take("chat", "x", 10, 60)
        finally:
            guard.db.run = run
        show(got == 3, "    through the function api_take of the database", got)


def test_body():
    asked = []
    with Setup(lambda text, chat: asked.append(text) or STATE) as s:
        big = s.client.post("/chat", json={"message": "x" * main.MAX_BODY})
        show(big.status_code == 413 and big.json()["message"]["ur"], "a body that is too large is refused", big.text)
        parts = s.client.post("/calculator", content=(b"x" * 5000 for _ in range(20)), headers={"content-type": "application/json"})
        show(parts.status_code == 413, "    also if it does not say its size", parts.status_code)
        show(ask(s.client, "x" * (main.MAX_LENGTH + 1)).status_code == 422 and not asked, "a message that is too long is refused")
        show(ask(s.client, "ي" * main.MAX_LENGTH).status_code == 200, "a message of the greatest length in Urdu letters fits")
        show(s.client.post("/chat", content=b'{"message": "HBL"}', headers={"content-type": "text/plain"}).status_code in (415, 422), "a body that is not JSON is refused")


def test_key():
    with Setup(client=("8.8.8.8", 1)) as s:
        show(ask(s.client).status_code == 403, "without a key set, only this computer is served")
    with Setup() as s:
        show(ask(s.client).status_code == 200, "    and this computer is")
    with Setup(client=("8.8.8.8", 1), BANKORA_PROXY_KEY=KEY) as s:
        refused = [ask(s.client).status_code, ask(s.client, headers={"x-bankora-key": "wrong"}).status_code, ask(s.client, headers={"x-bankora-key": "\u00fc".encode()}).status_code, s.client.get("/calculator/options").status_code]
        show(refused == [403] * 4, "with a key set, nobody is served without it", refused)
        show(ask(s.client, headers={"x-bankora-key": KEY}).status_code == 200, "    the website is")
        show(KEY not in s.text() and "wrong" not in s.text(), "    no key in the log")
        s.client.headers["x-bankora-key"] = KEY
        codes = [ask(s.client, headers={"x-bankora-visitor": f"9.9.9.{n}"}).status_code for n in range(guard.PER_MINUTE + 2)]
        show(set(codes) == {200}, "    the website tells which visitor asks, so visitors have their own limits", codes)
        codes = [s.client.post("/chat/new", headers={"x-forwarded-for": f"7.7.7.{n}"}).status_code for n in range(main.LIGHT + 1)]
        show(codes[-1] == 429, "    X-Forwarded-For, which anyone can write, is not used", codes[-2:])
    with Setup(BANKORA_PROXY_KEY=KEY) as s:
        show(ask(s.client).status_code == 403, "    then this computer needs it too")


def test_headers():
    with Setup() as s:
        for name, answer in (("an answer", ask(s.client)), ("an error", ask(s.client, "")), ("a page that does not exist", s.client.get("/nothing")), ("a body that is too large", s.client.post("/chat", content=b"x" * 50000))):
            h = answer.headers
            show(h.get("x-content-type-options") == "nosniff" and h.get("cache-control") == "no-store" and "default-src 'none'" in h.get("content-security-policy", "") and h.get("x-frame-options") == "DENY"
                 and h.get("referrer-policy") == "no-referrer" and h.get("strict-transport-security"), f"{name} has the security headers", dict(h))
        answers = [ask(s.client, headers={"origin": "https://other.example"}), s.client.options("/chat", headers={"origin": "https://other.example", "access-control-request-method": "POST"})]
        show(not any(k.startswith("access-control") for a in answers for k in a.headers) and answers[1].status_code == 405, "no other website may read the API in a browser (CORS)", [dict(a.headers) for a in answers])
        show([s.client.get(p).status_code for p in ("/docs", "/redoc", "/openapi.json")] == [404] * 3, "the API docs are off")
        show("title" not in s.client.get("/nothing").text and s.client.get("/nothing").json()["message"]["ur"], "a page that does not exist: a clear message", s.client.get("/nothing").text)
        show(s.client.get("/chat").status_code == 405 and s.client.get("/chat").json()["message"]["en"], "a wrong method too", s.client.get("/chat").text)
    with Setup(BANKORA_DOCS=1):
        show(main.docs()["openapi_url"] and main.docs()["docs_url"], "the docs can be switched on for work on this computer")
    with Setup():
        show(not any(main.docs().values()), "    and are off by default")


def test_logs():
    private = "My CNIC is 42101-1234567-1 and my name is Kashif"
    with Setup() as s:
        answer = ask(s.client, private, headers={"x-bankora-visitor": "9.9.9.9"})
        line = s.log()[-1]
        show(answer.status_code == 200 and len(s.log()) == 1 and {"time", "id", "method", "route", "status", "ms"} <= set(line) and (line["route"], line["status"], line["method"]) == ("/chat", 200, "POST"), "one line for a request, with time, route, status and duration", s.text())
        show(line.get("model") == ["gemini-3.5-flash-lite"] and line.get("topic") == "fee", "    with the model that answered", line)
        show(not any(x in s.text() for x in ("42101", "Kashif", "9.9.9.9", "127.0.0.1", s.client.cookies.get(main.COOKIE))), "    without the message, the address or the cookie", s.text())
        show(answer.headers.get("x-request-id") == line["id"], "    its id is also in the answer")
        s.client.get("/calculator/42101-1234567-1?cnic=42101-1234567-1")
        show(s.log()[-1]["route"] == "other" and s.log()[-1]["status"] == 404 and "42101" not in s.text(), "an address that does not exist is not written down", s.log()[-1])
        s.client.post("/chat", json={"message": 42101})
        show(s.log()[-1].get("invalid") == "bad request", "a request that can not be read", s.log()[-1])
        [ask(s.client) for _ in range(guard.PER_MINUTE + 1)]
        show(s.log()[-1].get("blocked") == "too many" and s.log()[-1]["status"] == 429, "a blocked request, with the reason", s.log()[-1])
    secret = "postgresql://user:secret@server/db"

    def broken(*_):
        raise RuntimeError(secret)
    with Setup(broken) as s:
        answer = ask(s.client)
        show(answer.status_code == 500 and s.log()[-1].get("error") == "RuntimeError" and secret not in s.text() + answer.text, "an error: only its kind, never its text", s.text())
        main.app.state.day = SimpleNamespace(store=None, wait=broken)
        answer = ask(s.client)
        show(answer.status_code == 500 and answer.json()["message"]["en"] and answer.headers.get("x-content-type-options") and s.log()[-1].get("error") == "RuntimeError" and secret not in s.text() + answer.text and "Traceback" not in s.text(),
             "    also for an error that nobody expected", s.text())
    show(logging.getLogger("uvicorn.access").disabled, "the log of uvicorn, which has addresses, is off")

    kept, old = [], logs.db.run
    logs.db.run = lambda work: work(SimpleNamespace(execute=lambda sql, values: kept.append((sql, values))))
    try:
        with Setup() as s:
            ask(s.client)
            show(not kept, "nothing goes to the database unless BANKORA_SHARED is set")
        with Setup(BANKORA_SHARED=1) as s:
            main.limits(main.app, store=None)
            ask(s.client, private)
            show(len(kept) == 1 and "api_log_add(" in kept[0][0] and json.loads(kept[0][1][0]) == s.log()[-1], "with it, the same line goes to the database", kept)
            logs.db.run = broken
            s.client.cookies.clear()
            show(ask(s.client).status_code == 200 and secret not in s.text(), "    and a database that is down does not stop the answer", s.text())
            answer = ask(s.client)
            show(answer.status_code == 503 and answer.json()["error"] == "database" and secret not in s.text(), "    only a conversation that is stored there can not go on", answer.text)
            show(s.client.post("/chat/new").status_code == 200, "    and a new chat can begin", s.text())
    finally:
        logs.db.run = old


def test_database():
    """The connection must be encrypted"""
    old, seen, url = (db.psycopg.connect, db.load_dotenv, os.environ.get("SUPABASE_DB_URL")), [], "postgresql://u:p@example.invalid/db"
    db.psycopg.connect, db.load_dotenv = lambda url, **more: seen.append((url, more)), lambda *a, **k: None
    try:
        for given in (url, url + "?sslmode=verify-full", url + "?sslmode=prefer"):
            os.environ["SUPABASE_DB_URL"] = given
            db.connect()
    finally:
        db.psycopg.connect, db.load_dotenv = old[0], old[1]
        os.environ.pop("SUPABASE_DB_URL")
        if old[2]:
            os.environ["SUPABASE_DB_URL"] = old[2]
    show([m.get("sslmode") for _, m in seen] == ["require", "verify-full", "require"], "never without encryption, and a stricter setting stays", [m for _, m in seen])


def test_settings():
    with Setup(BANKORA_DAY_VISITOR="many", BANKORA_DOCS="0"):
        show(settings.number("BANKORA_DAY_VISITOR", 50) == 50 and not settings.on("BANKORA_DOCS"), "a setting that can not be read has the default")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    for test in (test_settings, test_limits, test_model_cap, test_shared, test_body, test_key, test_headers, test_logs, test_database):
        test()
    print(f"\n{done - failed} of {done} passed.")
    sys.stdout.flush()
    os._exit(bool(failed))
