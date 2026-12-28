"""Lab A (exam skills 1.3.1 and 1.4.5): keep a knowledge base current without damaging it.

Three steps, all offline: a quality gate, a plan from content hashes, and the plan applied to a store in memory. On AWS the
gate would be Glue Data Quality or a Lambda function, and the last step a Knowledge Base ingestion job; neither runs here.

`sync` takes the tenant's whole current set of documents, so what is absent was deleted at the source. That makes an empty
or truncated export dangerous: more deletions than `max_delete_ratio` stop the sync before anything changes.
"""
from __future__ import annotations

import datetime
import hashlib
import json
import re
from collections.abc import Sequence
from dataclasses import asdict, dataclass, field

MIN_CHARS = 40
CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
ISO_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")


class UnsafeSync(Exception):
    """The batch would lose data or cross tenants; nothing was applied."""


@dataclass(frozen=True)
class Document:
    id: str
    text: str
    tenant: str
    updated: str
    owner: str

    def fingerprint(self) -> str:
        """Text and metadata: a new owner or date must reach the index too. JSON keeps the fields apart."""
        return hashlib.sha256(json.dumps(asdict(self)).encode()).hexdigest()


@dataclass
class Store:
    """Stands in for the vector index. The key holds the tenant, so two tenants can use the same document ID."""
    items: dict[tuple[str, str], Document] = field(default_factory=dict)

    def ids(self, tenant: str) -> set[str]:
        return {name for owner, name in self.items if owner == tenant}


@dataclass(frozen=True)
class Plan:
    add: tuple[str, ...]
    update: tuple[str, ...]
    delete: tuple[str, ...]
    unchanged: tuple[str, ...]
    rejected: dict[str, list[str]]


def _is_date(value: str) -> bool:
    try:
        return bool(ISO_DATE.fullmatch(value)) and bool(datetime.date.fromisoformat(value))
    except ValueError:
        return False


def problems(document: Document) -> list[str]:
    """Why a document must not be ingested; empty when it can be."""
    checks = {
        "no id": not document.id,
        "too short": len(document.text.strip()) < MIN_CHARS,
        "broken encoding": "\ufffd" in document.text,
        "control characters": CONTROL.search(document.text),
        "no owner": not document.owner,
        "date is not ISO": not _is_date(document.updated),
    }
    return [reason for reason, failed in checks.items() if failed]


def _refuse_mixed_batch(tenant: str, documents: Sequence[Document]) -> None:
    seen: set[str] = set()
    for document in documents:
        if document.tenant != tenant:
            raise UnsafeSync(f"document {document.id!r} belongs to {document.tenant!r}, not to {tenant!r}")
        if document.id in seen:
            raise UnsafeSync(f"the batch holds twice the document {document.id!r}")
        seen.add(document.id)


def plan_sync(store: Store, tenant: str, documents: Sequence[Document], max_delete_ratio: float = 0.3) -> Plan:
    """What a sync would do. A rejected document that is already indexed keeps its last good version."""
    _refuse_mixed_batch(tenant, documents)
    indexed = store.ids(tenant)
    rejected = {d.id: found for d in documents if (found := problems(d))}
    groups: dict[str, list[str]] = {"add": [], "update": [], "unchanged": []}
    for document in documents:
        if document.id in rejected:
            continue
        if document.id not in indexed:
            groups["add"].append(document.id)
        elif store.items[(tenant, document.id)].fingerprint() != document.fingerprint():
            groups["update"].append(document.id)
        else:
            groups["unchanged"].append(document.id)
    delete = indexed - {d.id for d in documents}
    if len(delete) > max_delete_ratio * len(indexed):
        raise UnsafeSync(f"the batch would delete {len(delete)} of {len(indexed)} documents of {tenant!r}")
    return Plan(delete=tuple(sorted(delete)), rejected=rejected, **{k: tuple(sorted(v)) for k, v in groups.items()})


def sync(store: Store, tenant: str, documents: Sequence[Document], max_delete_ratio: float = 0.3) -> Plan:
    """Plan, then apply. Running it twice with the same documents changes nothing the second time."""
    plan = plan_sync(store, tenant, documents, max_delete_ratio)
    by_id = {d.id: d for d in documents}
    for name in plan.add + plan.update:
        store.items[(tenant, name)] = by_id[name]
    for name in plan.delete:
        del store.items[(tenant, name)]
    return plan
