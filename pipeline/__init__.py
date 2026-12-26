"""How the data was made. Run the scripts as modules from the top folder: python -m pipeline.check.check_sbp"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:  # the scripts use modules of the app, such as db and search
    sys.path.insert(0, str(ROOT / "src"))
