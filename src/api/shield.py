"""The outer wall of the server. Every request goes through it: who may ask, how often, how large, the security headers, and the line in the log."""
import asyncio
import secrets
import time
from datetime import datetime, timezone

from starlette.requests import Request

from api import logs

MAX_BODY = 20_000    # bytes, as in web/lib/backend.ts
BODY_TIME = 10       # seconds to send them
HEADERS = {
    "x-content-type-options": "nosniff", "x-frame-options": "DENY", "referrer-policy": "no-referrer", "cache-control": "no-store",
    "strict-transport-security": "max-age=31536000", "content-security-policy": "default-src 'none'; frame-ancestors 'none'",
}
PAGES = {"/docs", "/redoc"}  # these need scripts. They exist only if BANKORA_DOCS is set


class Gone(Exception):
    """The visitor left before the request was complete"""


async def _body(receive):
    """The whole body, or None if it is too large"""
    body, more = b"", True
    while more:
        part = await receive()
        if part["type"] == "http.disconnect":
            raise Gone
        body, more = body + part.get("body", b""), part.get("more_body", False)
        if len(body) > MAX_BODY:
            return None
    return body


class Shield:
    """gate(request) gives the answer for a request that may not go on, or None. problem(status, why) makes such an answer. paths() are the known routes.
    There are no CORS headers on purpose: only the server of the website asks this one, never a browser."""

    def __init__(self, app, gate, problem, paths):
        self.app, self.gate, self.problem, self.paths = app, gate, problem, paths

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        began, number, note, status = time.perf_counter(), secrets.token_hex(8), logs.begin(), None
        path = scope["path"]

        async def out(message):
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
                extra = {**HEADERS, "x-request-id": number}
                if path in PAGES and status == 200:
                    del extra["content-security-policy"]
                names = {name.encode() for name in extra}
                message = {**message, "headers": [h for h in message.get("headers", []) if h[0].lower() not in names] + [(k.encode(), v.encode()) for k, v in extra.items()]}
            await send(message)

        try:
            await self._answer(scope, receive, out)
        except Gone:
            note["error"] = "Gone"
        except Exception as e:  # its text can name the server or a key, so only its kind is kept
            note["error"] = type(e).__name__
            if status is None:
                await self.problem(500, "error")(scope, receive, out)
        line = {"time": datetime.now(timezone.utc).isoformat(timespec="milliseconds"), "id": number, "method": scope["method"] if scope["method"] in ("GET", "POST", "HEAD", "OPTIONS") else "other",
                "route": path if path in self.paths() else "other", "status": status, "ms": round((time.perf_counter() - began) * 1000), **note}
        logs.write(line)
        await asyncio.to_thread(logs.keep, line)

    async def _answer(self, scope, receive, send):
        refused = await self.gate(Request(scope))
        size = dict(scope["headers"]).get(b"content-length", b"0")
        if not refused and size.isdigit() and int(size) > MAX_BODY:
            refused = self.problem(413, "too large")
        if refused:
            return await refused(scope, receive, send)
        try:
            body = await asyncio.wait_for(_body(receive), BODY_TIME)
        except TimeoutError:
            return await self.problem(408, "bad request")(scope, receive, send)
        if body is None:
            return await self.problem(413, "too large")(scope, receive, send)
        given = False

        async def again():
            nonlocal given
            if given:
                return await receive()
            given = True
            return {"type": "http.request", "body": body, "more_body": False}
        await self.app(scope, again, send)
