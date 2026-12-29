"""Make the blank impact assessment for clients and its guide from the schema, or check them. Offline.

    python semana-26/toolkit/build_template.py            # fail if one of the two is out of date
    python semana-26/toolkit/build_template.py --write    # write them

The help and the accepted values come from assessment_schema.json, so the guide cannot ask for something that the check refuses.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import check_assessment
from build_pages import markdown_table, update, update_page
from check_references import HERE

SCHEMA = check_assessment.SCHEMA.schema
TEMPLATE = HERE.parent / "template"
BLANK, GUIDE = "blank.json", "README.md"
Node = dict[str, Any]


def _resolved(node: Node) -> Node:
    """The node with what its reference says; what the node says itself wins."""
    if "$ref" not in node:
        return node
    return _resolved(SCHEMA["$defs"][node["$ref"].removeprefix("#/$defs/")]) | node


def _empty(node: Node) -> Any:
    node = _resolved(node)
    if "oneOf" in node:
        return _empty(node["oneOf"][0])
    if "properties" in node:
        return {name: _empty(node["properties"][name]) for name in node.get("required", node["properties"])}
    if node.get("type") == "array":
        item = _empty(node["items"])
        return [item] if item else []
    return ""


def blank() -> Node:
    """An assessment with every required field and nothing in it."""
    return _empty(SCHEMA)


def _accepts(node: Node) -> str:
    return ", ".join(node["enum"]) if "enum" in node else node["title"]


def _fields(node: Node) -> str:
    fields = {name: _resolved(field) for name, field in node["properties"].items()}
    rows = [(f"`{name}`", field["description"], _accepts(field)) for name, field in fields.items()]
    return markdown_table("Field | What to write | What it accepts", rows)


def _clauses(node: Node) -> str:
    topics = check_assessment.topics()
    rows = [(f"`{number}`", f"{topics[number]}. {field['description']}") for number, field in node["properties"].items()]
    return markdown_table("Clause | What to write", rows)


def guide() -> str:
    """One table per part of the file, in the file's order."""
    parts, shared = SCHEMA["properties"], SCHEMA["$defs"]
    sections = {
        "The file": _fields(SCHEMA),
        "`description`: one list of claims per clause of ISO/IEC 42005": _clauses(parts["description"]),
        "Each claim of `description`": _fields({"properties": shared["shown"]["properties"] | shared["unknown"]["properties"]}),
        **{f"`{name}`: each one": _fields(parts[name]["items"]) for name in ("parties", "benefits", "harms")},
        "`treatment` of each harm": _fields(shared["treatment"]),
        "`decision`": _fields(parts["decision"]),
    }
    return "\n\n".join(f"### {title}\n\n{table}" for title, table in sections.items())


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build the blank impact assessment and its guide.")
    parser.add_argument("--folder", type=Path, default=TEMPLATE, help="the folder of the template")
    parser.add_argument("--write", action="store_true", help="write the two files")
    args = parser.parse_args(argv)
    form = json.dumps(blank(), indent=2) + "\n"
    found = update(args.folder / BLANK, form, args.write) + update_page(args.folder / GUIDE, guide(), args.write)
    print("\n".join(found) or "template up to date")
    return 1 if found else 0


if __name__ == "__main__":
    raise SystemExit(main())
