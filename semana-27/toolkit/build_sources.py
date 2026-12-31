"""Check primary reading records offline. Use --print to preview even an incomplete inventory."""
import re
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).absolute().parent))
from reading_pages import ROOT, WEEK, load, markdown_table, run
from check_register import is_prose
from jsonschema import Draft202012Validator, FormatChecker

FILE = WEEK / "sources.json"
PAGE = WEEK / "results/sources.md"
PRIOR = {
    "semana-25/register/eu.json": {"eu-act"},
    "semana-25/register/us.json": {"admt", "utah"},
    "semana-25/register/nist.json": {"nist-rmf", "nist-profile"},
    "semana-21/resultados/reglas.md": {"aws-terms", "aws-aup", "aws-policy", "anthropic-aup"},
}
HOSTS = {
    "www.edpb.europa.eu": "edpb",
    "publications.europa.eu": "eu-act gdpr",
    "ec.europa.eu": "marking-code",
    "cppa.ca.gov": "ccpa admt",
    "le.utah.gov": "utah",
    "nvlpubs.nist.gov": "nist-rmf nist-profile",
    "aws.amazon.com": "aws-terms aws-aup aws-policy aws-trust",
    "docs.aws.amazon.com": "aws-privacy aws-haiku aws-titan aws-titan-card",
    "d1.awsstatic.com": "aws-dpa",
    "www.anthropic.com": "anthropic-terms anthropic-aup anthropic-dpa",
    "privacy.claude.com": "anthropic-privacy",
    "assets.claude.com": "anthropic-card",
    "trust.anthropic.com": "anthropic-trust",
    "cloud.google.com": "google-terms google-dpa google-trust",
    "docs.cloud.google.com": "google-privacy google-gemini google-haiku google-partner",
    "deepmind.google": "google-card",
    "learn.microsoft.com": "microsoft-hosting microsoft-privacy microsoft-azure",
    "www.microsoft.com": "microsoft-terms microsoft-dpa microsoft-trust",
}
PUBLISHER = {key: host for host, keys in HOSTS.items() for key in keys.split()}
RECORD = Draft202012Validator({
    "type": "object", "required": ["title", "url", "read_on"], "additionalProperties": False,
    "properties": {
        "title": {"type": "string", "maxLength": 160},
        "url": {"type": "string", "maxLength": 512},
        "read_on": {"type": "string", "format": "date"},
    },
}, format_checker=FormatChecker())


def prior_matches(path, url, day):
    if path.suffix == ".json":
        return any(row["source_url"] == url and row["read_on"] == day and row["verified"] for row in load(path))
    text = path.read_text(encoding="utf-8")
    return f"Policies read on {day}" in text and f"]({url})" in text


def provenance(key, row):
    for path, keys in PRIOR.items():
        if key in keys:
            if not prior_matches(ROOT / path, row["url"], row["read_on"]):
                raise ValueError("unconfirmed earlier reading")
            return f"[Prior review](../../{path})"
    return "Week 27"


def reading(key, row):
    if not RECORD.is_valid(row):
        raise ValueError("invalid reading")
    title, url, day = row["title"], row["url"], row["read_on"]
    pattern = r"https://" + re.escape(PUBLISHER[key]) + r"/[a-zA-Z0-9_./-]*"
    if not re.fullmatch(pattern, url) or not is_prose(title) or date.fromisoformat(day) > date.today():
        raise ValueError("invalid publisher, title or date")
    return key, f"[{title}]({url})", day, provenance(key, row)


def content(data):
    if not isinstance(data, dict) or data.keys() - PUBLISHER.keys():
        raise ValueError("unknown reading")
    rows = [reading(key, row) for key, row in data.items()]
    if len({row["url"] for row in data.values()}) != len(data):
        raise ValueError("repeated document")
    pending = sorted(PUBLISHER.keys() - data.keys())
    lines = [
        "# Week 27 primary sources", "",
        "Not legal advice. Dates refer to the sections read, not contract effective dates. Prior reviews retain their original dates. A trust center is not evidence of certification or supplier approval.", "",
        "The [assessment](../../semana-26/assessments/legacybridge.json) covers Claude Haiku 4.5 and Titan Text Embeddings V2 on AWS and the Gemini 3.5 Flash comparison. The [cloud matrix](../../semana-22/resultados/matriz.md) and [baseline](../../semana-22/resultados/linea_base.md) distinguish endpoint availability from granted quota. Claude on Google Cloud did not replace Gemini in that test. Microsoft Foundry is a hosting comparison. Anthropic direct is a contract reference, not an application path.", "",
        markdown_table("Reference | Primary document and scope | Read on | Record", rows), "",
    ]
    problems = []
    if pending:
        problems.append("Pending readings: " + ", ".join(pending))
        lines.extend(["## Pending readings", "", "These items cannot support an answer: " + ", ".join(pending) + ".", ""])
    return "\n".join(lines), problems


def main(argv=None):
    return run(argv, FILE, PAGE, content)


if __name__ == "__main__":
    raise SystemExit(main())
