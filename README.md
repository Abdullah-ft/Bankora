# Bankora

Bankora compares the charges of five banks in Pakistan (HBL, UBL, MCB, Allied and Meezan) and explains the account-opening rules of the State Bank of Pakistan (SBP). Every fee and rule comes with the page of the official document it was taken from. You can ask in English or in Roman Urdu.

The fees are valid from 1 January to 30 June 2027. This is a final project for Atomcamp.

## What it does

| Page | What you get |
|---|---|
| Chat (`/chat`) | Answers about fees, total costs, accounts and SBP rules, with comparison tables |
| Calculator (`/calculator`) | What an account costs in a year, and 2 or 3 accounts side by side |
| International (`/international`) | What a debit card payment abroad costs, in rupees or dollars, with the taxes |

## Where to look first

1. `src/router.py`: how a question becomes an answer
2. `src/tools/`: the three tools of the router (fee, cost, rule search)
3. `src/calculator.py`: the yearly cost, in plain code
4. `pipeline/README.md`: how the fees got from the PDFs into the database
5. `tests/test_router.py`: what the answers must and must not say

## How a question is answered

```mermaid
flowchart TD
    Q[Question] --> P["privacy.py: masks private numbers"]
    P --> U["router.py, understand: language model, call 1"]
    U -->|fee| F["fee_lookup: SQL tables"]
    U -->|cost| C["cost_calculator: SQL tables and code"]
    U -->|rules| S["regs_search: text search in the SBP rules"]
    U -->|account| A["accounts.py: SQL tables"]
    U -->|outside the topic| R[A polite no]
    F --> W1[The program writes the answer]
    A --> W1
    C --> W2["Language model, call 2"]
    S --> W2
    W2 --> N["answers.py: checks the numbers"]
    W1 --> E[Answer with the source page]
    N --> E
```

- **Numbers come from the database, never from the language model.** The code adds up totals and taxes. When a model writes the text, the program checks the numbers in it.
- **Rules** are found by meaning, with the model multilingual-e5-small, in 322 pieces of text. The right piece is among the first five for all 30 test questions.
- **If a detail is missing**, all cases are shown together. The chat asks back only if there is no useful answer without it.
- **If a language model is at its limit**, the next one in `src/llm.py` is asked.
- **Private numbers** (CNIC, card, account, phone) are masked before anything is sent to a language model.
- **The calculator pages use no language model.**

## Project structure

```
bankora/
  src/               the running app, and nothing else
    api/             web server: routes, limits, log, protection
    tools/           fee lookup, cost calculator, rule search, tax
  pipeline/          how the data was made
    rows/            fees and facts read from the PDFs and websites
    extract/         PDF to data, and the pieces of text for the search
    check/           checks against the PDFs
    load/            loading into Supabase
    search_eval/     experiments that chose the search
  tests/             all Python tests
  web/               the website (Next.js), with its own browser tests
  sql/               the database, in the order 01 to 04
  data/              the PDFs and the data taken from them
  docs/              DEPLOY.md, and the plan of phase 2 as history
```

The files in `src/`:

| File | Job |
|---|---|
| `api/main.py` | Routes of the API, entry point on Vercel |
| `api/guard.py` | Conversations and limits |
| `api/logs.py` | One log line per request, without personal data |
| `api/shield.py` | Key check, size limit, headers |
| `router.py` | LangGraph router: message in, answer out |
| `answers.py` | The texts of the answers, and the number check |
| `accounts.py` | Answers about accounts, in the chat |
| `compare.py` | Tables with several banks, **in the chat** |
| `yearly.py` | Yearly cost, **in the chat** |
| `calculator.py` | Yearly cost, on the **calculator page** |
| `account_compare.py` | 2 or 3 accounts side by side, on the **calculator page** |
| `card_abroad.py`, `exchange.py` | The international page and the dollar rate |
| `search.py`, `get_model.py` | Rule search, and the download of its model |
| `llm.py` | The language models and their order |
| `privacy.py` | Masks private numbers |
| `settings.py`, `db.py` | Switches and the database connection |
| `chat.py` | The chat in the terminal |

## How to run it

You need Python 3.13, Node.js, and a Supabase database that is filled (see `pipeline/README.md`). All commands start in the top folder.

1. Install:

   ```powershell
   python -m venv .venv
   .venv\Scripts\python -m pip install -r requirements.txt
   cd web; npm install; cd ..
   ```

2. Make a file `.env` in the top folder with `SUPABASE_DB_URL`, `GROQ_API_KEY` and `GEMINI_API_KEY`. Never commit or share it.

3. Start the API. The first start downloads the search model (about 250 MB).

   ```powershell
   .venv\Scripts\python -m uvicorn api.main:app --app-dir src --port 8000
   ```

4. Start the website in a second window, then open http://localhost:3000.

   ```powershell
   cd web
   npx next build
   npx next start -p 3000
   ```

To chat in the terminal instead: `.venv\Scripts\python src/chat.py`

## Tests

Tests and pipeline scripts run as modules, from the top folder:

```powershell
.venv\Scripts\python -m tests.test_calculator
.venv\Scripts\python -m tests.test_router offline 1
```

- Most tests read the real database. They keep no change in it.
- `test_router offline` takes one part from 1 to 10. Without a number it runs all parts. `live` asks the real language models.
- The browser tests need no API: `cd web`, `npx next build`, `npx playwright test`.

## Online

One Vercel project runs both parts: the website is public, the API is private. The steps are in `docs/DEPLOY.md`.

## Rules of the project

- A fee that was not found is shown as "not found", never as "free".
- Each list of fees keeps its own dates of validity.
- Bankora gives information, not financial advice. The bank's own schedule of charges decides.
