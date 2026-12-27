<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="web/public/logo-dark.svg">
  <img src="web/public/logo-light.svg" alt="Bankora" width="340">
</picture>

### Know the bank fee before you pay it

Bankora compares the charges of five banks in Pakistan and explains the account-opening rules of the State Bank of Pakistan.<br>
Every fee and rule comes with the PDF page it was taken from. Ask in English or Roman Urdu.

![Python](https://img.shields.io/badge/Python-3.13-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.168-009688?logo=fastapi&logoColor=white)
![LangGraph](https://img.shields.io/badge/LangGraph-1.3-1C3C3C?logo=langgraph&logoColor=white)
![ONNX Runtime](https://img.shields.io/badge/ONNX_Runtime-1.32-005CED?logo=onnx&logoColor=white)
![Hugging Face](https://img.shields.io/badge/multilingual--e5--small-search-FFD21E?logo=huggingface&logoColor=black)
![Gemini](https://img.shields.io/badge/Gemini-3.5_and_3.1_Flash_Lite-4285F4?logo=googlegemini&logoColor=white)<br>
![Next.js](https://img.shields.io/badge/Next.js-16.5-000000?logo=nextdotjs&logoColor=white)
![React](https://img.shields.io/badge/React-19-20232A?logo=react&logoColor=61DAFB)
![TypeScript](https://img.shields.io/badge/TypeScript-5-3178C6?logo=typescript&logoColor=white)
![Tailwind CSS](https://img.shields.io/badge/Tailwind_CSS-4-0F172A?logo=tailwindcss&logoColor=38BDF8)
![Supabase](https://img.shields.io/badge/Supabase-Postgres_+_pgvector-1F2937?logo=supabase&logoColor=3FCF8E)
![Vercel](https://img.shields.io/badge/Vercel-hosting-000000?logo=vercel&logoColor=white)

**Live site:** https://bankora-three.vercel.app/ &nbsp;·&nbsp; Final project for Atomcamp

</div>

<p align="center">
  <img src="docs/screenshots/home.png" alt="The home page of Bankora" width="860">
</p>

> [!IMPORTANT]
> The fees are valid from **1 January to 30 June 2027**. Bankora is a student project. It is not affiliated with any bank or with SBP, and it gives no financial advice. Always confirm a fee with your bank.

## Contents

| Part | Sections |
|---|---|
| **The project** | [Problem](#-problem) · [Features](#-features) · [Screenshots](#-screenshots) · [Banks covered](#-banks-covered) |
| **How it works** | [Tech stack](#-tech-stack) · [Architecture](#-architecture) · [How a question is answered](#-how-a-question-is-answered) · [How the search was chosen](#-how-the-search-was-chosen) · [Data pipeline](#-data-pipeline) · [Project structure](#-project-structure) |
| **Use it** | [Run it on your computer](#-run-it-on-your-computer) · [Environment variables](#-environment-variables) · [Deployment](#-deployment) · [Security and privacy](#-security-and-privacy) |
| **Quality and limits** | [Tests and results](#-tests-and-results) · [Limitations](#-limitations) · [Future work](#-future-work) · [Disclaimer](#-disclaimer) |

## 🎯 Problem

Each bank publishes its charges as a long PDF. The five schedules used here have **216 pages** together, and each bank uses its own names, tables and conditions. This makes simple questions hard:

- What will this account cost me in a year?
- Which bank takes the least when I pay on a foreign website?
- Which papers do I need to open an account, and may a bank refuse me?

Bankora is for people in Pakistan who have a bank account or want to open one: students, employees, freelancers, and anyone who pays online in another currency. It answers in plain words and shows the page, so you can check the answer yourself.

## ✨ Features

| Feature | What you get |
|---|---|
| **Chat** | Answers about fees, total costs, accounts and SBP rules. It remembers the conversation, so "and UBL?" works as the next question |
| **Bank comparison** | Name several banks, or none, and the chat shows them in one table |
| **Yearly calculator** | What an account costs in a year for the way you use it, line by line, for 44 accounts |
| **Account comparison** | 2 or 3 accounts of the same type next to each other |
| **International payments** | Bank fee and taxes for a debit card payment abroad at all five banks, in rupees or US dollars |
| **Sources** | The PDF page of each fee and rule, and the original words of the SBP text |
| **Two languages** | The website and the answers are in English or Roman Urdu |
| **Light and dark theme** | On all pages |

## 📸 Screenshots

The questions and amounts are examples, made for these pictures. The fees are the published ones.

| Chat | Calculator |
|---|---|
| <img src="docs/screenshots/chat.png" alt="Chat: the extra cost of a purchase of PKR 30,000 with an HBL debit card"> | <img src="docs/screenshots/calculator.png" alt="Calculator: the yearly cost of a UBL Asaan Account"> |
| **The extra cost of a purchase abroad**, part by part | **The yearly cost of one account**, with the page of each fee |

| International |
|---|
| <img src="docs/screenshots/international.png" alt="International: the extra cost of a payment of PKR 30,000 at five banks"> |
| **One payment at all five banks**, from the lowest to the highest total |

## 🏦 Banks covered

| Bank | Fees in the data | Pages of the schedule | Fee lists included | Accounts in the calculator |
|---|---:|---:|---|---:|
| HBL | 494 | 33 | Conventional | 8 |
| UBL, with UBL Ameen | 721 | 93 | Conventional (431) and Islamic (290) | 13 |
| MCB | 379 | 42 | Conventional | 4 |
| Allied Bank | 411 | 25 | Conventional | 14 |
| Meezan Bank | 234 | 23 | Islamic | 5 |
| **Total** | **2,239** | **216** | | **44** |

The rules for opening an account come from the *SBP Consolidated Customer Onboarding Framework* (21 pages).

<details>
<summary><b>What the fees are about</b></summary>
<br>

| Group | Fees |
|---|---:|
| Moving money and ATM | 718 |
| Cards | 622 |
| Account upkeep | 566 |
| Money from and to other countries | 124 |
| Penalties | 111 |
| Paying abroad by card | 98 |

Each fee has a status, so a gap is never taken for a free service:

| Status | Fees | Meaning |
|---|---:|---|
| Charged | 1,155 | The schedule gives an amount or a rate |
| Free | 990 | The schedule says that it is free |
| Not found | 72 | The schedule does not give it. **This does not mean that it is free** |
| At actual | 14 | The bank passes on the real cost |
| Not offered | 8 | The bank does not offer it |

The data also has 1,059 facts about accounts, 178 rows of SBP rules, 322 pieces of text for the rule search, and 9 tax rates.

</details>

## 🧰 Tech stack

| Part | Technology | Why |
|---|---|---|
| Website | Next.js 16, React 19, TypeScript, Tailwind CSS 4, shadcn/ui | Pages are built ahead of time. The browser only talks to the website, never to the API |
| API | FastAPI, Python 3.13 | Checks each request, and calls the same Python code as the tests |
| Router | LangGraph | Each kind of question has its own path, made of small steps that can be tested alone |
| Language models | gpt-oss-120b and gpt-oss-20b (Groq), Gemini 3.5 and 3.1 Flash Lite (Google) | They are asked in a fixed order. If one is at its limit or fails, the next one is asked |
| Rule search | multilingual-e5-small with ONNX Runtime | Best of three small models on our questions, and it understands Roman Urdu. ONNX needs no PyTorch on the server |
| Database | Supabase: Postgres with pgvector | Fees, taxes, rules and the search vectors are in one place |
| PDF reading | PyMuPDF, pypdfium2 | Cut the text out of the schedules, and check it a second time |
| Browser tests | Playwright | The real website is tested against fixed answers |
| Hosting | Vercel | One project runs the website and the API |

## 🧭 Architecture

```mermaid
flowchart LR
    V([Visitor]) --> W

    subgraph Vercel
        W["Website<br/>Next.js, public"] -->|secret key| A["API<br/>FastAPI, private"]
        A --> R["Router and calculators<br/>Python"]
        R --> E["Search model<br/>e5-small, ONNX"]
    end

    R -->|fees, taxes, rules| D[("Supabase<br/>Postgres + pgvector")]
    E -->|vectors| D
    R -->|"masked text only"| L["Language models<br/>Groq, Gemini"]
    A -->|dollar rate| F["Frankfurter<br/>exchange rates"]
```

- The website is the only public part. Online, the API refuses every request that does not show the secret key.
- The two calculators use **no language model**. They read the database and calculate in Python.
- The dollar rate is only a proposal. The visitor can change it.

<details>
<summary><b>The routes of the API</b></summary>
<br>

| Route | What it does |
|---|---|
| `POST /chat` | Answers one message |
| `POST /chat/new` | Forgets the conversation |
| `GET /calculator/options` | Banks, accounts and cards |
| `POST /calculator` | Yearly cost of one account |
| `POST /calculator/compare` | The same for 2 or 3 accounts |
| `POST /calculator/balance` | From which average balance the costs change |
| `GET /calculator/abroad` | The fee of each bank for a payment abroad |
| `POST /calculator/abroad` | The cost of one payment at each bank |
| `GET /calculator/abroad/rate` | Rupees for one dollar |
| `GET /health` | Is the model loaded, and does the database answer |

</details>

## 💬 How a question is answered

```mermaid
flowchart TD
    Q([Question]) --> P["Mask private numbers"]
    P --> U["Understand the question<br/>language model, call 1"]

    U -->|fee| F["Fee lookup<br/>SQL"]
    U -->|cost| C["Cost calculator<br/>SQL and code"]
    U -->|rule| S["Rule search<br/>vectors"]
    U -->|account| A["Account facts<br/>SQL"]
    U -->|other topic| X["Say what Bankora can answer"]

    F --> T["The program writes<br/>the answer"]
    A --> T
    C --> M["Write the explanation<br/>language model, call 2"]
    S --> M
    M --> K{"Do the numbers<br/>match the sources?"}
    K -->|yes| O([Answer with its source])
    K -->|no| Z["Take the wrong part out"]
    Z --> O
    T --> O
```

1. **Private numbers are masked first**, before a model, the search or the memory gets the message.
2. **The first model call only understands the question**: the topic, the bank, the service. It also writes the question in plain English for the search.
3. **Fees come from the database.** The program writes them into the answer. Sums and taxes are worked out in Python.
4. **The second model call** explains costs and rules. The program then compares the numbers in the text with the sources. A part that does not fit is taken out.
5. **If a detail is missing**, the answer shows all cases, for example filer and non-filer. The chat only asks back when there is no useful answer without it.
6. **If no language model answers**, the visitor gets a simpler answer. The fees in it still come from the database.

## 🔍 How the search was chosen

The rule search was measured on 30 questions, 13 in English and 17 in Roman Urdu. "Top 5" means that a right piece of text is among the first five.

**Step 1: the model.** Each model searched with the original question only.

| Model | Top 1 | Top 3 |
|---|---:|---:|
| all-MiniLM-L6-v2 | 13 / 30 | 21 / 30 |
| bge-small-en-v1.5 | 19 / 30 | 24 / 30 |
| **multilingual-e5-small** | **21 / 30** | **24 / 30** |

**Step 2: the setup.** All three use multilingual-e5-small, with the original question and its English version.

| Setup | Top 1 | Top 3 | Top 5 | Time for one question |
|---|---:|---:|---:|---:|
| **Vectors only (in use)** | 24 / 30 | **28 / 30** | **30 / 30** | **0.16 s** |
| With keyword search (BM25) | 22 / 30 | 27 / 30 | 29 / 30 | 0.19 s |
| With keyword search and reranker | **25 / 30** | 27 / 30 | 28 / 30 | 1.46 s |

> [!NOTE]
> **Hybrid search with a reranker was built and tested, and it is switched off because it scored worse.** It found one more right text at place 1, but it lost two in the top 5, took about nine times as long and needed about 600 MB more memory. The switch is `HYBRID` in `src/search.py`.

The times were measured on one computer, with the database online.

## 📊 Data pipeline

```mermaid
flowchart LR
    PDF["6 PDFs<br/>237 pages"] --> X["Extract<br/>rows with page and words"]
    WEB["Bank websites<br/>account facts"] --> X
    X --> J["JSON files<br/>in data/extracted"]
    J --> C{"Check<br/>against the source"}
    C -->|problem| X
    C -->|fits| L["Load<br/>all or nothing"]
    L --> DB[("Supabase")]
```

1. **Extract.** The SBP rules and the first two groups of fees were read with a language model. The rows for cards, account upkeep, transfers and penalties, and the facts about accounts, were read page by page with Claude Code.
2. **Check.** Each group has a check script that compares the rows with the PDF, or with facts noted from its pages. Facts from websites are compared with saved copies of the pages.
3. **Load.** Each script replaces only its own rows, in one transaction. If something is wrong, nothing is changed.

The scripts and their order are in [`pipeline/README.md`](pipeline/README.md). The tables are in `sql/`.

## 📁 Project structure

```
bankora/
├── src/               the running app, and nothing else
│   ├── api/           web server: routes, limits, log, protection
│   └── tools/         fee lookup, cost calculator, rule search, tax
├── pipeline/          how the data was made
│   ├── rows/          fees and facts read from the PDFs and websites
│   ├── extract/       PDF to data, and the pieces of text for the search
│   ├── check/         checks against the PDFs
│   ├── load/          loading into Supabase
│   └── search_eval/   the experiments behind the search
├── tests/             Python tests
├── web/               the website, with its browser tests
├── sql/               the database, in the order 01 to 04
├── data/              the PDFs and the data taken from them
└── docs/              deploy guide, screenshots, and the first plan as history
```

**Where to look first:** `src/router.py` for the chat, `src/calculator.py` for the yearly cost, `tests/test_router.py` for what an answer must and must not say.

<details>
<summary><b>Every file of the app</b></summary>
<br>

| File in `src/` | Job |
|---|---|
| `api/main.py` | Routes of the API, entry point on Vercel |
| `api/guard.py` | Conversations and limits |
| `api/shield.py` | Size limit, security headers, one log line for each request |
| `api/logs.py` | Writes the log, without personal data |
| `router.py` | LangGraph router: message in, answer out |
| `answers.py` | Texts of the answers, and the number check |
| `accounts.py` | Answers about accounts, in the chat |
| `compare.py` | Tables with several banks, in the chat |
| `yearly.py` | Yearly cost, in the chat |
| `calculator.py` | Yearly cost, on the calculator page |
| `account_compare.py` | 2 or 3 accounts side by side, on the calculator page |
| `card_abroad.py` | The International page |
| `exchange.py` | The dollar rate |
| `search.py` | Rule search |
| `get_model.py` | Downloads the search model and checks its checksum |
| `llm.py` | The language models and their order |
| `privacy.py` | Masks private numbers |
| `settings.py` | Switches of the server |
| `db.py` | Database connection |
| `chat.py` | The chat in the terminal |

</details>

## 🚀 Run it on your computer

You need Python 3.13, Node.js 20 or newer, and a Supabase database that is filled ([how](pipeline/README.md)). The commands are for Windows PowerShell.

**1. Get the code and install**

```powershell
git clone https://github.com/Abdullah-ft/Bankora.git
cd Bankora
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
cd web; npm install; cd ..
```

**2. Make a file `.env`** in the top folder with the [names below](#-environment-variables). Never commit it.

**3. Start the API.** The first start downloads the search model (about 250 MB).

```powershell
.venv\Scripts\python -m uvicorn api.main:app --app-dir src --port 8000
```

**4. Start the website** in a second window, and open http://localhost:3000.

```powershell
cd web
npx next build
npx next start -p 3000
```

To chat in the terminal instead: `.venv\Scripts\python src/chat.py`

## 🔑 Environment variables

Only the names are listed here. Never put a value into a file that Git tracks.

| Name | Needed | What it is for |
|---|---|---|
| `SUPABASE_DB_URL` | Always | Address of the database |
| `GROQ_API_KEY` | For the chat | Language models at Groq |
| `GEMINI_API_KEY` | For the chat | Language models at Google |
| `BANKORA_PROXY_KEY` | Online | The secret between the website and the API. Without it, the API serves only its own computer |
| `BANKORA_SHARED` | Online | `1` keeps limits, log and conversations in the database |
| `BANKORA_DAY_VISITOR` | Optional | Chat messages of one visitor in a day (50) |
| `BANKORA_DAY_CALLS` | Optional | Requests to the language models in a day, all visitors together (300) |
| `BANKORA_DOCS` | Optional | `1` shows the API docs. Only for your own computer |
| `BANKORA_API` | Optional | Address of the API, for the website. Vercel sets it |

<details>
<summary><b>Only for the data pipeline</b></summary>
<br>

| Name | What it is for |
|---|---|
| `SUPABASE_URL`, `SUPABASE_PUBLISHABLE_KEY`, `SUPABASE_SECRET_KEY` | The check of a new database (`pipeline/check_supabase.py`) |
| `GROQ_MODEL` | Another model for the extraction |
| `OPENROUTER_API_KEY`, `OPENROUTER_MODEL` | Some of the search experiments |

</details>

## 🌐 Deployment

One Vercel project runs both parts, as described in `vercel.json`. The website is public and the API is private.

1. Run `sql/04_bankora_api.sql` once in Supabase. It adds the tables for limits, log and conversations, and a login for the API that can only read the data and call a few functions.
2. Import the repository in Vercel and add the environment variables.
3. Deploy. The build also downloads the search model.

All steps, the checks after them and a list of common problems are in [`docs/DEPLOY.md`](docs/DEPLOY.md).

## 🔒 Security and privacy

| Topic | What Bankora does |
|---|---|
| **Private numbers** | CNIC, card, account, IBAN and phone numbers are masked before a language model, the memory or the database gets the message |
| **Conversations** | With `BANKORA_SHARED`, only masked text is stored. It is deleted after 24 hours. Otherwise it is only in memory, and ends after 30 minutes without a message |
| **Log** | One line for each request: time, route, status, duration, topic and the model that answered. Never the message, the address of the visitor, a cookie or a key. It is deleted after 30 days |
| **Visitors** | The database gets a code in place of the address. The code changes every day |
| **Limits for one visitor** | 10 chat messages and 60 calculations in a minute, and 50 chat messages in a day |
| **Limits for all** | 8 answers at the same time, and 300 requests to language models in a day |
| **Access** | The API answers only the website, which shows a secret key. The browser never sees this key or the address of the API |
| **Database** | `sql/04_bankora_api.sql` turns on row level security and makes a login for the API that can not change fees or rules |
| **Browser** | A content security policy, no scripts from other websites, and a cookie that scripts can not read |

A name, a postal address or a number written in words is **not** recognised. Please do not type private data into the chat.

## 🧪 Tests and results

Results of 27 December 2026:

| Area | Test files in `tests/` | Passed |
|---|---|---:|
| Router and answers, with fake models | `test_router` (10 parts) | 300&nbsp;/&nbsp;300 |
| API | `test_api` | 97&nbsp;/&nbsp;98&nbsp;* |
| Tools | `test_tools` | 84&nbsp;/&nbsp;84 |
| Calculators | `test_calculator`, `test_account_compare`, `test_card_abroad`, `test_exchange` | 196&nbsp;/&nbsp;196 |
| Privacy | `test_privacy` | 76&nbsp;/&nbsp;76 |
| Security and conversations | `test_security`, `test_chats` | 82&nbsp;/&nbsp;82 |
| Search and model | `test_search`, `test_model` | 31&nbsp;/&nbsp;31 |
| Data in the database | `test_sbp`, `test_banks_*`, `test_tax_rate`, `test_accounts_g4` | 200&nbsp;/&nbsp;200 |
| Website, in a browser | `web/tests` (Playwright) | 95&nbsp;/&nbsp;95 |

\* One check looks for the keys of the local `.env` file in the answers. It was switched off in this run, so it counts as not passed.

One more probe was left out: it tries to write with the public key, to prove that the database refuses it.

```powershell
.venv\Scripts\python -m tests.test_calculator
.venv\Scripts\python -m tests.test_router offline 1      # one part, 1 to 10
cd web; npx next build; npx playwright test              # needs no API and no keys
```

Most Python tests read the real database, so they need `.env`. The browser tests use Microsoft Edge.

## 🚧 Limitations

- **One period only.** The fees end on 30 June 2027. New schedules must be added by hand.
- **Islamic fee lists** of HBL, MCB and Allied Bank are not in the data. The chat says so.
- **72 fees were not found** in the schedules. They are shown as "not found", and never as free.
- **The exchange rate gap** of a payment abroad is not published, so no total includes it.
- **Yearly totals are estimates** before extra tax. They take the same fees and balance for all 12 months.
- **The calculator leaves out** foreign currency, Roshan, business, priority and wallet accounts.
- **The International page** is only about ordinary rupee debit cards.
- **Some bank websites refused access.** Account facts that were only found in a web search are marked "not checked" and are not used as facts.
- **Not every row was compared by eye.** The rows were checked by scripts and with AI, so a mistake is possible.
- **The search test is small**: 30 questions, written for this project.
- **Language models can misunderstand a question.** Check the page that the answer names.

## 🔭 Future work

These are ideas, not promises:

- Add the schedules from July 2027, and keep the old ones for comparison
- Add the Islamic fee lists of HBL, MCB and Allied Bank
- Add more banks
- Test the search with more questions, written by other people
- Run the tests automatically on every push

## 📌 Disclaimer

Bankora is a student project for Atomcamp. It is **not affiliated with, sponsored by or approved by any bank or the State Bank of Pakistan (SBP)**.

It gives information and estimates, **not financial, legal or tax advice**. The fees come from the published schedules for **1 January to 30 June 2027** and can contain mistakes. What the bank's own schedule and your branch say is what counts.

The names and logos of the banks and of SBP belong to them. Where each logo and drawing comes from is written in [`web/public/banks/SOURCES.md`](web/public/banks/SOURCES.md) and [`assets/SOURCES.md`](assets/SOURCES.md).
