"""Check and render the Week 27 provider records from public primary pages. Offline."""
import argparse
import re
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).absolute().parent))
from reading_pages import ROOT, WEEK, check_page, load, markdown_table
from check_register import is_prose
from check_system import file_defect
from jsonschema import Draft202012Validator, FormatChecker

FOLDER = WEEK / "providers"
SCHEMA_FILE = WEEK / "toolkit/providers_schema.json"
PAGE = WEEK / "results/providers.md"
IDS = ("aws", "google", "anthropic", "microsoft")
TOPICS = ("training_opt_out", "retention_abuse", "location", "subprocessors", "dpa_security",
          "acceptable_use", "ip_indemnity", "deprecation", "quotas_sla_exit")
LABELS = {
    "training_opt_out": "Training and opt-out",
    "retention_abuse": "Retention, abuse monitoring and zero retention",
    "location": "Location and endpoints",
    "subprocessors": "Subprocessors and model-maker access",
    "dpa_security": "DPA, transfers, certifications and incident notice",
    "acceptable_use": "Acceptable use and red team",
    "ip_indemnity": "Intellectual property and indemnity",
    "deprecation": "Deprecation and retirement",
    "quotas_sla_exit": "Quotas, SLA, price changes, exit and deletion",
}
GAP = "not stated in public terms; ask in the contract"
HOSTS = {
    "aws": ("aws.amazon.com", "docs.aws.amazon.com", "d1.awsstatic.com"),
    "google": ("cloud.google.com", "docs.cloud.google.com", "deepmind.google"),
    "anthropic": ("www.anthropic.com", "privacy.claude.com", "assets.claude.com", "trust.anthropic.com",
                  "platform.claude.com"),
    "microsoft": ("learn.microsoft.com", "www.microsoft.com"),
}
URLS = {pid: re.compile(r"https://(?:" + "|".join(re.escape(host) for host in hosts) + r")/[a-zA-Z0-9_./-]*")
        for pid, hosts in HOSTS.items()}
EVIDENCE = re.compile(r"semana-[0-9]{2}/[A-Za-z0-9_./-]+\.md")
SCHEMA = Draft202012Validator(load(SCHEMA_FILE), format_checker=FormatChecker())


def load_providers(folder=None):
    base = FOLDER if folder is None else folder
    return {path.stem: load(path) for path in sorted(base.glob("*.json"))}


def source_defects(pid, key, source):
    found = []
    if not URLS[pid].fullmatch(source["url"]):
        found.append(f"{pid}: source {key} is not an allowed official URL")
    if not is_prose(source["title"]):
        found.append(f"{pid}: source {key} title is not plain prose")
    if date.fromisoformat(source["read_on"]) > date.today():
        found.append(f"{pid}: source {key} is dated in the future")
    return found


def answer_defects(pid, topic, answer, sources):
    found = []
    if not is_prose(answer["text"]):
        found.append(f"{pid}: {topic} text is not plain prose")
    if not answer["sources"] and answer["text"] != GAP:
        found.append(f"{pid}: answer without a dated source")
    if "not stated" in answer["text"].lower() and GAP not in answer["text"]:
        found.append(f"{pid}: {topic} must use the exact contract gap phrase")
    if any(key not in sources for key in answer["sources"]):
        found.append(f"{pid}: unknown source reference")
    return found


def provider_defects(pid, doc):
    errors = list(SCHEMA.iter_errors(doc))
    if errors:
        return [f"{pid}: schema at {error.json_path}" for error in errors]
    found = []
    if doc["id"] != pid:
        found.append(f"{pid}: id does not match the file name")
    for field in ("name", "scope"):
        if not is_prose(doc[field]):
            found.append(f"{pid}: {field} is not plain prose")
    for item in doc["measured"]:
        if not is_prose(item["text"]):
            found.append(f"{pid}: baseline text is not plain prose")
        if any(not EVIDENCE.fullmatch(path) or file_defect(path, ROOT) for path in item["evidence"]):
            found.append(f"{pid}: unverified baseline evidence")
    found += [reason for key, source in doc["sources"].items()
              for reason in source_defects(pid, key, source)]
    found += [reason for topic in TOPICS
              for reason in answer_defects(pid, topic, doc["answers"][topic], doc["sources"])]
    return found


def defects(documents):
    if not isinstance(documents, dict):
        return ["providers: not a mapping"]
    found = []
    if set(documents) != set(IDS):
        found.append("providers: expected exactly the four provider files")
    for pid in IDS:
        doc = documents.get(pid)
        if not isinstance(doc, dict):
            found.append(f"{pid}: missing or invalid provider record")
            continue
        found += provider_defects(pid, doc)
    return found


def cite(doc, key):
    source = doc["sources"][key]
    return f"[{source['title']}]({source['url']}) ({source['read_on']})"


def content(documents):
    if defects(documents):
        raise ValueError("invalid provider records")
    lines = [
        "# Week 27 provider terms", "",
        "Not legal advice. This is a reading of public terms on the dates shown, not a signed contract, legal opinion or supplier approval. The exact phrase \"not stated in public terms; ask in the contract\" marks points the reviewed pages do not establish.", "",
        "Current provider documentation is kept separate from the lab baseline under each heading. The baseline cites repository evidence and is not a vendor claim.", "",
    ]
    for pid in IDS:
        doc = documents[pid]
        baseline = " ".join(
            f"{item['text']} Evidence: {', '.join(f'[{path}](../../{path})' for path in item['evidence'])}."
            for item in doc["measured"]
        )
        rows = [(LABELS[topic], doc["answers"][topic]["text"],
                 "<br>".join(cite(doc, key) for key in doc["answers"][topic]["sources"])
                 or "No dated source in the reviewed pages")
                for topic in TOPICS]
        lines += [f"## {doc['name']}", "", f"**Scope:** {doc['scope']}", "",
                  f"**Baseline from repository evidence, not a vendor claim:** {baseline}", "",
                  markdown_table("Topic | Public position and limits | Primary sources and reading dates", rows), ""]
    return "\n".join(lines).rstrip() + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--print", action="store_true", dest="show")
    args = parser.parse_args(argv)
    try:
        documents = load_providers()
        errors = defects(documents)
        if errors:
            print("\n".join(errors), file=sys.stderr)
            return 1
        return check_page(PAGE, content(documents), [], args.show)
    except (OSError, ValueError, TypeError, KeyError):
        print("Invalid or missing provider records", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
