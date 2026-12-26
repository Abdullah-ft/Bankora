"""Tests that private numbers are taken out of a message, and that amounts stay. Offline: no model, no database, no keys. All numbers are made up.

    python src/test_privacy.py
"""
import sys

import llm
import router
from privacy import HIDDEN, mask

# (kind, message, what must not be left of it)
PRIVATE = [
    ("CNIC", "My CNIC is 42101-1234567-1, can a bank refuse me?", "1234567"),
    ("CNIC without dashes", "cnic 4210112345671 hai", "4210112345671"),
    ("CNIC with spaces", "42101 1234567 1", "1234567"),
    ("CNIC with long dashes", "42101–1234567–1", "1234567"),
    ("CNIC in Urdu digits", "۴۲۱۰۱-۱۲۳۴۵۶۷-۱", "۱۲۳۴۵۶۷"),
    ("card", "Fee for card 4111 1111 1111 1111?", "1111"),
    ("card without spaces", "4111111111111111", "4111"),
    ("card with dashes", "5500-0000-0000-0004 abroad", "0004"),
    ("card of 15 digits", "3782 822463 10005", "822463"),
    ("IBAN", "Send to PK36SCBL0000001123456702 please", "1123456702"),
    ("IBAN with spaces", "pk36 meez 0000 0011 2345 6702", "2345"),
    ("account of 14 digits", "HBL account 12345678901234 ka charge", "12345678901234"),
    ("account of 12 digits", "mera khata 102938475610", "102938475610"),
    ("account of 9 digits", "UBL 234567891 SMS fee", "234567891"),
    ("account with dashes", "0123-12345678-01", "12345678"),
    ("short account number", "account number: 1234567", "1234567"),
    ("short account number, Roman Urdu", "mera account no 456789 hai", "456789"),
    ("mobile", "Call me on 0300-1234567", "1234567"),
    ("mobile without a dash", "03001234567", "1234567"),
    ("mobile with spaces", "0300 123 4567", "4567"),
    ("mobile with +92", "+92 300 1234567", "1234567"),
    ("mobile with 0092", "00923001234567", "1234567"),
    ("mobile with 92", "923001234567", "1234567"),
    ("landline", "042-35761999", "35761999"),
    ("phone of another country", "+44 7911 123456", "123456"),
    ("card with commas", "4111,1111,1111,1111", "1111"),
    ("CNIC with spaces around the dashes", "42101 - 1234567 - 1", "1234567"),
    ("account in groups of four", "0123 4567 8901 23", "4567"),
    ("account after the word", "HBL account 7654321 ki fee", "7654321"),
    ("number in Urdu", "اکاؤنٹ نمبر 7654321", "7654321"),
    ("phone with dots", "0300.123.4567", "4567"),
    ("two at once", "CNIC 42101-1234567-1 aur phone 03211234567", "234567"),
]
# These are not private: the router must read them as they are
STAY = [
    "I will buy shoes for 30,000 rupees on Amazon", "30000", "Rs. 1,000,000 balance", "balance 10000000", "PKR 1000000000", "2500000 rupees in my account", "My account has 5000000", "Rs 12345678 bhejne hain", "12345678 PKR",
    "1,234,567,890", "1.5 lakh", "30k", "500.75", "100 dollars at 276.94", "Fees valid 1 Jan - 30 Jun 2027", "2027-01-01", "01-01-2027 to 30-06-2027", "PDF page 21, 30", "10 cheque books with 25 leaves", "236Y", "4.5%, minimum PKR 100",
    "5000 6000 7000", "50000-100000", "100000000", "account 5000000", "account 1234567 rupees", "Rs. 234567891", "2027-01-01 2027-06-30", "number of cards 2", "3 cards, 2 accounts", "0.5%", "https://www.sbp.org.pk/2027/C1.htm",
    "5000 10000 20000", "50,000 60,000 70,000", "account mein 100000 hain", "card fee 2500", "transfer of 25000 on 2027", "What is HBL's fee?", "",
]
failed = done = 0


def show(ok, text, problem=""):
    global failed, done
    done += 1
    failed += not ok
    print(f"[{'PASS' if ok else 'FAIL'}] {text}" + (f": {problem}" if problem and not ok else ""), flush=True)


def test_mask():
    for kind, message, left in PRIVATE:
        got = mask(message)
        show(HIDDEN in got and left not in got, f"hidden: {kind}", got)
    for message in STAY:
        show(mask(message) == message, f"stays: {message!r}", mask(message))
    show(mask("My CNIC is 42101-1234567-1, can a bank refuse me?") == f"My CNIC is {HIDDEN}, can a bank refuse me?", "the words around it stay")
    show(mask(mask(PRIVATE[0][1])) == mask(PRIVATE[0][1]), "a second time changes nothing")
    show(len(mask("1" * 5000 + " " + "1-" * 5000)) < 20_000, "a very long text of digits does not take long")


def test_router():
    """Every message goes through router.reply, so neither a model nor the memory of the chat gets the number"""
    asked, old = [], llm.complete

    def model(system, user, **more):
        asked.append(user)
        return None, ["a: failed (HTTP 429)"]
    llm.complete = model
    try:
        state = router.reply("Tell me a joke. My CNIC is 42101-1234567-1 and my card is 4111 1111 1111 1111", "privacy-test")
        kept = str(router.app().get_state({"configurable": {"thread_id": "privacy-test"}}).values)
    finally:
        llm.complete = old
        router.app().checkpointer.delete_thread("privacy-test")
    show(asked and HIDDEN in asked[0] and not any(n in text for text in asked for n in ("1234567", "4111")), "a language model does not get the numbers", str(asked)[:300])
    show(not any(n in kept + state["reply"] for n in ("1234567", "4111")), "nor does the memory of the conversation or the answer", kept[:300])


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    test_mask()
    test_router()
    print(f"\n{done - failed} of {done} passed.")
    sys.exit(bool(failed))
