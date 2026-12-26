"""Tests the web server with fake language models and the real database. Read only.

    python src/test_api.py
"""
import json
import os
import re
import sys
import threading
import time
from types import SimpleNamespace

from dotenv import dotenv_values
from fastapi.testclient import TestClient

import calculator
import card_abroad
import exchange
import llm
import router
import search
from api import guard, main
from db import ROOT
from test_router import Fake, turn

failed = done = 0
HOME = ("127.0.0.1", 50000)  # without a key in the settings, only this computer is served
HBL = turn("fee", services=["cheque book"], banks=["HBL"])
COST = turn("cost", banks=["Allied"], card="debit card", amount=10000)
seen = []  # every answer of the server, for the search for keys


def show(ok, text, problem=""):
    global failed, done
    done += 1
    failed += not ok
    print(f"[{'PASS' if ok else 'FAIL'}] {text}" + (f": {problem}" if problem and not ok else ""), flush=True)


def fresh():
    """A new visitor without a conversation, and no messages counted yet"""
    main.limits(main.app)
    return TestClient(main.app, client=HOME, raise_server_exceptions=False)


def say(client, message, *items, **more):
    fake, old = Fake(*items), llm.complete
    llm.complete = fake
    try:
        answer = client.post("/chat", json={"message": message}, **more)
    finally:
        llm.complete = old
    seen.append(answer.text + str(answer.headers))
    return answer.status_code, answer.json(), answer


def kinds(body):
    return [s["kind"] for s in body["sections"]]


def test_answers():
    client = fresh()
    status, body, answer = say(client, "HBL cheque book fee?", HBL)
    fees = next((s for s in body["sections"] if s["kind"] == "fees"), None)
    row = fees and fees["tables"][0]["rows"][0]
    show(status == 200 and body["status"] == "ok" and body["notice"] is None and "PKR 40" in body["reply"], "a fee question is answered", str(body))
    show(row and row["fee"] == "PKR 40" and row["pdf_page"] == 18 and row["tax"].startswith("tax is extra in Sindh") and "50,000" in row["condition"]
         and fees["tables"][0]["bank"] == "HBL" and fees["tables"][0]["service"] == "cheque book", "the fee is also there as a table with its page", str(fees))
    show("\n".join(s["text"] for s in body["sections"]) == body["reply"], "the sections together are the reply")
    valid = next(s for s in body["sections"] if s["kind"] == "valid")["lists"][0]
    show(valid["valid"] == "1 January 2027 to 30 June 2027" and "HBL" in valid["source"], "with the source and the period of the fees", str(valid))
    cookie = answer.headers["set-cookie"]
    show("HttpOnly" in cookie and "SameSite=lax" in cookie and "Secure" not in cookie, "the conversation is in a cookie that scripts can not read", cookie)
    show("Secure" in say(fresh(), "HBL cheque book fee?", HBL, headers={"x-forwarded-proto": "https"})[2].headers["set-cookie"], "on https the cookie is only for https")

    client = fresh()
    body = say(client, "Total cost of a foreign purchase of 10000 with an Allied debit card?", COST)[1]
    cases = body["sections"][0].get("cases")
    show(not body["question"] and "question" not in kinds(body) and cases and len(cases[0]["rows"]) == 6 and body["new_conversation"], "missing details: a table with all cases, and no question", str(body))
    body = say(client, "Lahore", turn("cost", continues=True, region="Lahore"))[1]
    show("= PKR 572" in body["reply"] and "567.50" not in body["reply"] and not body["new_conversation"], "a follow-up answer is understood", str(body))
    body = say(client, "I don't know", turn("out_of_scope"))[1]
    cases = body["sections"][0].get("cases")
    show(cases and [(r["places"], r["tax_status"], r["total"]) for r in cases[0]["rows"]] == [(["Punjab"], "filer", "PKR 572"), (["Punjab"], "non-filer", "PKR 622")]
         and cases[0]["pdf_pages"] == [12], "not known: a table with all cases", str(body))
    body = say(client, "filer", turn("cost", continues=True, filer="filer"), None)[1]
    costs = next((s for s in body["sections"] if s["kind"] == "answer"), {}).get("costs")
    show(costs and costs[0]["total"] == "PKR 572" and [r["rate"] for r in costs[0]["rows"]][:3] == ["4.5%, minimum PKR 100", "16%", "0.5%"] and costs[0]["rows"][0]["pdf_pages"] == [12],
         "a cost has a table with rates, amounts and page", str(body))

    body = say(fresh(), "compare HBL and UBL debit card annual fee", turn("fee", services=["card annual fee"], banks=["HBL", "UBL"], card="debit card"))[1]
    table = next((s for s in body["sections"] if s["kind"] == "table"), {}).get("compare")
    show(table and [r["name"] for r in table[0]["rows"]] == ["HBL", "UBL"] and table[0]["rows"][0]["cells"][0][0]["fees"][0] == {"who": "PayPak Chip", "fee": "PKR 2,200"}
         and table[0]["rows"][0]["cells"][0][0]["page"] == "20" and "\n".join(s["text"] for s in body["sections"]) == body["reply"], "two banks: one table with the fee, the card and the page", str(body))
    body = say(fresh(), "Can a bank refuse my account?", turn("rules", rewrite="Can a bank refuse to open an account?", formal="decline account opening request"),
               lambda data: {"parts": [{"text": "The bank tells you the reason in writing.", "match": "same",
                                        "sources": [next(s for v in data["tool_results"] for t in v["texts"] for s, line in t["sentences"].items() if "specific reason will be" in line)]}]})[1]
    quotes = next((s for s in body["sections"] if s["kind"] == "sources"), {}).get("quotes")
    show(quotes and quotes[0]["pdf_page"] == "9" and "in writing" in quotes[0]["text"], "a rule has its source text and page", str(body))
    body = say(fresh(), "MCB ka cheque book kitne ka hai", turn("fee", services=["cheque book"], banks=["MCB"], account="current"))[1]
    show(body["language"] == "ur", "Roman Urdu: the language is in the answer", str(body)[:300])


def test_conversations():
    one, two = fresh(), fresh()
    say(one, "Total cost of a foreign purchase of 10000 with an Allied debit card?", COST)
    say(two, "HBL cheque book fee?", HBL)
    body = say(two, "Lahore", turn("fee", region="Lahore"))[1]
    show("filer" not in body["reply"], "a second visitor does not see the conversation of the first", str(body)[:300])
    body = say(one, "Lahore", turn("cost", continues=True, region="Lahore"))[1]
    show("filer" in body["reply"], "and the first one goes on", str(body)[:300])

    one.post("/chat/new")
    show(not one.cookies.get(main.COOKIE), "a new conversation: the cookie is gone")
    body = say(one, "Lahore", turn("fee", region="Lahore"))[1]
    show(body["new_conversation"] and not body["expired"] and "tax filer" not in body["reply"], "and nothing is remembered", str(body)[:300])
    client = fresh()
    client.cookies.set(main.COOKIE, "made-up")
    body = say(client, "HBL cheque book fee?", HBL)
    show(body[1]["expired"] and "made-up" not in body[2].headers["set-cookie"], "an id that the server has not made is not used")

    now, ended = [0.0], []
    talks = guard.Conversations(ended.append, lambda: now[0])
    first, _ = talks.open(None)
    now[0] = guard.IDLE - 1
    show(talks.open(first) == (first, False), "a conversation is kept for 30 minutes after its last message")
    now[0] += guard.IDLE + 1
    show(talks.open(first)[1] and ended == [first], "then it is deleted")
    for _ in range(guard.MAX_CONVERSATIONS + 5):
        now[0] += 0.01
        last = talks.open(None)[0]
    show(len(talks) == guard.MAX_CONVERSATIONS and last not in ended, "never more than the maximum: the oldest ones go first")
    chat, _ = main.app.state.conversations.open(None)
    old, llm.complete = llm.complete, Fake(HBL)
    router.reply("HBL cheque book fee?", chat)
    llm.complete = old
    config = {"configurable": {"thread_id": chat}}
    before = bool(router.app().get_state(config).values)
    main.app.state.conversations.close(chat)
    show(before and not router.app().get_state(config).values, "the router forgets a deleted conversation too")


def test_limits():
    client = fresh()
    codes = [say(client, "HBL cheque book fee?", turn("out_of_scope"))[0] for _ in range(guard.PER_MINUTE)]
    status, body, answer = say(client, "HBL cheque book fee?", HBL)
    show(set(codes) == {200} and status == 429 and 0 < int(answer.headers["retry-after"]) <= 61 and set(body["message"]) == {"en", "ur"}, "message 11 in a minute is refused, with the time to wait", str(body))
    same = TestClient(main.app, client=HOME).post("/chat", json={"message": "HBL?"})
    show(same.status_code == 429, "a new cookie does not help")
    now = [0.0]
    rate = guard.Rate(lambda: now[0])
    [rate.wait("a") for _ in range(guard.PER_MINUTE)]
    full, other = rate.wait("a"), rate.wait("b")
    now[0] = 61
    show(full and not other and not rate.wait("a"), "each visitor has an own limit, and it ends after a minute")

    class Asked:
        def __init__(self, host, forwarded=None):
            self.client, self.headers = type("C", (), {"host": host}), {"x-bankora-visitor": forwarded} if forwarded else {}
    show(main.visitor(Asked("127.0.0.1", "9.9.9.9")) == "9.9.9.9" and main.visitor(Asked("8.8.8.8", "9.9.9.9")) == "8.8.8.8",
         "the address of the visitor is only taken from the website, not from a stranger")

    client = fresh()
    for message, why in (("   ", "empty"), ("x" * (main.MAX_LENGTH + 1), "too long")):
        status, body, _ = say(client, message)
        show(status == 422 and body["error"] == why, f"a message that is {why}", str(body))
    wrong = client.post("/chat", content="{not json", headers={"content-type": "application/json"})
    show(wrong.status_code == 422 and wrong.json()["error"] == "bad request" and "not json" not in wrong.text, "a request that can not be read")

    go, old = threading.Event(), router.reply
    def slow(message, chat):
        go.wait(20)
        return old(message, chat)
    client, results = fresh(), []
    say(client, "HBL cheque book fee?", HBL)
    fake, complete = Fake(HBL, HBL), llm.complete
    router.reply, llm.complete = slow, fake
    try:
        first = threading.Thread(target=lambda: results.append(client.post("/chat", json={"message": "HBL cheque book fee?"}).status_code))
        first.start()
        time.sleep(0.5)
        twin = TestClient(main.app, client=HOME, cookies={main.COOKIE: client.cookies.get(main.COOKIE)})
        second = twin.post("/chat", json={"message": "And UBL?"})
        show(second.status_code == 409 and second.json()["error"] == "one at a time", "one question at a time in a conversation", second.text)
        go.set()
        first.join()
        show(results == [200], "the first question is still answered", str(results))
        go.clear()
        main.TIMEOUT = 0.3
        late = client.post("/chat", json={"message": "HBL cheque book fee?"})
        show(late.status_code == 504 and late.json()["error"] == "timeout", "an answer that takes too long", late.text)
        show(client.post("/chat", json={"message": "again"}).status_code == 409, "the conversation is busy until the late answer has ended")
        go.set()
        time.sleep(3)
    finally:
        main.TIMEOUT, router.reply, llm.complete = 90, old, complete
    show(say(client, "HBL cheque book fee?", HBL)[0] == 200, "then it goes on")
    talks = guard.Conversations(lambda chat: None)
    show([talks.start(str(n)) for n in range(guard.AT_ONCE + 1)] == [None] * guard.AT_ONCE + ["busy"], "not more than the maximum at the same time")


def test_errors():
    class Limit:
        def __init__(self, reason):
            self.reason = reason

        def __call__(self, *_, **__):
            return None, [f"a: failed ({self.reason})", "b: failed (HTTP 429)" if self.reason == "HTTP 429" else "b: failed (ReadTimeout)"]
    old = llm.complete
    for reason, words in (("HTTP 429", "reached their limit"), ("ReadTimeout", "did not answer")):
        llm.complete = Limit(reason)
        try:
            answer = fresh().post("/chat", json={"message": "HBL cheque book fee?"})
        finally:
            llm.complete = old
        body = answer.json()
        show(answer.status_code == 200 and body["status"] == "simple" and words in body["notice"]["en"] and body["notice"]["ur"] and "PKR 40" in body["reply"],
             f"no model answers ({reason}): the visitor is told, and still gets the fee", str(body)[:400])

    reply, ask, secret = router.reply, main.ask, "postgresql://user:secret@server/db"
    def broken(*_):
        raise RuntimeError(secret)
    router.reply = broken
    try:
        status, body, answer = say(fresh(), "HBL cheque book fee?")
        show(status == 500 and body["error"] == "error" and "secret" not in answer.text, "an error in the program: a clear message without the text of the error", answer.text)
        main.ask = broken
        client = fresh()
        status, body, answer = say(client, "HBL cheque book fee?")
        show(status == 503 and body["error"] == "database" and "secret" not in answer.text, "the database is down", answer.text)
        health = client.get("/health")
        show(health.status_code == 503 and health.json() == {"ready": False, "model": True, "database": False}, "/health says so", health.text)
    finally:
        router.reply, main.ask = reply, ask
    show(say(client, "HBL cheque book fee?", HBL)[0] == 200 and client.get("/health").json()["ready"], "after an error the same conversation goes on")


def test_calculator():
    client, old = fresh(), llm.complete
    asked = []
    llm.complete = lambda *a, **k: asked.append(a)
    try:
        choices = client.get("/calculator/options")
        accounts = {a["id"]: a for b in choices.json()["banks"] for a in b["accounts"]}
        show(choices.status_code == 200 and "UBL PayPak Debit Card" in accounts["ubl-asaan"]["cards"] and accounts["abl-asaan-current"]["partly"] and choices.json()["limits"]["leaves"] == 100,
             "calculator: the banks, accounts and cards to choose from", choices.text[:300])
        ask_for = {"account": "ubl-asaan", "card": "UBL PayPak Debit Card", "atm_uses": 3}
        answer = client.post("/calculator", json=ask_for)
        body = answer.json()
        show(answer.status_code == 200 and body["total"] == 6260 and body["label"] == "PKR 6,260 a year, before extra tax" and not body["at_least"], "calculator: a total", answer.text[:300])
        show(all(x["pages"] and x["how"] for x in body["lines"]) and body == json.loads(json.dumps(calculator.calculate(**ask_for), default=str)), "    the same lines as the program, each with its page")
        seen.append(choices.text + answer.text + str(answer.headers))
        body = client.post("/calculator", json={"account": "abl-asaan-current", "language": "ur"}).json()
        show(body["at_least"] and body["label"].startswith("Kam se kam") and body["may_add"]["amount"] == 600 and {"service charge", "digital sms"} == {u["id"] for u in body["unknown"]}, "    unknown costs apart, in Roman Urdu", str(body))
        for sent, why in (({"account": "hbl-islamic"}, "account"), ({"account": "ubl-asaan", "card": "Gold"}, "card"), ({"account": "ubl-asaan", "atm_uses": 2}, "atm"), ({"account": "ubl-asaan", "transfers": 2}, "transfers"),
                          ({"account": "ubl-asaan", "new_card": True}, "new card"), ({"account": "ubl-asaan", "cheque_books": 2}, "leaves"), ({"account": "ubl-asaan", "balance": -5}, "number"),
                          ({"account": "ubl-asaan", "transfers": 1.5, "transfer_amount": 9}, "number"), ({"account": "ubl-asaan", "balance": "many"}, "number"), ({"account": "ubl-asaan", "sms": "maybe"}, "bad request"), ({}, "bad request"), ({"account": "ubl-asaan", "language": "fr"}, "bad request")):
            answer = client.post("/calculator", json=sent)
            body = answer.json()
            show(answer.status_code == 422 and body["error"] == why and body["message"]["en"] and body["message"]["ur"], f"calculator, wrong input: {sent}", answer.text)
        pair = [{"account": "ubl-asaan", "card": "UBL PayPak Debit Card"}, {"account": "abl-asaan-current", "card": "UPI PayPak Basic"}]
        client = fresh()
        show(accounts["ubl-asaan"]["type"] == "asaan" and accounts["ubl-asaan"]["card"] == pair[0]["card"] and accounts["ubl-asaan"]["compare"] and not accounts["hbl-rutba"]["compare"], "calculator: the choices have the type, the default card, and if an account can be compared")
        body = client.post("/calculator/compare", json={"choices": pair, "atm_uses": "3", "language": "ur"}).json()
        single = [client.post("/calculator", json={**p, "atm_uses": "3", "language": "ur"}).json() for p in pair]
        show([c["result"] for c in body["columns"]] == single and body["lowest"] is None and body["why"] == "unknown", "compare: each column is the answer of /calculator", str(body)[:300])
        body = client.post("/calculator/balance", json={"choices": pair}).json()
        show(body == {"limits": [25000]}, "the balance question has the limits of the chosen accounts", str(body))
        for path, sent, why in (("compare", {"choices": pair[:1]}, "how many"), ("compare", {"choices": [pair[0]] * 2}, "same account"), ("compare", {"choices": [pair[0], {"account": "hbl-current", "card": "PayPak Chip"}]}, "type"),
                                ("compare", {"choices": pair, "atm_uses": "many"}, "number"), ("compare", {"choices": "x"}, "bad request"), ("compare", {"choices": pair * 9}, "bad request"), ("balance", {"choices": [{"account": "x"}]}, "account"), ("balance", {}, "bad request")):
            answer = client.post(f"/calculator/{path}", json=sent)
            show(answer.status_code == 422 and answer.json()["error"] == why and answer.json()["message"]["ur"], f"{path}, wrong input: {why}", answer.text)
        client = fresh()
        codes = [client.post("/calculator", json={"account": "nothing"}).status_code for _ in range(main.SUMS + 1)]
        show(codes[-2:] == [422, 429] and say(client, "HBL cheque book fee?", HBL)[0] == 200, "calculator: its own limit per minute, apart from the chat", str(codes[-3:]))
        client, real = fresh(), calculator.calculate
        calculator.calculate = lambda **k: 1 / 0
        try:
            answer = client.post("/calculator", json=ask_for)
            show(answer.status_code == 500 and answer.json()["error"] == "error" and "division" not in answer.text, "calculator: an error does not say its cause", answer.text)
        finally:
            calculator.calculate = real
    finally:
        llm.complete = old
    show(not asked, "calculator: no model is asked")


def test_card_abroad():
    client, old, asked = fresh(), llm.complete, []
    llm.complete = lambda *a, **k: asked.append(a)
    try:
        answer = client.get("/calculator/abroad")
        show(answer.status_code == 200 and answer.json() == json.loads(json.dumps(card_abroad.rates())) and len(answer.json()["banks"]) == 5, "card abroad: the default fee of each bank", answer.text[:300])
        seen.append(answer.text)
        answer = client.post("/calculator/abroad", json={"amount": "30000", "filer": True})
        body = answer.json()
        show(answer.status_code == 200 and body == json.loads(json.dumps(card_abroad.payment(30000, True))) and [b["total"] for b in body["banks"]][:2] == [1542, 1542], "card abroad: the amounts of the program", answer.text[:300])
        show(client.post("/calculator/abroad", json={"amount": 100, "filer": False, "region": "KP", "language": "ur"}).json()["region"] == "KP", "    with a province")
        for sent, why in (({"amount": 0, "filer": True}, "payment amount"), ({"amount": "many", "filer": True}, "payment amount"), ({"amount": "", "filer": True}, "payment amount"), ({"filer": True}, "payment amount"),
                          ({"amount": "nan", "filer": True}, "payment amount"), ({"amount": 100}, "filer"), ({"amount": 100, "filer": "maybe"}, "filer"), ({"amount": 100, "filer": True, "region": "x"}, "region"), ({}, "payment amount"), ([], "bad request")):
            answer = client.post("/calculator/abroad", json=sent)
            show(answer.status_code == 422 and answer.json()["error"] == why and answer.json()["message"]["ur"], f"card abroad, wrong input: {sent}", answer.text)

        answer = client.post("/calculator/abroad", json={"amount": "120", "currency": "USD", "rate": "250", "filer": True})
        show(answer.status_code == 200 and answer.json() == json.loads(json.dumps(card_abroad.payment(120, True, currency="USD", rate=250))) and answer.json()["amount"] == 30000, "card abroad: dollars at the rate of the visitor", answer.text[:300])
        for sent, why in (({"rate": None}, "exchange rate"), ({"rate": ""}, "exchange rate"), ({"rate": "much"}, "exchange rate"), ({"rate": 0}, "exchange rate"), ({"amount": ""}, "dollar amount"), ({"amount": 0}, "dollar amount"), ({"currency": "EUR"}, "currency"), ({"amount": "", "rate": ""}, "dollar amount")):
            answer = client.post("/calculator/abroad", json={"amount": 100, "currency": "USD", "rate": 250, "filer": True, **sent})
            show(answer.status_code == 422 and answer.json()["error"] == why and answer.json()["message"]["ur"], f"card abroad, dollars, wrong input: {sent}", answer.text)
        real, exchange.dollar = exchange.dollar, SimpleNamespace(get=lambda: {"rate": 250.5, "date": "2027-01-14", "source": "x", "page": "y"})
        try:
            answer = client.get("/calculator/abroad/rate")
            show(answer.status_code == 200 and answer.json()["rate"] == 250.5 and answer.json()["date"] == "2027-01-14", "card abroad: the exchange rate with its date", answer.text)
        finally:
            exchange.dollar = real
    finally:
        llm.complete = old
    show(not asked, "card abroad: no model is asked")


def test_start():
    search.model.cache_clear()
    with TestClient(main.app, client=HOME) as client:
        loaded = search.model.cache_info().currsize
        client.get("/health")
        show(loaded == 1 and search.model.cache_info().misses == 1, "the search model is loaded once, at the start", str(search.model.cache_info()))
    values = [v.strip() for k, v in dotenv_values(ROOT / ".env").items() if v and re.search("KEY|URL", k)]
    show(values and not any(v in text for v in values for text in seen), f"no key in {len(seen)} answers")
    source = "".join(p.read_text(encoding="utf-8") for p in (ROOT / "src/api").glob("*.py"))
    show(not re.search(r"getenv|environ\[|percent|min_amount|tax_included", source), "the server reads no keys and has no fee logic")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    os.environ.setdefault("HF_HUB_OFFLINE", "1")
    for test in (test_answers, test_conversations, test_limits, test_errors, test_calculator, test_card_abroad, test_start):
        test()
    print(f"\n{done - failed} of {done} passed.")
    sys.stdout.flush()
    os._exit(bool(failed))  # the threads of the server do not end by themselves
