"""Practice drill over the lab's own question bank (original questions, no exam content). Offline, $0.

    python semana-23/study/drill.py --questions 20 --domain 1

Scoring follows the exam: a multiple-response question counts only with all the correct options and no other, and an empty
answer is wrong. The percentage is of this bank; it is not the exam's scaled score. Press Ctrl+D to stop early.

The results go to ~/.local/share/aip-c01/, outside the repository, because the repository is public.
"""
from __future__ import annotations

import argparse
import datetime
import json
import os
import random
import re
import string
from collections import Counter
from collections.abc import Callable
from pathlib import Path
from typing import Any

WEEK = Path(__file__).absolute().parents[1]
EXAM = WEEK / "skill_map" / "exam.json"
LOG = Path.home() / ".local" / "share" / "aip-c01" / "drills.jsonl"
SOURCE = re.compile(r"https://(docs\.aws\.amazon\.com|aws\.amazon\.com)/[\w./#?=&%-]*")
DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
Question = dict[str, Any]


def load() -> list[Question]:
    return [q for path in sorted((WEEK / "questions").glob("d*.json")) for q in json.loads(path.read_text(encoding="utf-8"))]


def exam_skills() -> set[str]:
    domains = json.loads(EXAM.read_text(encoding="utf-8"))["domains"]
    return {f"{d}.{t}.{s}" for d, info in domains.items()
            for t, count in enumerate(info["skills_per_task"], 1) for s in range(1, count + 1)}


def _is_clean(text: str) -> bool:
    return bool(text.strip()) and text.isprintable()


def _follows_format(item: Question) -> bool:
    corrects = sum(option["correct"] for option in item["options"])
    if item["type"] == "choice":
        return len(item["options"]) == 4 and corrects == 1
    return len(item["options"]) >= 5 and 2 <= corrects < len(item["options"])


def _defect(item: Question, skills: set[str]) -> str | None:
    """The first thing wrong with one question."""
    options, source = item["options"], item["source"]
    texts = [option["text"] for option in options]
    checks = {
        "the id or the skill is not valid": item["skill"] in skills
        and re.fullmatch(rf"d{item['skill'][0]}-\d\d", item["id"]),
        "unknown type": item["type"] in ("choice", "response"),
        "the options do not follow the format": _follows_format(item),
        "empty or unclean text": all(map(_is_clean, [item["stem"], *texts, *(o["why"] for o in options)])),
        "two options are the same": len(set(texts)) == len(texts),
        "the source is not an AWS page with its date": SOURCE.fullmatch(source["url"]) and DATE.fullmatch(source["read"]),
    }
    return next((reason for reason, passed in checks.items() if not passed), None)


def defects(bank: list[Question], skills: set[str]) -> list[str]:
    found = [f"{item['id']}: {reason}" for item in bank if (reason := _defect(item, skills))]
    if len({item["id"] for item in bank}) < len(bank):
        found.append("two questions share an ID")
    return found


def pick(bank: list[Question], count: int, rng: random.Random) -> list[Question]:
    """`count` questions in random order, each with its options shuffled. The bank is not modified."""
    chosen = rng.sample(bank, min(count, len(bank)))
    return [{**item, "options": rng.sample(item["options"], len(item["options"]))} for item in chosen]


def parse(typed: str, size: int) -> set[int] | None:
    """The options named by letters ("b", "a, d", "ad"); None when something else was typed."""
    letters = re.sub(r"[\s,]", "", typed).lower()
    valid = string.ascii_lowercase[:size]
    return {valid.index(letter) for letter in letters} if set(letters) <= set(valid) else None


def is_right(item: Question, answer: set[int]) -> bool:
    return answer == {n for n, option in enumerate(item["options"]) if option["correct"]}


def _read_answer(size: int) -> set[int]:
    while (answer := parse(input("Your answer: "), size)) is None:
        print(f"Type letters from A to {string.ascii_uppercase[size - 1]}, for example: AC")
    return answer


def ask(item: Question, number: int, total: int) -> bool:
    options = item["options"]
    corrects = sum(option["correct"] for option in options)
    print(f"\nQuestion {number} of {total} ({item['skill']}). Choose {corrects}.\n{item['stem']}\n")
    for letter, option in zip(string.ascii_uppercase, options):
        print(f"  {letter}. {option['text']}")
    right = is_right(item, _read_answer(len(options)))
    print("\nCorrect." if right else "\nNot correct.")
    for letter, option in zip(string.ascii_uppercase, options):
        print(f"  {'✅' if option['correct'] else '❌'} {letter}. {option['why']}")
    print(f"  Source: {item['source']['url']}")
    return right


def _share(label: str, right: int, total: int) -> str:
    return f"{label}: {right} of {total} ({right / total:.0%})"


def summary(results: list[tuple[str, bool]]) -> str:
    """Totals by domain, and the tasks with at least one wrong answer. `results` holds (skill, right) and is not empty."""
    asked = Counter(skill[0] for skill, _ in results)
    right = Counter(skill[0] for skill, ok in results if ok)
    lines = [_share("Total", right.total(), len(results))]
    lines += [_share(f"D{domain}", right[domain], asked[domain]) for domain in sorted(asked)]
    review = sorted({skill.rsplit(".", 1)[0] for skill, ok in results if not ok})
    return "\n".join(lines + ([f"Review: {', '.join(review)}"] if review else []))


def _save(results: list[tuple[str, bool]], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    line = json.dumps({"date": datetime.date.today().isoformat(), "results": results})
    with open(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600), "a", encoding="utf-8") as log:
        log.write(line + "\n")


def session(chosen: list[Question], report: Callable[[list[tuple[str, bool]]], str], path: Path) -> None:
    """Ask the questions, print the report and keep the results in `path`. Week 28's practice uses it too."""
    results: list[tuple[str, bool]] = []
    try:
        for number, item in enumerate(chosen, 1):
            results.append((item["skill"], ask(item, number, len(chosen))))
    except (EOFError, KeyboardInterrupt):
        print("\nStopped early.")
    if results:
        print("\n" + report(results))
        _save(results, path)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Practice drill over the lab's own AIP-C01 questions.")
    parser.add_argument("--questions", type=int, default=20, help="how many to ask (default: 20)")
    parser.add_argument("--domain", choices=["1", "2"], help="only this exam domain")
    parser.add_argument("--seed", type=int, help="repeat the same drill")
    args = parser.parse_args(argv)
    bank = [item for item in load() if args.domain in (None, item["skill"][0])]
    session(pick(bank, max(args.questions, 1), random.Random(args.seed)), summary, LOG)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
