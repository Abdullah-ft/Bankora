"""The switches of the server. They come from the environment of the program, and each one is safe when it is missing.

BANKORA_PROXY_KEY     A long random text that the website sends with each request (the same variable is set for the website).
                      Missing: only programs on this computer are served.
BANKORA_DOCS=1        Shows /docs, /redoc and /openapi.json. Only for work on your own computer.
BANKORA_SHARED=1      Counts the limits and keeps the log and the conversations in the database. For more than one server, or a server that is stopped and
                      started by its host. Needs sql/04_bankora_api.sql.
BANKORA_DAY_VISITOR   Chat messages of one visitor in a day (50)
BANKORA_DAY_CALLS     Requests to the language models in a day, all visitors together (300). After that the answers are the simple ones.
"""
import os


def value(name):
    return (os.getenv(name) or "").strip()


def on(name):
    return value(name) == "1"


def number(name, default):
    given = value(name)
    return int(given) if given.isascii() and given.isdigit() else default
