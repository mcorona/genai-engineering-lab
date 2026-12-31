"""Check the Week 27 due-diligence checklist and render its client and provider pages offline."""
import argparse
import json
import re
import sys
from datetime import date
from pathlib import Path

WEEK = Path(__file__).absolute().parents[1]
ROOT = WEEK.parent
sys.path[:0] = [str(WEEK / "toolkit"), str(ROOT / "semana-26/toolkit"), str(ROOT / "semana-25/register")]

import build_providers
from check_references import known, load as load_references
from check_register import is_prose
from jsonschema import Draft202012Validator
from reading_pages import load, markdown_table

FILE = WEEK / "checklist/checklist.json"
EXAMPLE = WEEK / "checklist/example.json"
SCHEMA_FILE = WEEK / "toolkit/checklist_schema.json"
REFERENCES = ROOT / "semana-26/toolkit/references.json"
NIST_FILE = ROOT / "semana-25/register/nist.json"
GAP = build_providers.GAP
RELATIVE = {
    "checklist": "checklist/checklist.md",
    "blank": "checklist/blank.json",
    "blank-guide": "checklist/blank.md",
    "example": "checklist/example.md",
    **{f"filled-{pid}": f"checklist/filled/{pid}.md" for pid in build_providers.IDS},
}
OUTPUTS = {name: WEEK / relative for name, relative in RELATIVE.items()}
SCHEMA = Draft202012Validator(load(SCHEMA_FILE))
EU_AI_ACT = {
    "EU AI Act Article 25",
    "EU AI Act Article 53(1)(a) and (b)",
    "EU AI Act Article 53(1)(c) and (d)",
}
NIST_ALLOWED = {"nist-genai-data-privacy", "nist-genai-intellectual-property", "nist-genai-value-chain"}
URL = re.compile(r"https://[a-z0-9.-]+\.[a-z]{2,}(?:/[A-Za-z0-9_./-]*)?")


def page_paths():
    """The generated page paths relative to the Week 27 folder."""
    return set(RELATIVE.values())


def _known_mappings():
    allowed = {
        "iso": known(load_references(REFERENCES)) & {
            "ISO/IEC 42001:2023 A.4.4", "ISO/IEC 42001:2023 A.10.2", "ISO/IEC 42001:2023 A.10.3",
        },
        "eu_ai_act": EU_AI_ACT,
        "nist": NIST_ALLOWED & {row["id"] for row in load(NIST_FILE)},
    }
    return allowed


def mapping_defects(question):
    allowed = _known_mappings()
    found = []
    for family, values in question["mappings"].items():
        for value in values:
            if value not in allowed[family]:
                found.append(f"{question['id']}: unknown {family} mapping {value}")
    return found


def question_defects(question):
    found = []
    for field in ("id", "group", "question", "why"):
        if not is_prose(question[field]):
            found.append(f"{question['id']}: {field} is not plain prose")
    for field in ("evidence_to_request", "red_flags"):
        if not question[field] or any(not is_prose(value) for value in question[field]):
            found.append(f"{question['id']}: {field} needs plain prose")
    return found + mapping_defects(question)


def _header_defects(example):
    found = []
    if not isinstance(example["provider_name"], str) or not is_prose(example["provider_name"]):
        found.append("provider_name is not plain prose")
    try:
        if date.fromisoformat(example["assessed_on"]) > date.today():
            found.append("assessed_on is in the future")
    except (TypeError, ValueError):
        found.append("assessed_on is not a date")
    return found


def _answer_text_defects(qid, text):
    found = []
    if not is_prose(text):
        found.append(f"{qid}: answer is not plain prose")
    if "not stated" in text.lower() and GAP not in text:
        found.append(f"{qid}: use the exact contract gap phrase")
    return found


def _answer_source_defects(qid, url, day):
    found = []
    if not URL.fullmatch(url):
        found.append(f"{qid}: source_url must be a safe https address")
    try:
        if date.fromisoformat(day) > date.today():
            found.append(f"{qid}: read_on is in the future")
    except ValueError:
        found.append(f"{qid}: read_on is not a date")
    return found


def _answer_defects(qid, row):
    if not isinstance(row, dict) or set(row) != {"answer", "source_url", "read_on"}:
        return [f"{qid}: answer needs answer, source_url and read_on"]
    text, url, day = row["answer"], row["source_url"], row["read_on"]
    if not all(isinstance(value, str) for value in (text, url, day)):
        return [f"{qid}: fields must be text"]
    if text == GAP:
        return [f"{qid}: contract gap must not carry a source or date"] if url or day else []
    return _answer_text_defects(qid, text) + _answer_source_defects(qid, url, day)


def example_defects(example, data):
    """Validate a client response: every empty or invented claim is rejected."""
    if not isinstance(example, dict) or set(example) != {"provider_name", "assessed_on", "answers"}:
        return ["client response needs provider_name, assessed_on and answers"]
    found = _header_defects(example)
    answers = example["answers"]
    expected = {question["id"] for question in data["questions"]}
    if not isinstance(answers, dict) or set(answers) != expected:
        return found + ["answers do not match the checklist questions"]
    return found + [reason for qid, row in answers.items() for reason in _answer_defects(qid, row)]


def defects(data, providers, example):
    shape = [f"schema {error.json_path}: {error.message}" for error in SCHEMA.iter_errors(data)]
    if shape:
        return shape
    found = []
    if not is_prose(data["title"]) or not is_prose(data["disclaimer"]):
        found.append("title and disclaimer must be plain prose")
    ids = [question["id"] for question in data["questions"]]
    if len(ids) != len(set(ids)):
        found.append("question ids must be unique")
    topics = [question["provider_topic"] for question in data["questions"]]
    if set(topics) != set(build_providers.TOPICS) or len(topics) != len(set(topics)):
        found.append("questions must cover each provider topic exactly once")
    for question in data["questions"]:
        found += question_defects(question)
    found += [f"providers: {reason}" for reason in build_providers.defects(providers)]
    found += [f"example: {reason}" for reason in example_defects(example, data)]
    return found


def mapping_text(question):
    return ", ".join(question["mappings"]["iso"] + question["mappings"]["eu_ai_act"] + question["mappings"]["nist"])


def question_rows(data):
    return [
        (question["group"], question["question"], question["why"], "<br>".join(question["evidence_to_request"]),
         "<br>".join(question["red_flags"]), mapping_text(question))
        for question in data["questions"]
    ]


def render_checklist(data):
    return "\n".join([
        f"# {data['title']}", "",
        f"> {data['disclaimer']}", "",
        "Each question carries its group, reason, evidence to request, red flags and mapping to ISO/IEC 42001, EU AI Act and NIST AI 600-1 references from the Week 25 and Week 26 records.", "",
        markdown_table("Group | Question | Why it matters | Evidence to request | Red flags | Mappings", question_rows(data)), "",
    ])


def source_cell(answer, doc):
    if not answer["sources"]:
        return "not stated in public terms; ask in the contract"
    return "<br>".join(
        f"[{doc['sources'][key]['title']}]({doc['sources'][key]['url']}) ({doc['sources'][key]['read_on']})"
        for key in answer["sources"]
    )


def render_filled(data, doc):
    baseline = " ".join(
        f"{item['text']} Evidence: {', '.join(f'[{path}](../../../{path})' for path in item['evidence'])}."
        for item in doc["measured"]
    )
    rows = [
        (question["group"], question["question"], doc["answers"][question["provider_topic"]]["text"],
         source_cell(doc["answers"][question["provider_topic"]], doc), mapping_text(question))
        for question in data["questions"]
    ]
    return "\n".join([
        f"# Due-diligence checklist: {doc['name']}", "",
        f"> {data['disclaimer']}", "",
        f"**Scope:** {doc['scope']}", "",
        f"**Baseline from repository evidence, not a vendor claim:** {baseline}", "",
        markdown_table("Group | Question | Public answer | Source and reading date | Mappings", rows), "",
    ])


def blank(data):
    return {
        "provider_name": "",
        "assessed_on": "",
        "answers": {
            question["id"]: {"answer": "", "source_url": "", "read_on": ""}
            for question in data["questions"]
        },
    }


def render_blank_guide(data):
    return "\n".join([
        "# Due-diligence checklist for clients", "",
        f"> {data['disclaimer']}", "",
        "Copy `blank.json` to a private repository and complete every answer with a public source and the date it was read. If the terms do not answer a question, write exactly \"not stated in public terms; ask in the contract\" and leave source and date empty. A finished form is not a supplier approval.", "",
        "To check a completed form, from the root of this repository:", "",
        "```text", "python semana-27/toolkit/build_checklist.py --file path/to/your-form.json", "```", "",
        "## Questions and help", "",
        markdown_table("Group | Question | Why it matters | Evidence to request | Red flags | Mappings", question_rows(data)), "",
        "## Invented example", "",
        "The [invented example](example.md) shows how to record answers for a fictional provider called Invented Hosting Co. It is not a real provider or claim.", "",
    ])


def render_example(data, example):
    rows = [
        (question["group"], question["question"], example["answers"][question["id"]]["answer"],
         f"[invented source]({example['answers'][question['id']]['source_url']}) ({example['answers'][question['id']]['read_on']})"
         if example["answers"][question["id"]]["answer"] != GAP else "not stated in public terms; ask in the contract")
        for question in data["questions"]
    ]
    return "\n".join([
        f"# Invented checklist example: {example['provider_name']}", "",
        f"> {data['disclaimer']}", "",
        "This provider and every answer below are invented to show the recording format. They are not evidence about any real provider.", "",
        markdown_table("Group | Question | Invented answer | Source and reading date", rows), "",
    ])


def generated(data, providers, example):
    pages = {
        RELATIVE["checklist"]: render_checklist(data),
        RELATIVE["blank"]: json.dumps(blank(data), indent=2) + "\n",
        RELATIVE["blank-guide"]: render_blank_guide(data),
        RELATIVE["example"]: render_example(data, example),
    }
    for pid in build_providers.IDS:
        pages[RELATIVE[f"filled-{pid}"]] = render_filled(data, providers[pid])
    return pages


def check_form(path, data):
    """Check a form that a client completed. It names the questions, never the answers."""
    problems = example_defects(load(path), data)
    if problems:
        print("\n".join(problems), file=sys.stderr)
        return 1
    print("The form is complete. This is not a supplier approval.")
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    choice = parser.add_mutually_exclusive_group()
    choice.add_argument("--print", dest="show", metavar="PAGE", help="print one generated page")
    choice.add_argument("--file", type=Path, metavar="FORM", help="check a form that a client completed")
    args = parser.parse_args(argv)
    try:
        data = load(FILE)
        if args.file:
            return check_form(args.file, data)
        example = load(EXAMPLE)
        providers = build_providers.load_providers()
        problems = defects(data, providers, example)
        if problems:
            print("\n".join(problems), file=sys.stderr)
            return 1
        pages = generated(data, providers, example)
        if args.show is not None:
            if args.show not in OUTPUTS:
                print("Unknown checklist page", file=sys.stderr)
                return 1
            print(pages[RELATIVE[args.show]], end="")
            return 0
        stale = [
            f"{path.name} is stale: review the output of --print {key}"
            for key, path in OUTPUTS.items()
            if not path.is_file() or path.read_text(encoding="utf-8") != pages[RELATIVE[key]]
        ]
        print("\n".join(stale) or f"{len(OUTPUTS)} checklist pages checked")
        return int(bool(stale))
    except (OSError, ValueError, TypeError, KeyError):
        print("Invalid or missing checklist input", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
