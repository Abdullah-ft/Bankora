"""Conversations in memory, and the limits. One server process: another process would not know these conversations."""
import secrets
import threading
import time
from collections import deque

IDLE = 30 * 60          # seconds without a message until a conversation is deleted
MAX_CONVERSATIONS = 300  # then the one that is idle the longest is deleted
PER_MINUTE = 10         # messages of one visitor
AT_ONCE = 8             # messages that are answered at the same time, for all visitors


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


class Rate:
    """At most PER_MINUTE messages, or most requests, of one visitor in 60 seconds"""

    def __init__(self, clock=time.monotonic, most=None):
        self._clock, self._lock, self._times, self._most = clock, threading.Lock(), {}, most

    def wait(self, visitor):
        """0 = go on, else the seconds until the next message is allowed"""
        with self._lock:
            now = self._clock()
            for old in [v for v, times in self._times.items() if now - times[-1] >= 60]:
                del self._times[old]
            times = self._times.setdefault(visitor, deque())
            while times and now - times[0] >= 60:
                times.popleft()
            if len(times) >= (self._most or PER_MINUTE):
                return int(60 - (now - times[0])) + 1
            times.append(now)
            return 0
