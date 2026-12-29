"""Put week 26's module folder on the path. absolute(), not resolve(): mutator's worker tree is made of links."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).absolute().parents[1] / "toolkit"))
