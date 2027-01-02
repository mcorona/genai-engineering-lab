"""Practice for the ISO/IEC 42001 Lead Implementer exam, with the lab's own questions (no exam content). Offline, $0.

    python semana-28/study/practice.py                            # the whole bank: 80 questions, with the weights of the exam
    python semana-28/study/practice.py --questions 20 --domain 3

The score is of this bank, whose author also wrote the guides. Only an official practice says how ready you are.
Press Ctrl+D to stop early. The results go to ~/.local/share/iso-42001/, outside the repository, because the repository is public.
"""
from __future__ import annotations

import argparse
import json
import random
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any

WEEK = Path(__file__).absolute().parents[1]
ROOT = WEEK.parent
sys.path[:0] = [str(WEEK / "exam"), str(ROOT / "semana-23" / "study")]

import build_exam_map as exam_map  # noqa: E402
import drill  # noqa: E402
from check_register import is_prose  # noqa: E402
from check_system import file_defect  # noqa: E402

LOG = Path.home() / ".local" / "share" / "iso-42001" / "drills.jsonl"
SOURCE = re.compile(r"https://([\w-]+\.)*(pecb\.com|iso\.org|iec\.ch|iaf\.nu|ansi\.org|ukas\.com|nist\.gov|europa\.eu)/[\w./#?=&%-]*")
SCENARIO_QUESTIONS = 5
PASSING = 70
Question = dict[str, Any]
Bank = dict[str, Any]


def load() -> Bank:
    """The scenarios and the questions of every domain."""
    files = [exam_map.load(path) for path in sorted((WEEK / "questions").glob("domain*.json"))]
    return {"scenarios": {name: text for file in files for name, text in file["scenarios"].items()},
            "questions": [item for file in files for item in file["questions"]]}


def skills() -> set[str]:
    domains = exam_map.load(exam_map.FILE)["domains"]
    return {name for number, domain in enumerate(domains, 1) for name in exam_map.competencies(number, domain)}


def _is_source(source: dict[str, str]) -> bool:
    """A file of the repository, or a page of an official site with the date it was read."""
    if "path" in source:
        return file_defect(source["path"], ROOT) is None
    return bool(SOURCE.fullmatch(source["url"]) and drill.DATE.fullmatch(source["read"]))


def _defect(item: Question, scenarios: dict[str, str], known: set[str]) -> str | None:
    """The first thing wrong with one question."""
    options = item["options"]
    texts = [option["text"] for option in options]
    checks = {
        "the id or the skill is not valid": item["skill"] in known and re.fullmatch(rf"d{item['skill'][0]}-\d\d", item["id"]),
        "it needs three options and one right answer": sorted(option["correct"] for option in options) == [False, False, True],
        "empty or unclean text": all(map(is_prose, [item["stem"], *texts, *(option["why"] for option in options)])),
        "two options are the same": len(set(texts)) == len(texts),
        "the source is not an official page with its date, or a file of the repository": _is_source(item["source"]),
        "unknown scenario": item.get("scenario") in (None, *scenarios),
    }
    return next((reason for reason, passed in checks.items() if not passed), None)


def defects(bank: Bank) -> list[str]:
    questions, scenarios, known = bank["questions"], bank["scenarios"], skills()
    found = [f"{item['id']}: {reason}" for item in questions if (reason := _defect(item, scenarios, known))]
    found += [f"{name}: empty or unclean text" for name, text in scenarios.items() if not is_prose(text)]
    asked = Counter(item.get("scenario") for item in questions)
    found += [f"{name}: a scenario needs {SCENARIO_QUESTIONS} questions, and it has {asked[name]}"
              for name in scenarios if asked[name] != SCENARIO_QUESTIONS]
    if len({item["id"] for item in questions}) < len(questions):
        found.append("two questions share an ID")
    return found


def _ready(item: Question, scenarios: dict[str, str]) -> Question:
    """The question as the drill shows it: after its scenario, and with its source in one field."""
    scenario, source = scenarios.get(item.get("scenario")), item["source"]
    stem = f"{scenario}\n\n{item['stem']}" if scenario else item["stem"]
    return {**item, "stem": stem, "source": {"url": source.get("path") or source["url"]}}


def summary(results: list[tuple[str, bool]]) -> str:
    """Totals by domain, whether the score reaches the one of the exam, and the competencies with a wrong answer."""
    right = sum(ok for _, ok in results)
    place = "At or above" if right * 100 >= PASSING * len(results) else "Below"
    totals = [line for line in drill.summary(results).splitlines() if not line.startswith("Review")]
    review = sorted({skill for skill, ok in results if not ok})
    return "\n".join([*totals, f"{place} the passing score of {PASSING}%, in this bank."] + ([f"Review: {', '.join(review)}"] if review else []))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Practice with the lab's own questions for the ISO/IEC 42001 Lead Implementer exam.")
    parser.add_argument("--questions", type=int, default=80, help="how many to ask (default: 80, the whole bank)")
    parser.add_argument("--domain", choices=list("123456"), help="only this domain of the exam")
    parser.add_argument("--seed", type=int, help="repeat the same practice")
    args = parser.parse_args(argv)
    bank = load()
    questions = [_ready(item, bank["scenarios"]) for item in bank["questions"] if args.domain in (None, item["skill"][0])]
    drill.session(drill.pick(questions, max(args.questions, 1), random.Random(args.seed)), summary, LOG)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
