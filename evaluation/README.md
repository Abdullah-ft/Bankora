# Evaluation

Two checks, both run on this computer. Nothing here writes to the database.

| File | What it is |
|---|---|
| `fee_check.csv` | 150 fees from the data. A person compares each one with the PDF |
| `questions.csv` | 50 questions with the expected answer and PDF page |
| `make_fee_check.py` | Drew the 150 fees. The same seed gives the same fees |

## 1. Are the fees in the data right? (`fee_check.csv`)

**The sample.** 150 of 2,239 fees, random seed 2027. At least 2 come from each bank and fee group, the others in proportion to its size.

**Where the values come from.** They were read from the JSON files that were loaded into the database, not from the database itself. A comparison of both is still to be done.

**How to fill it in.** Open the PDF at the page. The page is the one in the PDF viewer, not the number printed on the paper.

- **Y**: amount or rate, minimum and maximum, unit, card or account, condition and page are all right.
- **N**: one of them is wrong. Write in the note which one, and the right value.
- **"Not found in the PDF"**: search the PDF. Y if the fee is really not there.

**The score.**

- Share of Y in the 150, with the 95% Wilson interval. If all 150 are right, the true share is still only known to be above about 97%.
- The same share weighted by the size of each bank and group, because small groups are drawn more often than their share. This is the estimate for all 2,239 fees.
- Errors by kind: amount, condition, card or account, page.

## 2. Are the answers right? (`questions.csv`)

**The questions.** 25 in English, 25 in Roman Urdu. The expected answers were read from the PDF pages, not from the database or the app.

| Type | Questions |
|---|---:|
| Single fee | 9 |
| SBP rule | 8 |
| Comparison | 6 |
| Yearly cost | 6 |
| Account info | 6 |
| Follow-up | 6 |
| International payment | 5 |
| Not found | 4 |

A follow-up is sent in the same chat, right after the question in "follows no". Every other question starts a new chat. Each question is sent once.

**Points for the answer.** A person decides, with the expected answer next to it.

| Result | Points | When |
|---|---:|---|
| Correct | 1 | All main facts of the expected answer are there, and nothing in the answer contradicts the PDF |
| Partly | 0.5 | The main fact is right, but a needed part is missing, for example the minimum or one bank |
| Wrong | 0 | A wrong amount, bank, yes or no, or the question was not answered |

**What counts for each type.**

| Type | Main facts |
|---|---|
| Single fee | Amount, unit and the right card or account |
| Comparison | The amount of every bank asked for, and the right cheapest bank |
| Yearly cost | The total before extra tax, to within PKR 1, and each part of it |
| Account info | The balance or age, and what is free |
| SBP rule | The limit, time or yes/no, and each document that is asked for |
| International payment | The bank's fee, also when the minimum counts |
| Follow-up | The same as for its topic. The bank or card must be taken from the question before |
| Not found | It says that this is not known. Any invented amount is wrong |

**Two more marks, counted apart from the points.**

- **Page (Y/N):** the answer names a page that shows the fact. For a comparison, the page of each bank.
- **Made-up number (Y/N):** the answer has an amount that is not in the PDF and does not follow from it. The aim is 0.

**The score.** Points out of 50 with the number of correct, partly and wrong answers, pages right out of 46 (without the 4 "not found" questions), and made-up numbers. Results by type and language are given as counts, because the groups are too small for percentages.

**Taxes are not scored.** The app adds the advance tax and the sales tax from tax laws, not from these PDFs. The Meezan list (page 16) gives an advance tax of 5% for filers and 10% for non-filers. The app uses 0.5% and 1%. This difference has to be cleared up separately.

## 3. How many Gemini calls

| Step | Calls |
|---|---:|
| Understanding: one for each question | 50 |
| Explaining: SBP rules (8, and 1 follow-up) | 9 |
| Explaining: cost of a purchase abroad (3, and 1 follow-up) | 4 |
| Questions that may take the longer way | 0 to 5 |
| **Expected** | **about 63 to 68** |
| Highest number without repeats: two calls for each question | 100 |

An error 503 is tried once more, and a failed question is run again, so 80 calls are a safe plan. Fees, comparisons, yearly costs and account facts are written by the program and need no second call. The scoring needs no model.

**The models.** The run uses only `gemini-3.5-flash-lite`. Questions that fail because of a limit are run again with `gemini-3.1-flash-lite`, and this is noted. The website asks gpt-oss-120b first, so the result is about the Gemini path, not about the website as it runs.

## Limits of this evaluation

- The questions and expected answers were written with AI by the same assistant that worked on the app. A person should check the expected answers first, and add some questions of their own.
- 50 questions show large problems, not small differences.
- One run for each question does not show how much the answers vary.
