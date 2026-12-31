"""The due-diligence checklist must be complete, reproducible and tied to references."""
import importlib
from pathlib import Path

import pytest

WEEK = Path(__file__).absolute().parents[1]


@pytest.fixture
def checklist(monkeypatch):
    monkeypatch.syspath_prepend(str(WEEK / "toolkit"))
    return importlib.import_module("build_checklist")


def test_checklist_files_exist():
    for relative in ("checklist/checklist.json", "checklist/example.json"):
        assert (WEEK / relative).is_file(), f"missing {relative}"


def test_generated_pages_match_data(checklist):
    data = checklist.load(checklist.FILE)
    providers = checklist.build_providers.load_providers()
    example = checklist.load(checklist.EXAMPLE)
    assert checklist.defects(data, providers, example) == []
    generated = checklist.generated(data, providers, example)
    assert set(generated) == set(checklist.page_paths())
    for relative, text in generated.items():
        assert (WEEK / relative).read_text(encoding="utf-8") == text
        assert "Not legal advice" in text or relative.endswith(".json")
        if relative.startswith("checklist/filled/"):
            assert "(../../../semana-" in text


def test_print_and_check(checklist, capsys):
    assert checklist.main(["--print", "checklist"]) == 0
    assert capsys.readouterr().out == (WEEK / "checklist/checklist.md").read_text(encoding="utf-8")
    assert checklist.main([]) == 0


@pytest.mark.parametrize("field", ["why", "evidence_to_request", "red_flags"])
def test_question_without_required_content_fails(checklist, field):
    data = checklist.load(checklist.FILE)
    data["questions"][0][field] = "" if field == "why" else []
    assert checklist.defects(data, checklist.build_providers.load_providers(), checklist.load(checklist.EXAMPLE))


@pytest.mark.parametrize("family,bad", [
    ("iso", "ISO/IEC 42001:2023 Z.9.9"),
    ("eu_ai_act", "EU AI Act Article 999"),
    ("nist", "nist-genai-nonexistent"),
])
def test_invalid_control_mapping_fails(checklist, family, bad):
    data = checklist.load(checklist.FILE)
    data["questions"][0]["mappings"][family] = [bad]
    assert checklist.defects(data, checklist.build_providers.load_providers(), checklist.load(checklist.EXAMPLE))


def test_duplicate_question_and_unknown_provider_topic_fail(checklist):
    data = checklist.load(checklist.FILE)
    data["questions"][1]["id"] = data["questions"][0]["id"]
    assert checklist.defects(data, checklist.build_providers.load_providers(), checklist.load(checklist.EXAMPLE))
    data = checklist.load(checklist.FILE)
    data["questions"][0]["provider_topic"] = "not-a-topic"
    assert checklist.defects(data, checklist.build_providers.load_providers(), checklist.load(checklist.EXAMPLE))


@pytest.mark.parametrize("field,bad", [
    ("question", "[bad](file:///private)"),
    ("why", "x | y"),
    ("group", "<script>x</script>"),
    ("evidence_to_request", ["ok", "two\nlines"]),
    ("red_flags", [""]),
])
def test_unsafe_or_empty_text_is_rejected(checklist, field, bad):
    data = checklist.load(checklist.FILE)
    data["questions"][0][field] = bad
    assert checklist.defects(data, checklist.build_providers.load_providers(), checklist.load(checklist.EXAMPLE))


def test_missing_or_unsupported_provider_answer_fails(checklist):
    data = checklist.load(checklist.FILE)
    providers = checklist.build_providers.load_providers()
    providers["aws"]["answers"].pop("training_opt_out")
    assert checklist.defects(data, providers, checklist.load(checklist.EXAMPLE))
    providers = checklist.build_providers.load_providers()
    providers["aws"]["answers"]["training_opt_out"] = {"text": "An unsupported claim.", "sources": []}
    assert checklist.defects(data, providers, checklist.load(checklist.EXAMPLE))


@pytest.mark.parametrize("field,bad", [
    ("answer", ""), ("answer", "[bad](file:///private)"),
    ("source_url", "http://example.com/terms"), ("source_url", "https://example.com@evil.invalid/x"),
    ("read_on", "9999-12-31"), ("read_on", "2026-02-30"),
])
def test_bad_client_answer_fails(checklist, field, bad):
    example = checklist.load(checklist.EXAMPLE)
    example["answers"][checklist.load(checklist.FILE)["questions"][0]["id"]][field] = bad
    assert checklist.example_defects(example, checklist.load(checklist.FILE))


def test_blank_form_is_refused_until_filled(checklist):
    data = checklist.load(checklist.FILE)
    blank = checklist.blank(data)
    assert checklist.example_defects(blank, data)
    filled = checklist.load(checklist.EXAMPLE)
    assert checklist.example_defects(filled, data) == []


def test_a_client_can_check_a_completed_form(checklist, capsys):
    assert checklist.main(["--file", str(WEEK / "checklist/example.json")]) == 0
    assert "complete" in capsys.readouterr().out
    assert checklist.main(["--file", str(WEEK / "checklist/blank.json")]) == 1
    assert "provider_name" in capsys.readouterr().err
    assert "--file" in (WEEK / "checklist/blank.md").read_text(encoding="utf-8")


@pytest.mark.parametrize("text", ["[]", "{", '{"provider_name": 5, "assessed_on": 5, "answers": {}}'])
def test_a_malformed_client_form_fails_without_a_traceback(checklist, tmp_path, capsys, text):
    form = tmp_path / "form.json"
    form.write_text(text, encoding="utf-8")
    assert checklist.main(["--file", str(form)]) == 1
    assert capsys.readouterr().out == ""


def test_gap_phrase_requires_no_fake_source(checklist):
    data = checklist.load(checklist.FILE)
    example = checklist.load(checklist.EXAMPLE)
    qid = data["questions"][0]["id"]
    example["answers"][qid] = {"answer": checklist.GAP, "source_url": "", "read_on": ""}
    assert checklist.example_defects(example, data) == []
    example["answers"][qid]["source_url"] = "https://example.com/terms"
    assert checklist.example_defects(example, data)


def test_stale_page_fails_without_writing(checklist, tmp_path, monkeypatch, capsys):
    target = tmp_path / "checklist/checklist.md"
    target.parent.mkdir()
    target.write_text("old", encoding="utf-8")
    monkeypatch.setattr(checklist, "OUTPUTS", {"checklist": target})
    assert checklist.main([]) == 1
    assert "--print" in capsys.readouterr().out
    assert target.read_text(encoding="utf-8") == "old"


def test_duplicate_keys_are_rejected(checklist, tmp_path):
    path = tmp_path / "dupes.json"
    path.write_text('{"title": "a", "title": "b"}', encoding="utf-8")
    with pytest.raises(ValueError):
        checklist.load(path)


def test_malformed_client_response_fails(checklist):
    data = checklist.load(checklist.FILE)
    example = checklist.load(checklist.EXAMPLE)
    assert checklist.example_defects([], data)
    malformed = checklist.load(checklist.EXAMPLE)
    malformed["assessed_on"] = "9999-12-31"
    assert checklist.example_defects(malformed, data)
    bad = checklist.load(checklist.EXAMPLE)
    bad["answers"][data["questions"][0]["id"]] = ["not", "an", "object"]
    assert checklist.example_defects(bad, data)
    bad = checklist.load(checklist.EXAMPLE)
    bad["answers"][data["questions"][0]["id"]]["answer"] = 12
    assert checklist.example_defects(bad, data)
    bad = checklist.load(checklist.EXAMPLE)
    bad["answers"][data["questions"][0]["id"]]["answer"] = "not stated"
    assert checklist.example_defects(bad, data)


def test_header_and_topic_defects(checklist):
    data = checklist.load(checklist.FILE)
    data["disclaimer"] = "<script>x</script>"
    assert checklist.defects(data, checklist.build_providers.load_providers(), checklist.load(checklist.EXAMPLE))
    data = checklist.load(checklist.FILE)
    data["questions"][1]["provider_topic"] = data["questions"][0]["provider_topic"]
    assert checklist.defects(data, checklist.build_providers.load_providers(), checklist.load(checklist.EXAMPLE))


def test_main_errors_are_generic(checklist, tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(checklist, "FILE", tmp_path / "missing-private-marker.json")
    assert checklist.main([]) == 1
    assert "private-marker" not in capsys.readouterr().err
    monkeypatch.undo()
    assert checklist.main(["--print", "no-such-page"]) == 1
    assert "Unknown" in capsys.readouterr().err


def test_partial_and_wrong_shapes_are_rejected(checklist):
    data = checklist.load(checklist.FILE)
    example = checklist.load(checklist.EXAMPLE)
    wrong_keys = checklist.load(checklist.EXAMPLE)
    wrong_keys["answers"][data["questions"][0]["id"]] = {"answer": "only one key"}
    assert checklist.example_defects(wrong_keys, data)
    missing_outer = checklist.load(checklist.EXAMPLE)
    missing_outer.pop("answers")
    assert checklist.example_defects(missing_outer, data)
    list_answers = checklist.load(checklist.EXAMPLE)
    list_answers["answers"] = [question["id"] for question in data["questions"]]
    assert checklist.example_defects(list_answers, data)
    missing_one = checklist.load(checklist.EXAMPLE)
    missing_one["answers"].pop(data["questions"][0]["id"])
    assert checklist.example_defects(missing_one, data)
    assert checklist.example_defects(example, data) == []


def test_duplicate_topic_with_unique_id_is_specific(checklist):
    import copy
    data = checklist.load(checklist.FILE)
    extra = copy.deepcopy(data["questions"][0])
    extra["id"] = "extra-duplicate-topic"
    data["questions"].append(extra)
    found = checklist.defects(data, checklist.build_providers.load_providers(), checklist.load(checklist.EXAMPLE))
    assert "questions must cover each provider topic exactly once" in found


def test_main_reports_defects_without_printing(checklist, monkeypatch, capsys):
    monkeypatch.setattr(checklist, "defects", lambda data, providers, example: ["private-marker"])
    assert checklist.main(["--print", "checklist"]) == 1
    output = capsys.readouterr()
    assert "private-marker" in output.err
    assert "private-marker" not in output.out
