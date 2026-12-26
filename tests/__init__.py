"""Tests. Run them as modules from the top folder: python -m tests.test_router offline 1"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:  # the tests import the modules of the app by their short names
    sys.path.insert(0, str(ROOT / "src"))
