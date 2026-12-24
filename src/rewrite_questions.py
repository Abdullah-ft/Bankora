"""Phase 2 step 2b: rewrites each test question into one plain English banking question.
The model only gets the fixed prompt and the question: no chunks, no expected ids, no bank field.

    python src/rewrite_questions.py               # makes data/extracted/question_rewrites.json, once
    python src/rewrite_questions.py --overwrite   # asks the models again

Groq (GROQ_MODEL) is asked first. If it fails or hits a limit, OpenRouter (OPENROUTER_MODEL) gets the same prompt.
"""
import argparse
import json
import os
import sys
import time
from pathlib import Path

import httpx
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
QUESTIONS = ROOT / "data/extracted/retrieval_questions.json"
OUT = ROOT / "data/extracted/question_rewrites.json"
PAUSE = 3  # seconds between questions, for the free limit of Groq
# One fixed prompt for all questions. Do not change it to raise the score.
PROMPT = """You rewrite questions that customers ask an assistant for banks in Pakistan.
The question can be in English, in Roman Urdu or in a mix of both.
Rewrite it as one plain English question with the usual banking words.
Keep the meaning. Keep every number and every bank, account and card name.
Do not answer the question. Do not add facts, conditions or guesses.
Return only the rewritten question, on one line."""


def providers():
    """[(name, address, key, model)], in the order in which they are asked"""
    load_dotenv(ROOT / ".env")
    # .env spells it OpenRouter_API_KEY; Windows ignores the case of the name, other systems do not
    router_key = os.getenv("OPENROUTER_API_KEY") or os.getenv("OpenRouter_API_KEY")
    return [("groq", "https://api.groq.com/openai/v1/chat/completions", os.getenv("GROQ_API_KEY"), os.getenv("GROQ_MODEL")),
            ("openrouter", "https://openrouter.ai/api/v1/chat/completions", router_key, os.getenv("OPENROUTER_MODEL"))]


def ask(url, key, model, question):
    """(rewrite, None) or (None, why it failed). The key is never part of the reason."""
    if not key or not model:
        return None, "key or model name is missing in .env"
    try:
        answer = httpx.post(url, headers={"Authorization": f"Bearer {key}"}, timeout=60, json={
            "model": model, "temperature": 0, "max_tokens": 1500,
            "messages": [{"role": "system", "content": PROMPT}, {"role": "user", "content": question}]})
        if answer.status_code != 200:
            return None, f"HTTP {answer.status_code}"
        text = (answer.json()["choices"][0]["message"]["content"] or "").strip()
    except (httpx.HTTPError, KeyError, IndexError, ValueError) as e:
        return None, type(e).__name__
    if not text or "\n" in text:
        return None, "the answer is empty or not one line"
    return text, None


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    args = argparse.ArgumentParser()
    args.add_argument("--overwrite", action="store_true", help="ask again, although the file exists")
    if OUT.exists() and not args.parse_args().overwrite:
        sys.exit(f"{OUT.name} exists. Use --overwrite only if you want new rewrites.")

    asked = providers()
    rewrites = []
    for q in json.loads(QUESTIONS.read_text(encoding="utf-8")):
        failed = []
        for name, url, key, model in asked:
            text, why = ask(url, key, model, q["question"])
            if text:
                break
            failed.append(f"{name}: {why}")
        else:
            sys.exit(f"Question {q['no']}: no model gave a rewrite ({'; '.join(failed)}). Nothing saved.")
        rewrites.append({"no": q["no"], "question": q["question"], "rewrite": text, "provider": name, "model": model,
                         "failed_before": failed})
        print(f"{q['no']:2} {name:10} {q['question']}\n              {text}" + (f"   [{'; '.join(failed)}]" if failed else ""))
        time.sleep(PAUSE)
    OUT.write_text(json.dumps({"prompt": PROMPT, "temperature": 0, "rewrites": rewrites}, indent=2, ensure_ascii=False),
                   encoding="utf-8")
    print(f"Saved {len(rewrites)} rewrites.")


if __name__ == "__main__":
    main()
