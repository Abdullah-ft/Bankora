"""Tests the model of the search and its download. No database, no keys.

    python -m tests.test_model
"""
import hashlib
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

import get_model
import search

failed = done = 0


def show(ok, text, problem=None):
    global failed, done
    done += 1
    failed += not ok
    print(f"[{'PASS' if ok else 'FAIL'}] {text}" + (f": {str(problem)[:400]}" if problem is not None and not ok else ""), flush=True)


def test_vectors():
    texts = ["query: What does a cheque book cost?", "query: Cheque book ki fee kitni hai?", "query: " + "locker " * 900, "query: ہوائی جہاز"]
    vectors = np.array([[float(x) for x in v.strip("[]").split(",")] for v in search.embed(texts)])
    show(vectors.shape == (4, 384) and np.allclose(np.linalg.norm(vectors, axis=1), 1, atol=1e-5), "384 numbers and length 1, also for a text that is too long", vectors.shape)
    show(vectors[0] @ vectors[1] > vectors[0] @ vectors[3] + 0.03, "the same question in Roman Urdu is nearer than another subject", vectors @ vectors.T)
    alone = np.array([float(x) for x in search.embed(texts[:1])[0].strip("[]").split(",")])
    show(np.allclose(alone, vectors[0], atol=2e-3), "a text has the same vector alone and next to longer ones", np.abs(alone - vectors[0]).max())
    show(search.tokens("cheque book") > 2 and search.tokens("locker " * 900) > search.LONGEST, "tokens() counts the whole text", search.tokens("cheque book"))


def test_download():
    """From files on this computer instead of the internet"""
    with tempfile.TemporaryDirectory() as folder:
        source, target = Path(folder) / "source.bin", Path(folder) / "model"
        source.write_bytes(b"the model")
        right = hashlib.sha256(b"the model").hexdigest()
        files = {"a.bin": (source.as_uri(), right)}
        get_model.fetch(files, target)
        show((target / "a.bin").read_bytes() == b"the model", "a missing file is downloaded")
        source.unlink()
        get_model.fetch(files, target)
        show(True, "a file that is there is not downloaded again")
        source.write_bytes(b"something else")
        try:
            get_model.fetch({"b.bin": (source.as_uri(), right)}, target)
            show(False, "a file with another content is refused")
        except SystemExit as e:
            show("b.bin" in str(e) and [p.name for p in target.iterdir()] == ["a.bin"], "a file with another content is refused, and nothing of it stays", [p.name for p in target.iterdir()])
    show(all(len(h) == 64 and "/resolve/main/" not in url for url, h in get_model.FILES.values()), "the real files have a fixed version and a checksum")


def test_light():
    code = "import sys; sys.path.insert(0, 'src'); from api import main; import search; search.load(); print(sorted({'torch', 'transformers', 'sentence_transformers', 'sklearn', 'scipy', 'pandas', 'supabase'} & set(sys.modules)))"
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, cwd=Path(__file__).resolve().parents[1])
    show(out.stdout.strip().endswith("[]"), "the server starts and embeds without torch and other large packages", out.stdout[-300:] + out.stderr[-300:])


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    for test in (test_vectors, test_download, test_light):
        test()
    print(f"\n{done - failed} of {done} passed.")
    sys.exit(bool(failed))
