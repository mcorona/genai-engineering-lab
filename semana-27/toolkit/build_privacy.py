"""Build and check the draft privacy pages from privacy.json. Offline."""
import argparse
import re
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).absolute().parent))
from reading_pages import ROOT, WEEK, load, markdown_table
from build_sources import PUBLISHER
from check_register import is_prose
from check_system import file_defect
from jsonschema import Draft202012Validator

FILE = WEEK / "privacy/privacy.json"
SOURCES = WEEK / "sources.json"
PAGES = {
    "privacy": WEEK / "results/privacy.md",
    "record_of_processing": WEEK / "privacy/record_of_processing.md",
    "dpia_screening": WEEK / "privacy/dpia_screening.md",
    "retention": WEEK / "privacy/retention.md",
    "privacy_notice": WEEK / "privacy/privacy_notice.md",
}
FIELDS = {
    "roles": ("party", "role", "why"),
    "data_map": ("name", "personal_data", "flow", "retention", "readers"),
    "processing_activities": ("purpose", "data", "lawful_basis", "recipients", "retention"),
    "dpia": ("trigger", "screening"),
    "retention": ("record", "period", "basis"),
    "rights": ("right", "draft_response"),
    "transfers": ("route", "data", "mechanism"),
    "ccpa": ("topic", "draft_position"),
    "gaps": ("gap", "action"),
    "notice": ("heading", "text"),
}
SOURCED = set(FIELDS) - {"gaps"}
SAFE_URL = re.compile(r"https://[A-Za-z0-9._/-]+")


def _row(fields, sourced):
    props = {name: {"type": "string", "minLength": 1, "maxLength": 2000} for name in fields}
    props["evidence"] = {"type": "array", "minItems": 1, "uniqueItems": True,
                         "items": {"type": "string", "minLength": 1}}
    if sourced:
        props["sources"] = {"type": "array", "minItems": 1, "uniqueItems": True,
                            "items": {"type": "string", "minLength": 1}}
    required = [*fields, "evidence", *(("sources",) if sourced else ())]
    return {"type": "object", "required": required, "properties": props, "additionalProperties": False}


def _schema():
    props = {
        "title": {"type": "string", "minLength": 1, "maxLength": 200},
        "disclaimer": {"type": "string", "minLength": 1, "maxLength": 500},
    }
    for section, fields in FIELDS.items():
        props[section] = {"type": "array", "minItems": 1,
                          "items": _row(fields, section in SOURCED)}
    return {"type": "object", "required": list(props), "properties": props,
            "additionalProperties": False}


SCHEMA = Draft202012Validator(_schema())


def _source_shape(ref):
    if not isinstance(ref, dict) or set(ref) != {"title", "url", "read_on"}:
        return False
    return all(isinstance(ref[field], str) for field in ("title", "url", "read_on"))


def _source_ok(key, ref):
    if not _source_shape(ref) or key not in PUBLISHER:
        return False
    title, url = ref["title"], ref["url"]
    prefix = f"https://{PUBLISHER[key]}/"
    return is_prose(title) and bool(SAFE_URL.fullmatch(url)) and url.startswith(prefix)


def load_sources(path=SOURCES):
    """Load the primary reading records and reject malformed references."""
    refs = load(path)
    if not isinstance(refs, dict) or not refs:
        raise ValueError("missing source records")
    for key, ref in refs.items():
        if not _source_ok(key, ref):
            raise ValueError("invalid source record")
        date.fromisoformat(ref["read_on"])
    return refs


def _name(section, index):
    return f"{section}[{index}]"


def _row_defects(section, index, row, refs):
    found = []
    for field in FIELDS[section]:
        if not is_prose(row[field]):
            found.append(f"{_name(section, index)}: {field} is not plain text")
    for path in row["evidence"]:
        if file_defect(path, ROOT):
            found.append(f"{_name(section, index)}: evidence file is not in the repository")
    for key in row.get("sources", []):
        if key not in refs:
            found.append(f"{_name(section, index)}: unknown source {key}")
    return found


def defects(data, refs):
    """Every defect in the record shape, its prose, its files and its sources."""
    shape = [f"{error.json_path}: schema error" for error in SCHEMA.iter_errors(data)]
    if shape:
        return shape
    found = []
    for field in ("title", "disclaimer"):
        if not is_prose(data[field]):
            found.append(f"{field}: not plain text")
    for section, fields in FIELDS.items():
        seen = set()
        for index, row in enumerate(data[section]):
            first = row[fields[0]]
            if first in seen:
                found.append(f"{_name(section, index)}: duplicate entry")
            seen.add(first)
            found.extend(_row_defects(section, index, row, refs))
    return found


def _numbers(refs):
    return {key: index + 1 for index, key in enumerate(sorted(refs))}


def _source_cell(row, refs):
    numbers = _numbers(refs)
    return ", ".join(f"[{numbers[key]}]" for key in row["sources"])


def _source_section(rows, refs):
    used = sorted({key for row in rows for key in row.get("sources", [])}, key=lambda key: _numbers(refs)[key])
    numbers = _numbers(refs)
    table = [[f"[{numbers[key]}]", f"[{refs[key]['title']}]({refs[key]['url']}) (read {refs[key]['read_on']})"]
             for key in used]
    return ["## Primary sources cited", "", _table("Ref | Source and reading date", table), ""]


def _file_cell(row):
    return "<br>".join(f"[{path}](../../{path})" for path in row["evidence"])


def _table(head, rows):
    return markdown_table(head, rows)


def _draft(title, disclaimer, body):
    return "\n".join([f"# DRAFT: {title}", "", f"> **{disclaimer}**", "", *body]).rstrip("\n") + "\n"


def _role_rows(data, refs):
    return [[row["party"], row["role"], row["why"], _source_cell(row, refs), _file_cell(row)]
            for row in data["roles"]]


def _overview(data, refs):
    body = [
        "This is the draft privacy pack for LegacyBridge. The lab has no client and all business data is synthetic. The records rest on the code and results of weeks 19 to 26 and on primary sources read for week 27.",
        "",
        "Draft pages: [record of processing](../privacy/record_of_processing.md), [DPIA screening](../privacy/dpia_screening.md), [retention schedule](../privacy/retention.md) and [privacy notice](../privacy/privacy_notice.md).",
        "",
        "## Roles",
        "",
        _table("Party | Draft role | Why and when it changes | Primary sources | Evidence", _role_rows(data, refs)),
        "",
        "The [record of processing](../privacy/record_of_processing.md) carries the data map and the Article 30 activity table.",
        "",
        "## Transfers to providers",
        "",
        _table("Route | Data | Mechanism and status | Primary sources | Evidence",
               [[row["route"], row["data"], row["mechanism"], _source_cell(row, refs), _file_cell(row)]
                for row in data["transfers"]]),
        "",
        "## CCPA view",
        "",
        _table("Topic | Draft assessment | Primary sources | Evidence",
               [[row["topic"], row["draft_position"], _source_cell(row, refs), _file_cell(row)]
                for row in data["ccpa"]]),
        "",
        "## Gaps to close before a real client",
        "",
        _table("Gap | Action | Evidence",
               [[row["gap"], row["action"], _file_cell(row)] for row in data["gaps"]]),
        "",
        "The [privacy notice](../privacy/privacy_notice.md) carries the draft data-subject rights table.",
        "",
        *_source_section(data["roles"] + data["transfers"] + data["ccpa"], refs),
    ]
    return _draft(data["title"], data["disclaimer"], body)


def _record(data, refs):
    body = [
        "Controller record of processing activities, drafted under GDPR Article 30. The controller's legal name, address, representative and data protection officer details are not known and must be completed by the client before this is used as a record. Controller and processor roles are in the [privacy overview](../results/privacy.md).",
        "",
        "## Data map",
        "",
        _table("Data | Personal data or sensitivity | Flow and storage | Retention | Who can read | Primary sources | Evidence",
               [[row["name"], row["personal_data"], row["flow"], row["retention"], row["readers"],
                 _source_cell(row, refs), _file_cell(row)] for row in data["data_map"]]),
        "",
        "## Processing activities",
        "",
        _table("Purpose | Data and subjects | Lawful basis, draft | Recipients | Retention | Primary sources | Evidence",
               [[row["purpose"], row["data"], row["lawful_basis"], row["recipients"], row["retention"],
                 _source_cell(row, refs), _file_cell(row)] for row in data["processing_activities"]]),
        "",
        "See the [retention schedule](retention.md), the [DPIA screening](dpia_screening.md) and the [privacy notice](privacy_notice.md) drafts.",
        "",
        *_source_section(data["data_map"] + data["processing_activities"], refs),
    ]
    return _draft("Record of processing activities", data["disclaimer"], body)


def _dpia(data, refs):
    body = [
        "Screening for a data protection impact assessment under GDPR Article 35. It does not complete a DPIA. Week 26's [impact assessment](../../semana-26/results/impact_assessment.md) is supporting evidence for harms and controls; it is voluntary AI-impact work and does not replace the client's Article 35 assessment.",
        "",
        _table("Trigger or criterion | Draft screening | Primary sources | Evidence",
               [[row["trigger"], row["screening"], _source_cell(row, refs), _file_cell(row)]
                for row in data["dpia"]]),
        "",
        "The last row is the draft screening outcome. The client and its counsel decide whether a full DPIA is required and sign it before real personal data is processed.",
        "",
        "See the [record of processing](record_of_processing.md) and the [Week 26 impact assessment](../../semana-26/results/impact_assessment.md).",
        "",
        *_source_section(data["dpia"], refs),
    ]
    return _draft("DPIA screening", data["disclaimer"], body)


def _retention(data, refs):
    body = [
        "Draft retention schedule for LegacyBridge. Periods describe the current code and lab settings, not a signed client policy. Where no limit appears, the client must set one with counsel.",
        "",
        _table("Record | Period today | Basis | Primary sources | Evidence",
               [[row["record"], row["period"], row["basis"], _source_cell(row, refs), _file_cell(row)]
                for row in data["retention"]]),
        "",
        "See the [privacy overview](../results/privacy.md) for the gaps and [privacy notice](privacy_notice.md) for the public summary.",
        "",
        *_source_section(data["retention"], refs),
    ]
    return _draft("Retention schedule", data["disclaimer"], body)


def _notice(data, refs):
    body = [
        "Template privacy notice at collection for the client. It must name the client, its address, privacy contact and competent authority before publication. It is not a published notice.",
        "",
    ]
    for row in data["notice"]:
        body.extend([f"## {row['heading']}", "", row["text"], "",
                     f"Primary sources: {_source_cell(row, refs)}", "",
                     f"Evidence: {_file_cell(row)}", ""])
    body.extend(["## Data-subject rights under the GDPR", "",
                 _table("Right | Draft response and gap | Primary sources | Evidence",
                        [[row["right"], row["draft_response"], _source_cell(row, refs), _file_cell(row)]
                         for row in data["rights"]]), "",
                 "See the [retention schedule](retention.md) and the [record of processing](record_of_processing.md).", ""])
    body.extend(_source_section(data["notice"] + data["rights"], refs))
    return _draft("Privacy notice at collection", data["disclaimer"], body)


def render(data, refs):
    return {
        "privacy": _overview(data, refs),
        "record_of_processing": _record(data, refs),
        "dpia_screening": _dpia(data, refs),
        "retention": _retention(data, refs),
        "privacy_notice": _notice(data, refs),
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--print", dest="page", choices=sorted(PAGES), help="print one generated page")
    args = parser.parse_args(argv)
    try:
        data = load(FILE)
        refs = load_sources(SOURCES)
        found = defects(data, refs)
    except (OSError, ValueError, TypeError, KeyError):
        print("Invalid or missing privacy input or source record", file=sys.stderr)
        return 1
    if found:
        print("\n".join(found))
        return 1
    pages = render(data, refs)
    if args.page:
        print(pages[args.page], end="")
        return 0
    stale = [name for name, path in PAGES.items()
             if not path.is_file() or path.read_bytes() != pages[name].encode("utf-8")]
    if stale:
        print("Privacy drafts are out of date: run --print PAGE and write the pages: " + ", ".join(stale))
        return 1
    print(f"{len(PAGES)} privacy drafts checked")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
