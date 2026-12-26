"""What one US dollar costs in rupees, for the calculator of card payments abroad. Plain code, no LLM.

    dollar.get()     # {"rate": 276.94, "date": "2026-12-26", "source": ..., "page": ...}, or a rate of None

The source is Frankfurter: free, without a key, and made from the published rates of many central banks. It is only a proposal, which the visitor can change.
No rate stands in this program: if the source does not answer, or gives something odd or old, there is none, and the page asks the visitor."""
import logging
import math
import threading
import time
from datetime import date, timedelta

import httpx

URL = "https://api.frankfurter.dev/v2/rate/USD/PKR"
SOURCE = "Frankfurter (average of central bank rates)"
PAGE = "https://frankfurter.dev"
KEEP = 60 * 60     # seconds until the source is asked again
WAIT = 60          # the same after a failure
TIMEOUT = 5        # seconds
OLDEST = timedelta(days=7)  # an older rate is not used
log = logging.getLogger("uvicorn.error")


class Dollar:
    def __init__(self, transport=None, clock=time.monotonic, today=date.today):
        self._transport, self._clock, self._today, self._lock = transport, clock, today, threading.Lock()
        self._last, self._until = (None, None), None

    def _fetch(self):
        with httpx.Client(transport=self._transport, timeout=TIMEOUT) as client:
            got = client.get(URL).raise_for_status().json()
        rate, day = got["rate"], date.fromisoformat(got["date"])
        if (got["base"], got["quote"]) != ("USD", "PKR") or type(rate) not in (int, float) or not math.isfinite(rate) or rate <= 0:
            raise ValueError("not a rate")
        if not self._today() - OLDEST <= day <= self._today() + timedelta(days=1):  # it can be tomorrow already in another part of the world
            raise ValueError("not a rate of today")
        return rate, got["date"]

    def get(self):
        with self._lock:  # many visitors at once are one request
            if self._until is None or self._clock() >= self._until:
                try:
                    self._last, wait = self._fetch(), KEEP
                except (httpx.HTTPError, ValueError, KeyError, TypeError) as e:
                    log.warning("exchange rate: %s", type(e).__name__)
                    self._last, wait = (None, None), WAIT
                self._until = self._clock() + wait
            rate, day = self._last
        return {"rate": rate, "date": day, "source": SOURCE, "page": PAGE}


dollar = Dollar()
