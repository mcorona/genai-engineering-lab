"""The programs of this week are imported from their folder."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).absolute().parents[1] / "baseline"))
