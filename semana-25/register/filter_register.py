"""Sort the register for one company from its answers to the questionnaire. Offline: the answers never leave the machine.

    python semana-25/register/filter_register.py answers.json    # print the company's page
    python semana-25/register/filter_register.py --check         # the rules agree with the register, and the page is up to date
    python semana-25/register/filter_register.py --write         # write questionnaire/questionnaire.md

rules.json has one rule per entry of the register: a list of conditions that must all hold. A condition is an option
("market.eu"), a list of options of which one is enough, or the name of a group. An entry with no conditions reaches every
company. An answer of null means "not sure": the entry is then marked to ask, never left out in silence.
"""
from __future__ import annotations

import argparse
import json
from collections.abc import Collection
from pathlib import Path
from typing import Any

from build_pages import table
from check_register import HERE, UNSAFE, is_prose, load

FOLDER = HERE.parent / "questionnaire"
PAGE = FOLDER / "questionnaire.md"
QUESTIONS: list[dict[str, Any]] = json.loads((FOLDER / "questions.json").read_text(encoding="utf-8"))
RULES: dict[str, Any] = json.loads((FOLDER / "rules.json").read_text(encoding="utf-8"))
LEGAL = "> **Not legal advice.** This result orients a client and is for review by the client's counsel."
ALTERNATIVES = ("Read the column \"When it applies\" before acting: some entries are alternatives, such as the two EU registrations, and eight questions "
                "cannot settle every exception.")
TITLES = {"yes": "It reaches the company", "ask": "It depends on an answer", "no": "It does not reach the company"}
Answers = dict[str, list[str] | None]


def _options(condition: str | list[str], groups: dict[str, list[str]]) -> list[str]:
    return condition if isinstance(condition, list) else groups.get(condition, [condition])


def _holds(options: list[str], answers: Answers) -> str:
    """yes, no, or ask when an unsure answer could still make it true."""
    pairs = [option.split(".") for option in options]
    if any(option in (answers[question] or []) for question, option in pairs):
        return "yes"
    return "ask" if any(answers[question] is None for question, _ in pairs) else "no"


def sort_entries(rules: dict[str, Any], answers: Answers) -> dict[str, str]:
    result = {}
    for name, conditions in rules["entries"].items():
        found = {_holds(_options(condition, rules["groups"]), answers) for condition in conditions}
        result[name] = next((state for state in ("no", "ask") if state in found), "yes")
    return result


def rule_defects(questions: list[dict[str, Any]], rules: dict[str, Any], ids: Collection[str]) -> list[str]:
    known = {f"{question['id']}.{option}" for question in questions for option in question["options"]}
    groups, entries = rules["groups"], rules["entries"]
    found = [f"{q['id']}: {UNSAFE}" for q in questions if not all(map(is_prose, (q["text"], *q["options"].values())))]
    found += [f"{name}: no rule" for name in ids if name not in entries] + [f"{name}: not in the register" for name in entries if name not in ids]
    used = {condition for conditions in entries.values() for condition in conditions if isinstance(condition, str)}
    found += [f"{name}: no rule uses it" for name in groups if name not in used]
    conditions = [(name, _options(condition, groups)) for name, rule in entries.items() for condition in rule] + list(groups.items())
    found += [f"{name}: an empty condition can never hold" for name, options in conditions if not options]
    unknown = {(name, option): None for name, options in conditions for option in options if option not in known}
    return found + [f"{name}: unknown option or group: {option}" for name, option in unknown]


def _answer_defect(question: dict[str, Any], answer: Any) -> str | None:
    if answer is None:
        return None
    if not isinstance(answer, list) or not all(isinstance(option, str) and option in question["options"] for option in answer):
        return "unknown answer"
    if not answer:
        return "choose an option, or null when unsure"
    return "none goes alone" if "none" in answer and len(answer) > 1 else None


def answer_defects(questions: list[dict[str, Any]], data: Any) -> list[str]:
    """The file comes from a client, so its shape and its text are checked before anything is printed."""
    complete = isinstance(data, dict) and set(data) == {"name", "about", "answers"} and isinstance(data["answers"], dict)
    if not complete or set(data["answers"]) != {question["id"] for question in questions}:
        return ["the answers need a name, a description and one answer per question"]
    if not all(isinstance(data[key], str) and is_prose(data[key]) for key in ("name", "about")):
        return [UNSAFE]
    return [f"{q['id']}: {reason}" for q in questions if (reason := _answer_defect(q, data["answers"][q["id"]]))]


def company_page(data: dict[str, Any]) -> str:
    states = sort_entries(RULES, data["answers"])
    entries = [entry for group in load(HERE).values() for entry in group]
    blocks = [f"# {data['name']}: the rules that may reach it", LEGAL, data["about"], ALTERNATIVES]
    if unsure := [q["text"] for q in QUESTIONS if data["answers"][q["id"]] is None]:
        blocks.append("Answers still needed:\n\n" + "\n".join(f"- {text}" for text in unsure))
    for state, title in TITLES.items():
        chosen = [entry for entry in entries if states[entry["id"]] == state]
        if chosen:
            blocks.append(f"## {title} ({len(chosen)})\n\n" + table(chosen))
    return "\n\n".join(blocks) + "\n"


def questions_page() -> str:
    blocks = ["# Which AI rules may reach your company?", "> **Not legal advice.** The result is for review by your counsel.",
              "Eight questions, about 20 minutes, one AI system at a time. Choose every option that fits. If you are not sure, say so: the result "
              "then lists what depends on that answer.",
              "Generated by [`filter_register.py`](../register/filter_register.py) from [`questions.json`](questions.json); do not edit it by hand."]
    for number, question in enumerate(QUESTIONS, 1):
        options = [f"- [ ] {text} (`{name}`)" for name, text in question["options"].items()]
        blocks.append(f"## {number}. {question['text']}\n\n" + "\n".join([*options, "- [ ] Not sure (`null`)"]) + f"\n\nAnswer key: `{question['id']}`")
    blocks.append("## From the answers to the result\n\nCopy one of the [example profiles](profiles/), replace its answers with the names in "
                  "parentheses, and run:\n\n```bash\nuv run --no-sync python semana-25/register/filter_register.py answers.json\n```\n\n"
                  "The answers stay on your machine. Do not add a real client's file to this public repository.")
    return "\n\n".join(blocks) + "\n"


def _company(path: Path) -> tuple[list[str], str]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return ["the file is not valid JSON"], ""
    found = answer_defects(QUESTIONS, data)
    return found, "" if found else company_page(data)


def _page(path: Path, write: bool) -> tuple[list[str], str]:
    if write:
        path.write_text(questions_page(), encoding="utf-8")
    fresh = path.read_text(encoding="utf-8") == questions_page()
    return [] if fresh else [f"{path.name} is out of date: run again with --write"], "questionnaire up to date"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Sort the register for one company.")
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("answers", nargs="?", type=Path, help="the company's answers, in JSON")
    action.add_argument("--check", action="store_true", help="check the rules and the page of questions")
    action.add_argument("--write", action="store_true", help="write the page of questions")
    parser.add_argument("--page", type=Path, default=PAGE, help="where the page of questions is")
    args = parser.parse_args(argv)
    ids = [entry["id"] for group in load(HERE).values() for entry in group]
    found, text = rule_defects(QUESTIONS, RULES, ids), ""
    if not found:
        found, text = _company(args.answers) if args.answers else _page(args.page, args.write)
    print("\n".join(found) or text)
    return 1 if found else 0


if __name__ == "__main__":
    raise SystemExit(main())
