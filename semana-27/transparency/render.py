"""Client rendering rule for AI notices and the machine-readable generated_by mark (Week 27, activity 3).

The rule fails closed: an answer or a proposed-order reason without a valid mark is not rendered as if a person had
written it, and every dynamic string is HTML-escaped. The notice texts live in notices.json.
"""
from __future__ import annotations

import html
import json
import os
import sys
from pathlib import Path
from typing import Any

_HERE = Path(__file__).absolute().parent
_ROOT = _HERE.parents[1]
if str(_ROOT / "semana-19") not in sys.path:
    sys.path.insert(0, str(_ROOT / "semana-19"))

from computo import transparency as TR  # noqa: E402

NOTICES = _HERE / "notices.json"
LANGUAGES = ("en", "es")
KEYS = ("first_use", "each_answer")


def _safe_text(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip()) and value.isprintable() and not any(c in value for c in "<>")


def _check_labels(labels: Any) -> None:
    if not isinstance(labels, dict) or set(labels) != set(LANGUAGES):
        raise ValueError("invalid model card labels")
    if not all(_safe_text(labels[language]) for language in LANGUAGES):
        raise ValueError("invalid model card label")


def _check_card(card: Any) -> None:
    if not isinstance(card, dict) or set(card) != {"href", "label"}:
        raise ValueError("invalid model card reference")
    href = card["href"]
    if not _safe_text(href) or "://" in href:
        raise ValueError("invalid model card link")
    target = Path(os.path.abspath(_HERE / href))
    if not target.is_relative_to(Path(os.path.abspath(_ROOT))) or not target.is_file():
        raise ValueError("model card link is outside the repository or missing")
    _check_labels(card["label"])


def _check_row(row: Any) -> None:
    if not isinstance(row, dict) or set(row) != set(KEYS):
        raise ValueError("invalid notice language")
    for key in KEYS:
        text = row[key]
        if not _safe_text(text) or text.count("{model_card}") != 1:
            raise ValueError("invalid notice text")


def load_notices() -> dict[str, Any]:
    """Read and check the notice texts; a missing or unsafe entry stops rendering."""
    data = json.loads(NOTICES.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or set(data) != {"model_card", *LANGUAGES}:
        raise ValueError("invalid notice sections")
    _check_card(data["model_card"])
    for language in LANGUAGES:
        _check_row(data[language])
    return data


def _notice(notices: dict[str, Any], language: str, key: str) -> str:
    card = notices["model_card"]
    link = f'<a href="{html.escape(card["href"], quote=True)}">{html.escape(card["label"][language])}</a>'
    pieces = notices[language][key].split("{model_card}")
    return link.join(html.escape(piece) for piece in pieces)


def _marker(payload: Any) -> dict[str, Any]:
    if not isinstance(payload, dict):
        raise ValueError("a response must be an object")
    marker = payload.get("generated_by")
    if not TR.valid_marker(marker):
        raise ValueError("the response has no valid generated_by mark")
    return marker


def _render_text(text: Any, marker: dict[str, Any], notices: dict[str, Any], language: str,
                 *, first_use: bool) -> str:
    if language not in LANGUAGES:
        raise ValueError("unknown notice language")
    if not isinstance(text, str):
        raise ValueError("the text to render must be a string")
    parts = []
    if first_use:
        parts.append(f'<div class="ai-notice ai-first-use">{_notice(notices, language, "first_use")}</div>')
    parts.append(f'<div class="ai-notice ai-each-answer">{_notice(notices, language, "each_answer")}</div>')
    attrs = {"generated_by": "ai", "system": marker["system"], "system-version": marker["system_version"],
             "model": marker["model"], "generated-at": marker["time"]}
    rendered = " ".join(f'data-{name}="{html.escape(value, quote=True)}"' for name, value in attrs.items())
    parts.append(f'<div class="ai-answer" {rendered}>{html.escape(text)}</div>')
    return "\n".join(parts)


def render_answer(response: dict[str, Any], language: str, *, first_use: bool = False) -> str:
    """Render an API answer with the visible notice at first use and in every answer."""
    marker = _marker(response)
    notices = load_notices()
    return _render_text(response.get("respuesta"), marker, notices, language, first_use=first_use)


def render_proposed_order(order: dict[str, Any], language: str) -> str:
    """Render the reason text of a proposed order from GET /aprobaciones/{id}; it carries its own mark."""
    if not isinstance(order, dict) or not isinstance(order.get("propuesta"), dict):
        raise ValueError("a proposed order must include propuesta")
    proposal = order["propuesta"]
    marker = _marker(proposal)
    notices = load_notices()
    return _render_text(proposal.get("motivo"), marker, notices, language, first_use=False)
