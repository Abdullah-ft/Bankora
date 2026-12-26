"""Conversations in memory, and the limits. One server process: another process would not know these conversations."""
import hashlib
import hmac
import secrets
import threading
import time
from collections import deque
from datetime import datetime, timezone

import db
import settings
from api import logs

IDLE = 30 * 60          # seconds without a message until a conversation is deleted
MAX_CONVERSATIONS = 300  # then the one that is idle the longest is deleted
PER_MINUTE = 10         # messages of one visitor
AT_ONCE = 8             # messages that are answered at the same time, for all visitors
MAX_VISITORS = 10_000   # that are counted in memory
RETRY = 30              # seconds without the database after it did not answer


def code(visitor):
    """What the database knows a visitor by. It can not be turned back into the address without the key, and it is another one each day."""
    day = datetime.now(timezone.utc).date().isoformat()
    return hmac.new(settings.value("BANKORA_PROXY_KEY").encode(), f"{day} {visitor}".encode(), hashlib.sha256).hexdigest()


class Conversations:
    """delete(id) is called when a conversation ends, so that the router forgets it too"""

    def __init__(self, delete, clock=time.monotonic):
        self._delete, self._clock, self._lock = delete, clock, threading.Lock()
        self._last, self._busy = {}, set()

    def _end(self, chat):
        self._last.pop(chat, None)
        self._delete(chat)

    def _clean(self):
        now = self._clock()
        for chat in [c for c, last in self._last.items() if now - last > IDLE and c not in self._busy]:
            self._end(chat)
        while len(self._last) > MAX_CONVERSATIONS:
            idle = [c for c in self._last if c not in self._busy]
            if not idle:
                break
            self._end(min(idle, key=self._last.get))

    def open(self, chat):
        """(id, True if it is new). Only ids that the server has made are accepted."""
        with self._lock:
            self._clean()
            new = chat not in self._last
            if new:
                chat = secrets.token_urlsafe(32)
            self._last[chat] = self._clock()
            self._clean()
            return chat, new

    def start(self, chat):
        """None, or why this message can not be answered now: "one at a time" or "busy" """
        with self._lock:
            if chat in self._busy:
                return "one at a time"
            if len(self._busy) >= AT_ONCE:
                return "busy"
            self._busy.add(chat)
            return None

    def done(self, chat):
        with self._lock:
            self._busy.discard(chat)
            if chat in self._last:
                self._last[chat] = self._clock()
            else:  # it was closed while the answer was written
                self._delete(chat)

    def close(self, chat):
        with self._lock:
            if chat in self._last:
                self._last.pop(chat)
                if chat not in self._busy:
                    self._delete(chat)

    def __len__(self):
        return len(self._last)


def take(name, who, most, seconds):
    """Counts one more in the database (sql/04_bankora_api.sql), for more than one server: 0 = go on, else the seconds to wait"""
    return db.run(lambda conn: conn.execute("select public.api_take(%s, %s, %s, %s) as wait", (name, who, most, seconds)).fetchone())["wait"]


class Rate:
    """At most PER_MINUTE messages, or most requests, of one visitor in 60 or more seconds.
    The counts are in the memory of this program. With store (the function take) they are in the database, and the memory only counts while the database does not answer."""

    def __init__(self, clock=time.monotonic, most=None, seconds=60, name="", store=None):
        self._clock, self._lock, self._times, self._most = clock, threading.Lock(), {}, most
        self._seconds, self._name, self.store, self._closed = seconds, name, store, None

    def wait(self, visitor):
        """0 = go on, else the seconds until the next message is allowed"""
        if self.store and (self._closed is None or self._clock() >= self._closed):
            try:
                return self.store(self._name, code(visitor), self._most or PER_MINUTE, self._seconds)
            except Exception as e:
                self._closed = self._clock() + RETRY
                logs.add(limit_store=type(e).__name__)
        with self._lock:
            now = self._clock()
            for old in [v for v, times in self._times.items() if now - times[-1] >= self._seconds]:
                del self._times[old]
            if visitor not in self._times and len(self._times) >= MAX_VISITORS:
                del self._times[min(self._times, key=lambda v: self._times[v][-1])]
            times = self._times.setdefault(visitor, deque())
            while times and now - times[0] >= self._seconds:
                times.popleft()
            if len(times) >= (self._most or PER_MINUTE):
                return int(self._seconds - (now - times[0])) + 1
            times.append(now)
            return 0
