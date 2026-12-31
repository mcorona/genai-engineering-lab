"""Provider records must point to dated primary pages or say ask in the contract."""
import importlib
import subprocess
import sys
from datetime import date, timedelta
from pathlib import Path

import pytest

WEEK = Path(__file__).absolute().parents[1]
IDS = ["anthropic", "aws", "google", "microsoft"]


def test_provider_files_exist():
    assert sorted(path.stem for path in (WEEK / "providers").glob("*.json")) == IDS


@pytest.fixture
def providers(monkeypatch):
    monkeypatch.syspath_prepend(str(WEEK / "toolkit"))
    return importlib.import_module("build_providers")


def test_page_is_reproducible(providers, capsys):
    assert providers.main(["--print"]) == 0
    text = capsys.readouterr().out
    assert text == providers.PAGE.read_text(encoding="utf-8")
    assert "Not legal advice" in text
    assert "not stated in public terms; ask in the contract" in text
    assert "Baseline" in text and "linea_base.md" in text
    assert providers.main([]) == 0, capsys.readouterr().out


def test_cli_runs_in_an_isolated_interpreter(tmp_path):
    script = WEEK / "toolkit/build_providers.py"
    result = subprocess.run([sys.executable, "-I", "-B", str(script), "--print"], cwd=tmp_path,
                            capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stderr
    assert result.stderr == ""
    assert result.stdout == (WEEK / "results/providers.md").read_text(encoding="utf-8")


def test_four_providers_cover_every_topic(providers):
    docs = providers.load_providers()
    assert sorted(docs) == IDS
    assert providers.defects(docs) == []
    for doc in docs.values():
        assert set(doc["answers"]) == set(providers.TOPICS)
        assert doc["measured"]


@pytest.mark.parametrize("topic", [
    "training_opt_out", "retention_abuse", "location", "subprocessors", "dpa_security",
    "acceptable_use", "ip_indemnity", "deprecation", "quotas_sla_exit",
])
def test_missing_answer_is_rejected(providers, topic):
    docs = providers.load_providers()
    del docs["aws"]["answers"][topic]
    assert "aws: schema at $.answers" in "\n".join(providers.defects(docs))


def test_unknown_source_reference_is_rejected(providers):
    docs = providers.load_providers()
    docs["aws"]["answers"]["training_opt_out"]["sources"] = ["missing-source"]
    assert "aws: unknown source reference" in providers.defects(docs)


def test_unsupported_answer_is_rejected(providers):
    docs = providers.load_providers()
    docs["aws"]["answers"]["training_opt_out"] = {"text": "A claim with no evidence.", "sources": []}
    assert "aws: answer without a dated source" in providers.defects(docs)


def test_exact_contract_gap_answer_is_allowed(providers):
    docs = providers.load_providers()
    docs["aws"]["answers"]["training_opt_out"] = {"text": providers.GAP, "sources": []}
    assert providers.defects(docs) == []


@pytest.mark.parametrize("pid,topic,keys", [
    ("aws", "subprocessors", {"dpa"}),
    ("aws", "dpa_security", {"dpa", "soc", "iso", "iso42001"}),
    ("aws", "ip_indemnity", {"terms", "models"}),
    ("aws", "quotas_sla_exit", {"sla", "agreement", "dpa"}),
    ("microsoft", "retention_abuse", {"howto", "hosting"}),
    ("microsoft", "location", {"hosting", "regions"}),
    ("microsoft", "deprecation", {"lifecycle", "schedule"}),
    ("microsoft", "quotas_sla_exit", {"quotas", "hosting"}),
    ("google", "dpa_security", {"dpa", "iso42001"}),
    ("google", "acceptable_use", {"terms", "aup"}),
    ("google", "deprecation", {"haiku", "versions"}),
    ("google", "quotas_sla_exit", {"sla", "agreement", "dpa"}),
    ("anthropic", "retention_abuse", {"privacy", "access"}),
    ("anthropic", "deprecation", {"deprecations", "foundry"}),
    ("google", "ip_indemnity", {"terms", "partner"}),
    ("microsoft", "ip_indemnity", {"terms", "glossary"}),
    ("microsoft", "acceptable_use", {"models", "conduct"}),
    ("anthropic", "subprocessors", {"dpa", "specific"}),
    ("anthropic", "quotas_sla_exit", {"limits", "terms", "tiers"}),
])
def test_answers_cite_the_pages_that_state_the_terms(providers, pid, topic, keys):
    answer = providers.load_providers()[pid]["answers"][topic]
    assert keys <= set(answer["sources"])
    assert answer["text"] != providers.GAP


@pytest.mark.parametrize("pid,topic", [
    ("aws", "ip_indemnity"), ("aws", "quotas_sla_exit"),
    ("google", "subprocessors"), ("google", "dpa_security"), ("google", "deprecation"),
    ("microsoft", "dpa_security"), ("microsoft", "deprecation"), ("microsoft", "ip_indemnity"),
    ("anthropic", "training_opt_out"), ("anthropic", "retention_abuse"),
])
def test_terms_found_in_public_pages_are_not_reported_as_missing(providers, pid, topic):
    assert providers.GAP not in providers.load_providers()[pid]["answers"][topic]["text"]


@pytest.mark.parametrize("days,rejected", [(0, False), (1, True)])
def test_reading_date_may_be_today_but_not_tomorrow(providers, days, rejected):
    docs = providers.load_providers()
    docs["aws"]["sources"]["faq"]["read_on"] = (date.today() + timedelta(days=days)).isoformat()
    assert ("aws: source faq is dated in the future" in providers.defects(docs)) is rejected


@pytest.mark.parametrize("field,value", [
    ("url", None),("url", ""), ("url", "http://aws.amazon.com/bedrock/faqs/"),
    ("url", "https://aws.amazon.com.evil.invalid/bedrock/faqs/"),
    ("url", "https://aws.amazon.com@evil.invalid/bedrock/faqs/"),
    ("url", "https://aws.amazon.com/bedrock/faqs/)[other](x"),
    ("url", "https://cloud.google.com/terms/service-terms"),
    ("url", "https://aws.amazon.com/bedrock/faqs/\n"),
    ("read_on", None), ("read_on", ""), ("read_on", "2026-02-30"), ("read_on", "9999-12-31"),
    ("read_on", 20261230), ("read_on", "2026-12-30T00:00:00"),
    ("title", "[bad](file:///private)"), ("title", "a | b"), ("title", ""), ("title", "<script>x</script>"),
    ("note", "extra"),
])
def test_bad_source_record_is_rejected(providers, field, value):
    docs = providers.load_providers()
    source = docs["aws"]["sources"]["faq"]
    if value is None:
        del source[field]
    else:
        source[field] = value
    assert providers.defects(docs)


@pytest.mark.parametrize("bad", ["<script>alert(1)</script>", "not stated", "line one\nline two", "[link](https://x.invalid)"])
def test_unsafe_answer_text_is_rejected(providers, bad):
    docs = providers.load_providers()
    docs["aws"]["answers"]["training_opt_out"]["text"] = bad
    assert providers.defects(docs)


@pytest.mark.parametrize("path", [
    "../../../etc/passwd", "/etc/passwd", "semana-22/resultados/no-such-file.md",
    "semana-22/resultados/matriz.txt", "README.md", "",
])
def test_measured_baseline_needs_a_repository_markdown_file(providers, path):
    docs = providers.load_providers()
    docs["aws"]["measured"][0]["evidence"] = [path]
    assert providers.defects(docs)


@pytest.mark.parametrize("field", ["name", "scope"])
def test_unsafe_provider_heading_is_rejected(providers, field):
    docs = providers.load_providers()
    docs["aws"][field] = "[bad](file:///private)"
    assert providers.defects(docs)


def test_unsafe_baseline_text_is_rejected(providers):
    docs = providers.load_providers()
    docs["aws"]["measured"][0]["text"] = "<script>x</script>"
    assert providers.defects(docs)


def test_missing_document_and_non_mapping_are_rejected(providers):
    docs = providers.load_providers()
    del docs["aws"]
    assert "providers: expected exactly the four provider files" in providers.defects(docs)
    assert "aws: missing or invalid provider record" in providers.defects(docs)
    assert providers.defects([]) == ["providers: not a mapping"]
    with pytest.raises(ValueError):
        providers.content(docs)


def test_main_rejects_invalid_records_without_printing(providers, monkeypatch, capsys):
    monkeypatch.setattr(providers, "load_providers", lambda: {"aws": "invalid"})
    assert providers.main(["--print"]) == 1
    output = capsys.readouterr()
    assert "aws" in output.err
    assert "invalid" not in output.out


def test_unknown_provider_or_id_mismatch_is_rejected(providers):
    docs = providers.load_providers()
    docs["extra"] = docs["aws"]
    assert providers.defects(docs)
    docs = providers.load_providers()
    docs["aws"]["id"] = "google"
    assert providers.defects(docs)


def test_invalid_input_is_not_printed(providers, tmp_path, monkeypatch, capsys):
    (tmp_path / "aws.json").write_text('{"private-marker": {}, "private-marker": {}}', encoding="utf-8")
    monkeypatch.setattr(providers, "FOLDER", tmp_path)
    assert providers.main(["--print"]) == 1
    output = capsys.readouterr()
    assert "private-marker" not in output.out + output.err


def test_stale_page_fails_without_rewriting(providers, tmp_path, monkeypatch, capsys):
    page = tmp_path / "providers.md"
    page.write_text("stale", encoding="utf-8")
    monkeypatch.setattr(providers, "PAGE", page)
    assert providers.main([]) == 1
    assert "--print" in capsys.readouterr().out
    assert page.read_text(encoding="utf-8") == "stale"
