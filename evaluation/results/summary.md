# Evaluation run, 27 December 2026

The answers are not scored. The columns "score" and "note" in `answers.csv` are empty.

| | |
|---|---:|
| Questions | 50 |
| Answered | 48 |
| Failed | 2 (nos. 49 and 50) |
| Model calls used | 64 of at most 80 |
| Fees compared with the live database | 150 |
| Fees that differ or were not found | 0 |

## Questions

**How they were asked.** Each question went to `router.reply`, the function that the website calls for a chat message. The app code was not changed. Each follow-up (2, 6, 22, 26, 33, 42) was sent in the same chat, right after its parent question.

**Model.** All 64 calls went to `gemini-3.5-flash-lite`. 57 gave an answer, 7 gave HTTP 503 (model busy). No other model was called.

**Failed.** In nos. 49 and 50 the step that understands the question got HTTP 503, and the same again when the app repeated it once. They were not repeated a second time. The app then answered without understanding the question. That text is in `answers.csv`, but it should not count as a wrong answer.

**Repeated once, then answered.** Nos. 13, 19 and 23 (HTTP 503).

**Answers that end with a question to the customer.** Nos. 8, 23, 24, 26 and 35. Nos. 8 and 23 have only that question and no fee. The run did not reply to them.

**Pages.** The column "pages the app cited" has the PDF page numbers in the answer text. If the app only names the pages that it searched, the column says so.

## Fee comparison

All 150 rows of `fee_check.csv` are the same in the live database: bank, service, value, PDF file and page. No row differs and none is missing. The database has 2,239 fees. It was read in one read-only transaction.

**Row 73, the only row marked N**

| | |
|---|---|
| Fee | UBL, own-bank transfer, app or internet, Islamic |
| In `fee_check.csv` | Not found in the PDF |
| In the database (`fee_id` 2215) | Status `not_found`, no amount, no page. Note: "The PDF does not give this fee for normal accounts. This does not mean it is free." |
| Same service, conventional (`fee_id` 1935) | Free, Rs. 1 to 50,000, page 38 |
| Islamic, at a branch (`fee_id` 2109 and 2110) | Free, page 62 |
| Islamic, at an ATM (`fee_id` 2122) | Free, page 82 |

The sheet and the database agree. The open point is how to read the PDF: page 38 is not marked as Islamic, and page 62 does not name the channel.

## Possible bugs seen (nothing was fixed)

1. **A crash in the rule search.** `src/tools/regs_search.py`, line 32, takes "before" and "after" out of rows that `db.once` keeps for the same message. If a second search in that message finds the same texts, the app stops with `KeyError: 'before'`. It happened in a test without a model, with question 3. It did not happen in this run. The second search is only made for Roman Urdu.
2. **MCB One Current Account is not known as an account (24, 25, 26).** The fee table has it, with the PKR 50 charge on page 16. The account table does not. No. 25 then describes the regular current account, "no monthly service charge", and does not say that this is another account.
3. **A bounced cheque is read as yearly costs (16).** The word "cut" together with "current account" starts the list of yearly costs. The answer does not give the cheque return fee. The titles name HBL Money Club and Allied Pocket Money Account, probably because of the word "money" in the question.
4. **Wrong account (18).** The question is about a Meezan savings account with a Visa Classic card. The answer has the title "Meezan Visa Student Card" and lists that card's free services.
5. **The account is dropped (31).** The question is about the MCB Young current account. The answer is the list of all MCB debit cards with the normal fees. The database has the free cards of this account (page 21).
6. **SBP questions answered from bank data (34, 35).** No. 34 is about the limits of a branchless banking account and gets a note on HBL fees. No. 35 is about accounts for freelancers and cash in dollars, and gets a list of bank accounts.
7. **SBP answers with a gap (36, 37, 38).** No. 36 says that nothing was found, though page 18 was searched. No. 37 quotes the 30 days, then says that the rule is not about exactly this. No. 38 begins with item 2 of the list and leaves out item 1, the identity document.

Not a bug, but it matters for the scoring: in the chat the app gives no yearly total (18 to 22). It lists the parts and says why.

## Limitations

- The Meezan PDF still shows 5%/10% advance tax on foreign card payments, while Bankora shows 0.5%/1%.
- The run used only Gemini. The website asks gpt-oss-120b first, so its answers can differ.
- Only `gemini-3.5-flash-lite` was in use. The app has `gemini-3.1-flash-lite` as a next model when the first one is busy, so nos. 49 and 50 might have been answered on the website.
- Each question was sent once. The answers can vary from run to run.
- The questions and expected answers were first written by the assistant that worked on the app, then reviewed by a person.
