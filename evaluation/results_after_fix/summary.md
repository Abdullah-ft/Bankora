# Evaluation run after the bug fixes, 27 December 2026

The answers are not scored. The columns "score" and "note" in `answers.csv` are empty.

| | |
|---|---:|
| Questions | 50 |
| Answered | 50 |
| Failed | 0 |
| Model calls | 58 |

"Answered" means that the app gave a reply without an error. It does not mean that the reply is right.

## Calls per model

| Model | Calls |
|---|---:|
| `openai/gpt-oss-120b` | 58 |
| `gemini-3.5-flash-lite` | 0 |
| `gemini-3.1-flash-lite` | 0 |
| `openai/gpt-oss-20b` | 0 (blocked for this run) |

All 58 calls gave an answer (HTTP 200). `openai/gpt-oss-120b` answered all 50 questions. 42 questions used one call. Nos. 32 to 37, 39 and 40 used two: one to understand the question, one to write the answer from the SBP text.

The daily limit was not reached. No question is left.

## How it was run

Each question went to `router.reply`, the function that the website calls for a chat message. The model order was the app's normal order, except that the last model, `gpt-oss-20b`, was blocked. Each follow-up (2, 6, 22, 26, 33, 42) was sent in the same chat, right after its parent question. The calls were spaced to stay within the per-minute limits. The database was only read.

**There was one earlier run.** By a mistake in the run script, `gpt-oss-120b` was left out, and 58 calls went to `gemini-3.5-flash-lite`. That run is not in these files. One more fix for no. 35 was made after it, and then all 50 questions were sent again with the right order.

## Comparing with the first run

The first run (`evaluation/results/`) used only Gemini. This run used `gpt-oss-120b`. A different answer can come from a fix or from the other model.

## Seen in the answers, not fixed

- **2:** The follow-up lost the card and lists all HBL debit cards.
- **9, 10, 11:** The model chose another fee than the one asked for, so the app says "not found in PDF".
- **8, 23:** The app asks a question back and gives no fee.
- **18:** The title is still "Meezan Visa Student Card".
- **26:** The answer is a list of MCB accounts and does not stay with MCB One.
- **32:** The rule is quoted, with a note that it is not about exactly this question.
- **35:** The SBP rule is there (page 19), but a table of foreign ATM fees comes first.
- **38:** The model read this SBP question as a question about bank accounts. The app asks which bank and gives no rule.
