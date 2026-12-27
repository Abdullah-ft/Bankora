# Final check, 27 December 2026

The answers are not scored. The columns "score" and "note" are empty.

- `answers.csv`: the last answer to each question.
- `all_live_runs.csv`: every answer of the three live runs, also those that were wrong.

## What was sent

11 questions from the scored list, 10 new questions, and 3 parent questions (25, N4a, N9a) that only give a follow-up its context.

| Live run | Messages answered | Model | Calls that gave an answer | Calls refused (HTTP 429) |
|---|---:|---|---:|---:|
| 1 | 19 | `openai/gpt-oss-120b` | 25 | 0 |
| 2 | 20 | `openai/gpt-oss-120b` | 26 | 1 |
| 3 | 10 | `gemini-3.5-flash-lite` | 13 | 13 |

**This is more than one run.** After runs 1 and 2 some answers were still wrong. The causes were fixed and the questions were sent again. In run 2 `gpt-oss-120b` reached its daily limit. In run 3 the app asked it first, was refused, and went on with Gemini, as on the website. `gpt-oss-20b` was blocked. The database was only read.

## Causes and fixes

| Point | Questions | Cause | Fix |
|---|---|---|---|
| 1 | 9, 10, 11 | The model only sees the names of the fees, and customers use other words. | The list for the model says what unclear names mean. The program also checks the customer's own words for four fees that are easily mixed up. |
| 2 | 30 | "Free" with an account always gave everything that is free with it. | If the question names one service, that service is looked up. The normal fee is shown too. |
| 3 | 8, 23 | "Another Allied account" was not seen as inside Pakistan. Phone banking was not known as a channel. "Aam" was taken as the name of an account. | All three are known now. A plain current account no longer brings up special accounts. |
| 4 | 26 | A follow-up with "does the ... account have" was read as a request for a list. The account of the earlier answer was kept. | The topic of the last answer is kept, and the account in the new message replaces the old one. |
| 5 | 38 | "Kaghzat" was not known in this spelling. The SBP table of papers for businesses (pages 15 to 17) was in the database, but the app never read it. | Questions about papers go to the rules, and the app reads this table. |
| 6 | 32, 36, 37 | 32 and 37: a word check wanted the customer's words in the rule, also for rules that hold for everybody. 36: the model called a rule that allows only one thing "not about the question". | The word check is only for rules with a condition ("in case ..."). A "no" that comes from an "only" rule for the named account gets no note. |

## New questions

| Point | No. | At first sight | Now |
|---|---|---|---|
| 1 | N1 | wrong | fixed after it failed |
| 1 | N7 | wrong (asked a question back) | fixed after it failed |
| 2 | N2 | fits the expected answer | same |
| 3 | N3 | fits in run 1, asked a question back in run 2 | fixed after it failed |
| 3 | N8 | fits the expected answer | same |
| 4 | N4 | wrong (costs of another account) | fixed after it failed |
| 4 | N9 | fits the expected answer | same |
| 5 | N5 | fits, but see below | same |
| 6 | N6 | fits the expected answer | same |
| 6 | N10 | fits the expected answer | same |

Only a question that was right at first sight shows that a fix is general. For point 1 there is none: both new questions failed first. "Fits" is the view of the assistant that made the fixes, not a score.

## Still wrong or not sure

- **Point 1 is the weakest.** A customer who describes a fee in quite different words can still get the wrong fee or a question back. The word check covers four fees. The others depend on the model.
- **23:** The fees are right, but the app does not add them up to the yearly total (PKR 6,775). It never adds up a year.
- **10, N1, N4:** The right fee is there, between several lines for foreign currency that nobody asked for.
- **N5:** The rule for a partnership that is not registered is missing. The PDF says that this must be written on the form. The database row does not have that sentence in its exact words.
- **N8:** It also says that the account service charge was not found.
- **The same model can read the same question in different ways.** No. 10 was right in run 1 and wrong in run 2. The recorded readings of both runs give the right answer now (checked without a model).
- **Not tested with `gpt-oss-120b`:** N8, N9 and N10, and the final answers of 10, 23, 38, N3, N5 and N7. These came from Gemini.
- Only these questions were sent again, not all 50.

## Tests

All 33 offline test groups pass. 75 new checks are in part 12 of `tests/test_router.py`, with other wording than the evaluation questions.
