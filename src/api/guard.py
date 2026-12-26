"""The conversations and the limits. In the memory of one server process, or in the database for more than one (BANKORA_SHARED)."""
import hashlib
import hmac
import json
import re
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

    def begin(self, chat):
        """(id, True if it is new, None or why this message can not be answered now)"""
        chat, new = self.open(chat)
        return chat, new, self.start(chat)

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


class Shared:
    """The same for more than one server: the conversations are in the table api_chat of the database (sql/04_bankora_api.sql), at most 24 hours.
    It is also the store of the router (load, save). The table has a code instead of the id, so nobody can take the cookie of a visitor from it."""

    def __init__(self, run=None):
        self._run, self._lock = run or db.run, threading.Lock()
        self._places = threading.Semaphore(AT_ONCE)
        self._here = {}  # the conversations that this server is answering: {"state", "new", "saved"}

    def _ask(self, call, *values):
        return self._run(lambda conn: conn.execute(call, values))

    @staticmethod
    def _key(chat):
        return hashlib.sha256(chat.encode()).hexdigest()

    def _quietly(self, call, *values):
        """After the answer: it must still go out if the database is down"""
        try:
            self._ask(call, *values)
            return True
        except Exception as e:
            logs.write({"route": "conversations", "error": type(e).__name__})
            return False

    def begin(self, chat):
        """(id, True if it is new, None or why this message can not be answered now)"""
        if not self._places.acquire(blocking=False):
            return chat, False, "busy"
        try:
            known = bool(chat) and re.fullmatch(r"[\w-]{43}", chat, re.ASCII)
            row = self._ask("select * from public.api_chat_start(%s)", self._key(chat)).fetchone() if known else None
        except Exception:
            self._places.release()
            raise
        if row and row["busy"]:
            self._places.release()
            return chat, False, "one at a time"
        chat = chat if row else secrets.token_urlsafe(32)
        with self._lock:
            self._here[chat] = {"state": row["state"] if row else {}, "new": not row, "saved": False}
        return chat, not row, None

    def load(self, chat):
        return self._here[chat]["state"]

    def save(self, chat, state):
        here = self._here[chat]
        here["saved"] = self._quietly("select public.api_chat_save(%s, %s::jsonb, %s)", self._key(chat), json.dumps(state, ensure_ascii=False), here["new"])

    def done(self, chat):
        """The next message of this conversation can come. Saving has said so already."""
        with self._lock:
            here = self._here.pop(chat, None)
        if here:
            if not here["saved"] and not here["new"]:
                self._quietly("select public.api_chat_free(%s)", self._key(chat))
            self._places.release()

    def close(self, chat):
        if chat:
            self._ask("select public.api_chat_end(%s)", self._key(chat))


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
