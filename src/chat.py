"""Phase 2 step 5: chat in the terminal.

    python src/chat.py            # "new" starts a new chat, "exit" ends
    python src/chat.py --log      # also shows the route and which model answered
    python src/chat.py --model gemini    # only this model of the chain in llm.py (120b, gemini, gemini-3.1 or 20b)
"""
import argparse
import os
import sys
import uuid

os.environ.setdefault("HF_HUB_DISABLE_PROGRESS_BARS", "1")  # no loading bars of the search model between the answers
os.environ.setdefault("TQDM_DISABLE", "1")

import llm
from router import reply


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stdin.reconfigure(encoding="utf-8")
    args = argparse.ArgumentParser()
    args.add_argument("--log", action="store_true", help="show the route, the known values and the models")
    args.add_argument("--model", help="use only this model of the chain in llm.py; a part of the name is enough")
    args = args.parse_args()
    llm.force(args.model)
    chat = str(uuid.uuid4())
    print("Bankora: fees of HBL, UBL, MCB, Allied and Meezan, card costs abroad, and banking rules. 'new' = new chat, 'exit' = end.")
    while True:
        try:
            message = input("\nYou: ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if message.lower() in ("exit", "quit"):
            break
        if message.lower() == "new":
            chat = str(uuid.uuid4())
            print("New chat.")
        elif message:
            try:
                state = reply(message, chat)
            except Exception as e:  # the text of an error can name the server, so only its kind is shown
                print(f"\nBankora: Something went wrong ({type(e).__name__}). Please try again.")
                continue
            print(f"\nBankora: {state['reply']}")
            if args.log:
                print(f"[route {state['route']}; known {state['known']}; {'; '.join(state['log'])}]")


if __name__ == "__main__":
    main()
