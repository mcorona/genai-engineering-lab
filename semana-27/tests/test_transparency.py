"""Week 27, activity 3: notice text data and the client rendering rule."""
from __future__ import annotations

import importlib
import json
from pathlib import Path

import pytest

WEEK = Path(__file__).absolute().parents[1]
MARCA = {"ai_generated": True, "system": "LegacyBridge", "system_version": "legacybridge-27.0",
         "model": "claude-haiku-4-5-20251001", "time": "2026-12-30T12:00:00Z"}


@pytest.fixture
def render(monkeypatch):
    monkeypatch.syspath_prepend(str(WEEK / "transparency"))
    return importlib.import_module("render")


@pytest.fixture
def notices(render):
    return render.load_notices()


def _answer(**extra):
    return {"id": "c-1", "estado": "respondida", "respuesta": "Hay 12 SKU", "generated_by": MARCA, **extra}


@pytest.mark.parametrize("language", ["en", "es"])
def test_notice_texts_say_what_it_is_can_be_wrong_and_where_the_card_is(notices, language):
    text = notices[language]["first_use"] + " " + notices[language]["each_answer"]
    expected = ("AI", "wrong", "model card") if language == "en" else ("IA", "incorrect", "ficha del modelo")
    assert all(part.casefold() in text.casefold() for part in expected)
    assert (WEEK / "transparency" / notices["model_card"]["href"]).resolve().is_file()
    assert not any(mark in text for mark in ("<", ">"))


def test_render_answer_shows_notice_every_time_and_escapes_answer(render):
    html = render.render_answer(_answer(respuesta="<script>alert(1)</script> & texto"), "es")
    assert "Respuesta generada por IA" in html and "ficha del modelo" in html.casefold()
    assert "<script>alert(1)</script>" not in html
    assert "&lt;script&gt;alert(1)&lt;/script&gt; &amp; texto" in html
    assert "stás usando LegacyBridge" not in html
    assert 'data-model="claude-haiku-4-5-20251001"' in html
    assert 'data-system-version="legacybridge-27.0"' in html


def test_first_use_adds_the_first_use_notice(render):
    first = render.render_answer(_answer(), "es", first_use=True)
    later = render.render_answer(_answer(), "es")
    assert "Estás usando LegacyBridge" in first and "Respuesta generada por IA" in first
    assert "Estás usando LegacyBridge" not in later and "You are using LegacyBridge" in render.render_answer(_answer(), "en", first_use=True)
    assert "AI-generated answer" in render.render_answer(_answer(), "en")


@pytest.mark.parametrize("bad", [
    {}, {"generated_by": None}, {"generated_by": {**MARCA, "ai_generated": False}},
    {"generated_by": {**MARCA, "system_version": ""}}, {"generated_by": {**MARCA, "time": "2026-99-99"}},
    {"generated_by": {**MARCA, "extra": "x"}}, {"generated_by": "ai"},
])
def test_client_refuses_unmarked_or_malformed_answer(render, bad):
    payload = {"estado": "respondida", "respuesta": "texto", **bad}
    with pytest.raises(ValueError):
        render.render_answer(payload, "es")


@pytest.mark.parametrize("bad", [
    {"propuesta": {"motivo": "x"}},
    {"propuesta": {"motivo": "x", "generated_by": {**MARCA, "system": "otro"}}},
    {"propuesta": "not a dict"}, [], None,
])
def test_client_refuses_unmarked_or_malformed_proposed_order(render, bad):
    with pytest.raises(ValueError):
        render.render_proposed_order(bad, "en")


def test_client_shows_generated_notice_on_proposed_order_reason(render):
    vista = {"id": "sol-1", "po_id": 7, "monto": "10.00",
             "propuesta": {"sku": "SKU-0009", "cantidad": 3, "motivo": "<b>reorden</b>", "cedis": 2,
                           "fecha_requerida": "2026-12-05", "generated_by": MARCA}}
    html = render.render_proposed_order(vista, "en")
    assert "AI-generated answer" in html
    assert "You are using LegacyBridge" not in html
    assert "&lt;b&gt;reorden&lt;/b&gt;" in html and "<b>reorden</b>" not in html
    assert 'data-model="claude-haiku-4-5-20251001"' in html
    spanish = render.render_proposed_order(vista, "es")
    assert spanish.count("Respuesta generada por IA") == 1 and "Estás usando LegacyBridge" not in spanish


def test_renderer_escapes_quotes_in_links_and_mark_attributes(render):
    notices = render.load_notices()
    notices["model_card"]["href"] = 'x" onclick="alert(1)'
    link = render._notice(notices, "en", "first_use")
    assert '&quot;' in link and '" onclick="' not in link
    marker = {**MARCA, "model": 'model" data-bad="x'}
    html = render.render_answer({**_answer(), "generated_by": marker}, "en")
    assert 'data-model="model&quot; data-bad=&quot;x"' in html and 'data-bad="x"' not in html


def test_notice_data_is_loaded_from_the_json_file(render):
    raw = json.loads((WEEK / "transparency" / "notices.json").read_text(encoding="utf-8"))
    assert render.load_notices() == raw
    assert raw["model_card"]["href"] == "../../semana-26/results/model_card.md"


@pytest.mark.parametrize("change", [
    lambda d: d.update(extra={}),
    lambda d: d.update(model_card=[]),
    lambda d: d.update(model_card={}),
    lambda d: d.update(model_card={"href": d["model_card"]["href"], "label": d["model_card"]["label"], "extra": 1}),
    lambda d: d["model_card"].update(href="../../../../outside.md"),
    lambda d: d["model_card"].update(href="missing.md"),
    lambda d: d["model_card"].update(label={"en": "Model card"}),
    lambda d: d["model_card"].update(label={"en": "", "es": "Ficha"}),
    lambda d: d.update(en=[]),
    lambda d: d["en"].pop("each_answer"),
    lambda d: d["en"].update(each_answer="AI-generated answer"),
    lambda d: d["es"].update(first_use="<script>{model_card}"),
    lambda d: d["es"].update(first_use="Dos veces {model_card} {model_card}"),
])
def test_unsafe_or_incomplete_notice_data_is_refused(render, tmp_path, monkeypatch, change):
    data = render.load_notices()
    change(data)
    path = tmp_path / "notices.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    monkeypatch.setattr(render, "NOTICES", path)
    with pytest.raises(ValueError):
        render.load_notices()


@pytest.mark.parametrize("href", ["https://example.invalid/x", "", "  "])
def test_invalid_model_card_link_is_rejected_as_a_link(render, tmp_path, monkeypatch, href):
    data = render.load_notices()
    data["model_card"]["href"] = href
    path = tmp_path / "notices.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    monkeypatch.setattr(render, "NOTICES", path)
    with pytest.raises(ValueError, match="invalid model card link"):
        render.load_notices()


def test_renderer_refuses_bad_payload_language_and_text(render):
    with pytest.raises(ValueError):
        render.render_answer(["not", "an", "object"], "en")
    with pytest.raises(ValueError):
        render.render_answer(_answer(), "fr")
    with pytest.raises(ValueError):
        render.render_answer({**_answer(), "respuesta": None}, "en")
    with pytest.raises(ValueError):
        render.render_proposed_order({"propuesta": {"motivo": "x", "generated_by": MARCA}}, "fr")
