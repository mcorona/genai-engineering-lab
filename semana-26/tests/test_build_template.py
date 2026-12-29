"""The blank assessment for clients: made from the schema, with help for every field, and refused until somebody fills it."""
import json
import shutil

import build_assessment as ba
import build_template as bt
import check_assessment as ca
import pytest

EXAMPLE = bt.TEMPLATE / "example.json"


def fields(schema):
    """Every named field of the schema, at any depth."""
    if isinstance(schema, dict):
        for name, field in schema.get("properties", {}).items():
            yield name, field
        for value in schema.values():
            yield from fields(value)
    elif isinstance(schema, list):
        for value in schema:
            yield from fields(value)


def test_the_template_of_the_repository_is_up_to_date():
    assert bt.main([]) == 0


def test_the_blank_has_every_field_and_nothing_filled():
    blank = bt.blank()
    assert list(blank) == ["name", "assessed_on", "description", "parties", "benefits", "harms", "decision"]
    assert list(blank["description"]) == ca.description_clauses()
    assert blank["description"]["6.2"] == [{"says": "", "evidence": []}]
    assert blank["parties"] == [{"id": "", "who": "", "relation": ""}]
    assert blank["harms"][0]["treatment"] == {"option": "", "action": "", "owner": "", "when": "", "left": {"likelihood": "", "impact": ""}}
    assert blank["decision"] == {"status": "", "says": "", "accepts": []}


def test_the_blank_is_refused_until_somebody_fills_it():
    found = "\n".join(ca.defects(bt.blank()))
    assert all(field in found for field in ("$.name", "$.assessed_on", "$.parties[0].who", "$.harms[0].says", "$.decision.status"))


def test_the_schema_names_the_same_clauses_as_the_index():
    assert list(ca.SCHEMA.schema["properties"]["description"]["properties"]) == ca.description_clauses()


def test_the_guide_has_a_line_of_help_for_every_field():
    guide = bt.guide()
    named = [(name, field["description"]) for name, field in fields(ca.SCHEMA.schema) if isinstance(field, dict) and "description" in field]
    assert {"name", "assessed_on", "6.2", "6.6.2", "who", "likelihood", "option", "left", "accepts", "signed_by"} <= {name for name, _ in named}
    assert all(help_text in guide for _, help_text in named)


def test_the_guide_says_what_each_field_accepts():
    lines = bt.guide().splitlines()
    assert "| Field | What to write | What it accepts |" in lines
    assert any(line.startswith("| `relation` | ") and line.endswith(" | direct, other |") for line in lines)
    assert any(line.startswith("| `likelihood` | ") and line.endswith(" | low, medium, high |") for line in lines)
    assert any(line.startswith("| `assessed_on` | ") and line.endswith(" | A date, YYYY-MM-DD |") for line in lines)
    assert any(line.startswith("| `who` | ") and line.endswith(" | Text, up to 400 characters |") for line in lines)
    assert any(line.startswith("| `6.2` | Its scope. ") for line in lines)


def test_the_titles_of_the_guide_follow_the_file():
    titles = [line for line in bt.guide().splitlines() if line.startswith("### ")]
    assert titles == ["### The file", "### `description`: one list of claims per clause of ISO/IEC 42005", "### Each claim of `description`",
                      "### `parties`: each one", "### `benefits`: each one", "### `harms`: each one", "### `treatment` of each harm", "### `decision`"]


@pytest.mark.parametrize("name", [bt.BLANK, bt.GUIDE])
def test_an_edited_file_fails_the_check_until_it_is_written_again(tmp_path, capsys, name):
    for file in (bt.BLANK, bt.GUIDE):
        shutil.copy(bt.TEMPLATE / file, tmp_path / file)
    before = (tmp_path / name).read_text(encoding="utf-8")
    (tmp_path / name).write_text(before.replace("6.6.2", "6.6.9"), encoding="utf-8")
    assert bt.main(["--folder", str(tmp_path)]) == 1
    assert capsys.readouterr().out == f"{name} is out of date: run again with --write\n"
    assert bt.main(["--folder", str(tmp_path), "--write"]) == 0
    assert (tmp_path / name).read_text(encoding="utf-8") == before
    assert capsys.readouterr().out == "template up to date\n"


def test_the_invented_client_passes_the_same_checks_as_legacybridge():
    assert ca.main(["--file", str(EXAMPLE)]) == 0
    assert ba.main(["--file", str(EXAMPLE), "--page", str(EXAMPLE.with_suffix(".md"))]) == 0


def test_the_invented_client_says_that_it_is_invented():
    assert "invented" in json.loads(EXAMPLE.read_text(encoding="utf-8"))["name"]
    for name in ("example.md", "example_evidence.md"):
        head = (bt.TEMPLATE / name).read_text(encoding="utf-8").split("\n## ")[0]
        assert "**Everything here is invented.**" in head


def test_the_blank_page_can_be_filled():
    page = (bt.TEMPLATE / "page.md").read_text(encoding="utf-8")
    assert "CONTENT" in ba.fill(page, "CONTENT")
    assert all(line in page for line in ("Not legal advice", "not a certification", "for review by the client's counsel"))
