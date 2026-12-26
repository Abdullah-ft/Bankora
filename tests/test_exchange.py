"""Tests the exchange rate for the calculator of card payments abroad. No database, no LLM. The answers of the rate source are made up.

    python -m tests.test_exchange            # all
    python -m tests.test_exchange --live     # also one real request to the source"""
import sys
from datetime import date

import httpx

import exchange

failed = done = 0
TODAY = date(2027, 1, 15)
GOOD = {"date": "2027-01-14", "base": "USD", "quote": "PKR", "rate": 250.5}


def show(ok, text, problem=""):
    global failed, done
    done += 1
    failed += not ok
    print(f"[{'PASS' if ok else 'FAIL'}] {text}" + (f": {problem}" if problem and not ok else ""), flush=True)


class Source:
    """Stands in for the source: gives these answers one after the other, the last one again and again, and counts the requests"""

    def __init__(self, *answers):
        self.answers, self.requests, self.now = list(answers), [], 1000.0

    def __call__(self, request):
        self.requests.append(request)
        answer = self.answers.pop(0) if len(self.answers) > 1 else self.answers[0]
        if isinstance(answer, Exception):
            raise answer
        return answer if isinstance(answer, httpx.Response) else httpx.Response(200, json=answer)

    def rate(self):
        return exchange.Dollar(httpx.MockTransport(self), clock=lambda: self.now, today=lambda: TODAY)


def test_good():
    source = Source(GOOD)
    got = source.rate().get()
    show(got == {"rate": 250.5, "date": "2027-01-14", "source": exchange.SOURCE, "page": exchange.PAGE}, "the rate, its date and its source", str(got))
    sent = source.requests[0]
    show(sent.method == "GET" and sent.url.host == "api.frankfurter.dev" and not sent.content and "cookie" not in sent.headers and "x-forwarded-for" not in sent.headers,
         "the request says nothing about the visitor", str(sent.headers))


def test_bad():
    cases = {"no connection": httpx.ConnectError("no"), "too slow": httpx.ReadTimeout("slow"), "an error page": httpx.Response(500, text="<html>"), "not JSON": httpx.Response(200, text="<html>"),
             "a list": [GOOD], "no rate": {**GOOD, "rate": None}, "a rate of zero": {**GOOD, "rate": 0}, "a rate below zero": {**GOOD, "rate": -5}, "a rate as text": {**GOOD, "rate": "250"},
             "a rate that is true": {**GOOD, "rate": True}, "not a number": httpx.Response(200, text='{"date":"2027-01-14","base":"USD","quote":"PKR","rate":NaN}'), "another currency": {**GOOD, "quote": "INR"},
             "the other way round": {**GOOD, "base": "PKR", "quote": "USD"}, "no date": {k: v for k, v in GOOD.items() if k != "date"}, "a date that is none": {**GOOD, "date": "soon"},
             "an old rate": {**GOOD, "date": "2027-01-07"}, "a rate of the future": {**GOOD, "date": "2027-01-17"}}
    for text, answer in cases.items():
        got = Source(answer).rate().get()
        show(got == {"rate": None, "date": None, "source": exchange.SOURCE, "page": exchange.PAGE}, f"{text}: no rate, and none is made up", str(got))
    show(Source({**GOOD, "date": "2027-01-08"}).rate().get()["rate"] == 250.5, "a week old is still used: no bank works on a long holiday")


def test_kept():
    source = Source(GOOD, {**GOOD, "rate": 251})
    dollar = source.rate()
    dollar.get()
    source.now += exchange.KEEP - 1
    show(dollar.get()["rate"] == 250.5 and len(source.requests) == 1, "the source is not asked for every visitor")
    source.now += 2
    show(dollar.get()["rate"] == 251 and len(source.requests) == 2, "after that time it is asked again")

    source = Source(httpx.ConnectError("no"), GOOD)
    dollar = source.rate()
    show(dollar.get()["rate"] is None and dollar.get()["rate"] is None and len(source.requests) == 1, "after a failure it is not asked at once again")
    source.now += exchange.WAIT + 1
    show(dollar.get()["rate"] == 250.5, "but soon")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    for test in (test_good, test_bad, test_kept):
        test()
    if "--live" in sys.argv:
        got = exchange.dollar.get()
        show(got["rate"] is not None, "the real source answers", str(got))
        print(got)
    print(f"\n{done - failed} of {done} passed.")
    sys.exit(bool(failed))


if __name__ == "__main__":
    main()
