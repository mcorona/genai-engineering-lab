"""Put week 23's module folders on the path. absolute(), not resolve(): mutator's worker tree is made of links."""
import sys
from pathlib import Path

WEEK = Path(__file__).absolute().parents[1]
for folder in ("skill_map", "labs", "live", "study"):
    sys.path.insert(0, str(WEEK / folder))
