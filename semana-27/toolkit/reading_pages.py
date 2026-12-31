"""Render a checked page to stdout or compare it with its fixed repository copy."""
import argparse
import sys
from pathlib import Path

WEEK = Path(__file__).absolute().parents[1]
ROOT = WEEK.parent
sys.path[:0] = [str(WEEK / "toolkit"), str(ROOT / "semana-26/toolkit"), str(ROOT / "semana-25/register")]

from build_pages import markdown_table
from check_references import load


def check_page(page, text, problems, show):
    if show:
        print(text, end="")
        return 0
    if page.read_bytes() != text.encode("utf-8"):
        problems.append(f"{page.name} is stale: review the output of --print")
    print("\n".join(problems) or f"{page.name} checked")
    return int(bool(problems))


def run(argv, file, page, render):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--print", action="store_true", dest="show")
    args = parser.parse_args(argv)
    try:
        text, problems = render(load(file))
        return check_page(page, text, problems, args.show)
    except (OSError, ValueError, TypeError, KeyError):
        print("Invalid or missing page or input record", file=sys.stderr)
        return 1
