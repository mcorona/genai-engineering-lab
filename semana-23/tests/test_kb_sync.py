"""Lab A: a knowledge base that stays current, without letting a bad batch or another tenant's file damage it."""
import dataclasses

import pytest
from kb_sync import Document, Store, UnsafeSync, plan_sync, problems, sync

TEXT = "Purchase orders over 50,000 pesos need the approval of two people."


def doc(name="po", text=TEXT, tenant="alfa", updated="2026-12-01", owner="purchasing"):
    return Document(id=name, text=text, tenant=tenant, updated=updated, owner=owner)


def batch(count):
    return [doc(f"d{n}", f"{TEXT} Rule {n}.") for n in range(count)]


def filled(documents):
    store = Store()
    sync(store, "alfa", documents)
    return store


# ---------- the quality gate ----------

@pytest.mark.parametrize("change, reason", [
    ({"id": ""}, "no id"),
    ({"text": "   "}, "too short"),
    ({"text": "Too short to be useful."}, "too short"),
    ({"text": TEXT + "\ufffd"}, "broken encoding"),
    ({"text": TEXT + "\x00"}, "control characters"),
    ({"owner": ""}, "no owner"),
    ({"updated": "01/12/2026"}, "date is not ISO"),
    ({"updated": "2026-13-01"}, "date is not ISO"),
])
def test_the_gate_names_what_is_wrong(change, reason):
    assert problems(dataclasses.replace(doc(), **change)) == [reason]


def test_a_good_document_with_lines_and_tabs_passes():
    assert problems(doc(text=f"{TEXT}\n\tSecond line.\r\n")) == []


def test_the_minimum_length_ignores_the_spaces_around():
    assert problems(doc(text="x" * 40)) == []
    assert problems(doc(text="x" * 39 + "   ")) == ["too short"]


# ---------- change detection ----------

def test_only_what_changed_is_ingested():
    store = filled([doc("a"), doc("b"), doc("c"), doc("d")])
    plan = plan_sync(store, "alfa", [doc("a"), doc("b", TEXT + " Changed."), doc("c"), doc("e")])
    assert (plan.add, plan.update, plan.delete, plan.unchanged) == (("e",), ("b",), ("d",), ("a", "c"))


@pytest.mark.parametrize("change", [{"owner": "finance"}, {"updated": "2026-12-02"}])
def test_a_metadata_change_is_a_change(change):
    store = filled([doc("a")])
    assert plan_sync(store, "alfa", [dataclasses.replace(doc("a"), **change)]).update == ("a",)


def test_moving_text_between_fields_changes_the_fingerprint():
    assert doc(updated="2026-12-01", owner="1x").fingerprint() != doc(updated="2026-12-011", owner="x").fingerprint()


def test_running_twice_changes_nothing():
    store = filled(batch(4))
    before = dict(store.items)
    plan = sync(store, "alfa", batch(4))
    assert (plan.add, plan.update, plan.delete) == ((), (), ())
    assert store.items == before


def test_a_deleted_document_leaves_the_store():
    store = filled(batch(4))
    sync(store, "alfa", batch(3))
    assert store.ids("alfa") == {"d0", "d1", "d2"}


# ---------- a bad batch does no damage ----------

def test_a_rejected_update_keeps_the_last_good_version():
    store = filled([doc("a"), doc("b")])
    plan = sync(store, "alfa", [doc("a", "broken"), doc("b")])
    assert plan.rejected == {"a": ["too short"]}
    assert plan.delete == ()
    assert store.items[("alfa", "a")].text == TEXT


def test_an_empty_batch_does_not_empty_the_index():
    store = filled(batch(4))
    with pytest.raises(UnsafeSync, match="4 of 4"):
        sync(store, "alfa", [])
    assert len(store.ids("alfa")) == 4


def test_the_deletion_limit_is_inclusive_and_can_be_raised():
    store = filled(batch(10))
    assert len(plan_sync(store, "alfa", batch(7)).delete) == 3
    with pytest.raises(UnsafeSync, match="4 of 10"):
        plan_sync(store, "alfa", batch(6))
    assert len(plan_sync(store, "alfa", [], max_delete_ratio=1.0).delete) == 10


def test_the_same_id_twice_is_refused_because_the_winner_is_unknown():
    with pytest.raises(UnsafeSync, match="twice.*'a'"):
        plan_sync(Store(), "alfa", [doc("a"), doc("a", TEXT + " Other.")])


# ---------- tenants ----------

def test_a_document_of_another_tenant_stops_the_whole_batch():
    store = Store()
    with pytest.raises(UnsafeSync, match="'beta'"):
        sync(store, "alfa", [doc("a"), doc("b", tenant="beta")])
    assert store.items == {}


def test_a_sync_never_touches_another_tenant():
    store = filled([doc("a"), doc("b")])
    sync(store, "beta", [doc("a", TEXT + " Beta's own.", tenant="beta")])
    sync(store, "beta", [], max_delete_ratio=1.0)
    assert store.ids("alfa") == {"a", "b"} and store.ids("beta") == set()
