"""Tests how conversations are kept: in memory, and in the database for more than one server. Offline: a stand-in for the database, no model, no keys.

    python -m tests.test_chats
"""
import json
import re
import sys
import threading

import llm
import router
from api import guard, logs
from tests.test_router import Fake, turn

failed = done = 0


def show(ok, text, problem=None):
    global failed, done
    done += 1
    failed += not ok
    print(f"[{'PASS' if ok else 'FAIL'}] {text}" + (f": {str(problem)[:400]}" if problem is not None and not ok else ""), flush=True)


class Table:
    """What the functions of sql/04_bankora_api.sql do, in a dict. The real functions are tried on a local Postgres."""
    def __init__(self):
        self.rows, self.calls, self.down = {}, [], False

    def run(self, work):
        if self.down:
            raise RuntimeError("postgresql://user:secret@server/db")
        return work(self)

    def execute(self, sql, values):
        name = re.search(r"public\.(\w+)\(", sql).group(1)
        self.calls.append((name, values))
        found = getattr(self, name)(*values)
        return type("Rows", (), {"fetchone": staticmethod(lambda: found)})

    def api_chat_start(self, key):
        row = self.rows.get(key)
        if not row:
            return None
        busy, row["busy"] = row["busy"], True
        return {"busy": busy, "state": None if busy else json.loads(row["state"])}

    def api_chat_save(self, key, state, new):
        if new or key in self.rows:
            self.rows[key] = {"state": state, "busy": False}

    def api_chat_free(self, key):
        if key in self.rows:
            self.rows[key]["busy"] = False

    def api_chat_end(self, key):
        self.rows.pop(key, None)


def test_shared():
    table = Table()
    one, two = guard.Shared(table.run), guard.Shared(table.run)  # two servers
    chat, new, why = one.begin(None)
    show(new and why is None and len(chat) == 43 and one.load(chat) == {}, "a new conversation is empty")
    one.save(chat, {"question": "HBL fee?"})
    one.done(chat)
    show(two.begin(chat) == (chat, False, None) and two.load(chat) == {"question": "HBL fee?"}, "another server goes on with it")
    show(one.begin(chat) == (chat, False, "one at a time"), "one question at a time, also on two servers")
    two.done(chat)
    show(one.begin(chat)[2] is None, "    after an error the conversation is free again")
    two.close(chat)
    one.save(chat, {"question": "late"})
    one.done(chat)
    show(not table.rows, "a conversation that was closed while the answer was written does not come back", table.rows)
    show(two.begin(chat)[0] != chat and two.begin("made-up")[:2] != ("made-up", False), "an id that is not in the database gets a new one")
    show(chat not in str(table.calls), "the database does not get the id of the cookie, only a code made from it", table.calls[:2])

    full = guard.Shared(Table().run)
    whys = [full.begin(None) for _ in range(guard.AT_ONCE + 1)]
    show([w[2] for w in whys] == [None] * guard.AT_ONCE + ["busy"], "one server answers a limited number at the same time")
    full.done(whys[0][0])
    show(full.begin(None)[2] is None and full.begin(None)[2] == "busy", "    and a place is free after an answer, but only one")

    lines, write = [], logs.write
    logs.write = lines.append
    try:
        chat = one.begin(None)[0]
        table.down = True
        one.save(chat, {"question": "x"})
        one.done(chat)
        show(len(lines) >= 1 and "secret" not in str(lines) and lines[0]["error"] == "RuntimeError", "the database is down after the answer: the answer still goes out, and the log has the kind of the error", lines)
        try:
            one.begin("a" * 43)
            show(False, "    at the start of a message it is an error")
        except RuntimeError:
            show(True, "    at the start of a message it is an error")
        table.down = False
        show([one.begin(None)[2] for _ in range(guard.AT_ONCE)] == [None] * guard.AT_ONCE, "    and no place is lost by it")
    finally:
        logs.write = write


def test_router():
    """The router goes on with what the store gives, and gives it only what the next message needs"""
    table = Table()
    first, second = guard.Shared(table.run), guard.Shared(table.run)
    old, complete = router.chats, llm.complete
    try:
        router.chats = first
        chat = first.begin(None)[0]
        llm.complete = Fake(turn("out_of_scope", not_covered=None))
        router.reply("My CNIC is 42101-1234567-1, my card 4111 1111 1111 1111. Tell me a joke", chat)
        first.done(chat)
        [row] = table.rows.values()
        kept = json.loads(row["state"])
        show("[removed]" in row["state"] and not any(n in row["state"] for n in ("1234567", "4111")), "only masked text is stored", row["state"])
        show(not {"reply", "sections", "log", "views", "tables", "message"} & set(kept) and {"question", "known", "language"} <= set(kept), "    and no answer: only what the next message needs", sorted(kept))
        router.chats = second
        second.begin(chat)
        seen = []
        answer = Fake(turn("out_of_scope"))
        llm.complete = lambda system, user, **more: seen.append(user) or answer(system, user, **more)
        router.reply("And another one", chat)
        second.done(chat)
        show("Tell me a joke" in seen[0], "another server knows the conversation", seen)
    finally:
        router.chats, llm.complete = old, complete


def test_memory():
    memory = router.Memory()
    state = {"known": {"amount": 10000}, "asked": ["card"]}
    memory.save("a", state)
    state["asked"].append("x")
    show(memory.load("a") == {"known": {"amount": 10000}, "asked": ["card"]} and memory.load("b") == {}, "in memory it is kept the same way, as JSON")
    memory.delete("a")
    memory.delete("a")
    show(memory.load("a") == {}, "    and can be deleted")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    for test in (test_shared, test_router, test_memory):
        test()
    print(f"\n{done - failed} of {done} passed.")
    sys.exit(bool(failed))
