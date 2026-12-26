"""One LLM call for the router. CHAIN is the only place where the models are set: they are asked in this order, and the next one is asked
if a model hits its limit (HTTP 429, 402), fails, or gives an answer that can not be used. A busy model (HTTP 503) is asked once more first. A key is never part of a returned reason."""
import os
import time

import httpx
from dotenv import load_dotenv

from db import ROOT

TIMEOUT = 45
WAIT = 5  # seconds before a busy model (HTTP 503) is asked once more
CHAIN = [
    {"model": "openai/gpt-oss-120b", "at": "groq"},
    {"model": "gemini-3.5-flash-lite", "at": "gemini", "max_tokens": 6000},  # its thinking can count as part of the answer
    {"model": "gemini-3.1-flash-lite", "at": "gemini", "max_tokens": 6000},
    {"model": "openai/gpt-oss-20b", "at": "groq"},
]
ADDRESS = {"groq": "https://api.groq.com/openai/v1/chat/completions",
           "gemini": "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions"}
only = None  # the model that --model forces
before = None  # the web server sets a function that is asked before each request to a model. False = the cap of the day is reached


class Failed(ValueError):
    """A reason that is safe to show"""


def force(name):
    """Use only this model of the chain. A part of its name is enough ("gemini-3.1", "20b"); if several fit, the first of them
    ("gemini" = gemini-3.5-flash-lite). None = the whole chain."""
    global only
    found = [m["model"] for m in CHAIN if name and name.lower() in m["model"].lower()]
    if name and not found:
        raise SystemExit(f"--model {name}: must fit one of {', '.join(m['model'] for m in CHAIN)}")
    only = found[0] if found else None


def _key(at):
    load_dotenv(ROOT / ".env")
    return os.getenv({"groq": "GROQ_API_KEY", "gemini": "GEMINI_API_KEY"}[at])


def _post(entry, system, user, as_json, effort):
    """The text of the answer. Raises Failed."""
    key = _key(entry["at"])
    if not key:
        raise Failed("the key is missing in .env")
    body = {"model": entry["model"], "temperature": 0, "max_tokens": entry.get("max_tokens") or (1500 if effort == "low" else 2500),
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}
    body["reasoning_effort"] = effort
    if as_json:
        body["response_format"] = {"type": "json_object"}
    if before and not before():
        raise Failed("daily cap")
    try:
        answer = httpx.post(ADDRESS[entry["at"]], headers={"Authorization": f"Bearer {key}"}, timeout=TIMEOUT, json=body)
        if answer.status_code != 200:
            raise Failed(f"HTTP {answer.status_code}")
        data = answer.json()
        choice = data["choices"][0]
        text = (choice["message"]["content"] or "").strip()
        entry["used"] = (data.get("usage") or {}).get("total_tokens")
    except httpx.HTTPError as e:
        raise Failed(type(e).__name__) from None
    except (KeyError, IndexError, TypeError, AttributeError):
        raise Failed("no text in it") from None
    if not text or choice.get("finish_reason") == "length":
        raise Failed("the answer is empty or cut off")
    return text


def complete(system, user, as_json=False, read=str, effort="low"):
    """(read(text), log). (None, log) if all models failed. The log names the model that answered, and why the ones before it did not.
    read must raise ValueError for an answer that can not be used."""
    log = []
    for entry in [dict(m) for m in CHAIN if only in (None, m["model"])]:
        name = f"{entry['model']} ({entry['at']})"
        began = time.time()
        try:
            try:
                text = _post(entry, system, user, as_json, effort)
            except Failed as e:
                if str(e) != "HTTP 503":
                    raise
                time.sleep(WAIT)
                text = _post(entry, system, user, as_json, effort)
            value = read(text)
        except ValueError as e:
            log.append(f"{name}: failed ({e if isinstance(e, Failed) else 'unreadable answer'})")
            continue
        log.append(f"{name}: ok, {time.time() - began:.1f} s" + (f", {entry['used']} tokens" if entry.get("used") else ""))
        return value, log
    return None, log


def unanswered(log):
    """None if a model answered each call in this log. Else "limit" if no model is left (each is at its limit or down, and at least
    one is at its limit), or "failed"."""
    calls = {}
    for line in log:
        step, _, rest = line.partition(", ")
        if ": ok" in rest or ": failed (" in rest:
            calls.setdefault(step, []).append(rest)
    lost = [rest for rest in calls.values() if not any(": ok" in r for r in rest)]
    if not lost:
        return None
    at_limit = ("(HTTP 429)", "(HTTP 402)", "(daily cap)")
    gone = (*at_limit, "(HTTP 404)", "(HTTP 500)", "(HTTP 502)", "(HTTP 503)")
    return "limit" if any(all(r.endswith(gone) for r in rest) and any(r.endswith(at_limit) for r in rest) for rest in lost) else "failed"
