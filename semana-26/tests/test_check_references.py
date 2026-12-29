"""The clause index of the ISO standards: what it accepts, and what it refuses."""
import json
import subprocess
import sys

import check_references as refs
import pytest

PREVIEW = "https://cdn.standards.iteh.ai/samples/1/a/ISO.pdf"
CROSSWALK = "https://airc.nist.gov/docs/crosswalk.pdf"
CONTROLS = {f"A.2.{number}": "Topic" for number in range(1, 39)}


def group(clauses, basis="preview", url=PREVIEW, **changes):
    return {"basis": basis, "source_url": url, "read_on": "2026-12-28", "clauses": clauses} | changes


def index(*groups, standard="ISO/IEC 42005:2025"):
    return {standard: list(groups)}


def test_the_index_of_the_repository_is_right():
    assert refs.defects(refs.load(refs.INDEX)) == []


def test_it_holds_the_38_controls_and_the_clause_that_asks_for_an_impact_assessment():
    known = refs.known(refs.load(refs.INDEX))
    assert sum(name.startswith("ISO/IEC 42001:2023 A.") for name in known) == 38
    assert {"ISO/IEC 42001:2023 6.1.4", "ISO/IEC 42005:2025 6.8.2", "ISO/IEC 23894:2023 6.5.2"} <= known


def test_a_good_index_has_no_defects():
    assert refs.defects(index(group({"5.1": "General points"}), group({"5.2": "The record"}, "crosswalk", CROSSWALK))) == []


@pytest.mark.parametrize("basis, url", [
    ("preview", CROSSWALK),
    ("crosswalk", PREVIEW),
    ("preview", "https://cdn.standards.iteh.ai.evil.example/a.pdf"),
    ("preview", "https://evil.example/cdn.standards.iteh.ai"),
])
def test_a_source_that_is_not_the_one_its_basis_names_is_refused(basis, url):
    assert refs.defects(index(group({"5.1": "General"}, basis, url))) == [f"ISO/IEC 42005:2025: not a {basis} source: {url}"]


@pytest.mark.parametrize("topic", ["", "<b>Roles</b>", "[a](b)", "see www.example.com", "zero\u200bwidth"])
def test_a_topic_that_is_not_plain_text_is_refused(topic):
    assert refs.defects(index(group({"5.1": topic})))


def test_a_topic_long_enough_to_be_a_copy_is_refused():
    assert refs.defects(index(group({"5.1": "a" * 80}))) == []
    assert refs.defects(index(group({"5.1": "a" * 81})))


def test_a_clause_in_two_groups_is_refused():
    assert refs.defects(index(group({"5.1": "One"}), group({"5.1": "Two"}))) == ["ISO/IEC 42005:2025 5.1: repeated"]


@pytest.mark.parametrize("wrong", [
    [],
    {},
    index(),
    index(group({})),
    index(group({"5.1": "General"}), standard="ISO/IEC 99999:2025"),
    index(group({"five": "General"})),
    index(group({"5.1": "General"}, read_on="yesterday")),
    index(group({"5.1": "General"}, basis="blog")),
    index(group({"5.1": "General"}, url="http://cdn.standards.iteh.ai/a.pdf")),
    index(group({"5.1": "General"}, note="extra")),
])
def test_a_wrong_shape_is_refused(wrong):
    assert refs.defects(wrong)


@pytest.mark.parametrize("count, expected", [(38, []), (37, ["ISO/IEC 42001:2023: 37 controls, and Annex A has 38"])])
def test_annex_a_must_be_whole(count, expected):
    controls = dict(list(CONTROLS.items())[:count])
    assert refs.defects(index(group(controls), standard="ISO/IEC 42001:2023")) == expected


def test_a_key_written_twice_in_the_file_is_refused(tmp_path):
    file = tmp_path / "references.json"
    file.write_text('{"5.1": "One", "5.1": "Two"}', encoding="utf-8")
    with pytest.raises(ValueError, match="written twice: 5.1"):
        refs.load(file)


def test_the_command_says_how_many_clauses_it_checked_and_fails_on_a_defect(tmp_path, capsys):
    file = tmp_path / "references.json"
    file.write_text(json.dumps(index(group({"5.1": "One", "5.2": "Two"}))), encoding="utf-8")
    assert refs.main(["--file", str(file)]) == 0
    assert capsys.readouterr().out == "2 clauses checked\n"
    file.write_text(json.dumps(index(group({"5.1": "One"}), group({"5.1": "Two"}))), encoding="utf-8")
    assert refs.main(["--file", str(file)]) == 1
    assert capsys.readouterr().out == "ISO/IEC 42005:2025 5.1: repeated\n"


def test_it_runs_as_a_command_from_the_root_of_the_repository():
    run = subprocess.run([sys.executable, "semana-26/toolkit/check_references.py"], cwd=refs.ROOT, capture_output=True, text=True, check=False)
    assert run.returncode == 0 and run.stdout.endswith("clauses checked\n"), run.stdout + run.stderr
