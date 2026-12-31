"""Tests for CTkDataStore: records, permanent IDs, live filter + sort, checkmarks, and events."""

from pathlib import Path

import pytest

import ctkforge
from ctkforge.data_store import CTkDataStore, StoreChangeEvent, default_1d_image_sort_key


def test_empty_store_with_headers_is_tabular() -> None:
    """Passing headers to an empty or None-records store treats it as 2D automatically."""
    store_none = CTkDataStore(headers=["Photo", "Category"])
    store_empty = CTkDataStore([], headers=["Photo", "Category"])
    store_1d = CTkDataStore([])

    assert not hasattr(ctkforge, "CTkDataStore")
    assert "CTkDataStore" not in ctkforge.__all__
    assert store_none.is_tabular is True
    assert store_empty.is_tabular is True
    assert store_1d.is_tabular is False
    assert store_none.headers == ["Photo", "Category"]


def test_independent_live_filter_and_sort() -> None:
    """Filter and sort work as independent layers without losing records or baseline order."""
    rows = [
        ["c.jpg", "Lake", 30],
        ["a.jpg", "Coast", 10],
        ["d.jpg", "Lake", 5],
        ["b.jpg", "Coast", 40],
    ]
    store = CTkDataStore(rows, headers=["Photo", "Category", "Size"], sort_key={"Size": "int"})

    # Sort first, then filter: un-filtering slots items back into their sorted positions
    store.sort_by("Size", ascending=True)
    assert [r[0] for r in store.get_visible()] == ["d.jpg", "a.jpg", "c.jpg", "b.jpg"]

    store.set_filter(lambda r: r[1] == "Lake")
    assert [r[0] for r in store.get_visible()] == ["d.jpg", "c.jpg"]
    assert store.visible_count == 2
    assert store.total_count == 4

    # Clearing sort while filtered restores original baseline order for surviving rows
    store.clear_sort()
    assert [r[0] for r in store.get_visible()] == ["c.jpg", "d.jpg"]

    # Re-sorting and then clearing filter restores every record in sorted order
    store.sort_by("Size", ascending=False)
    store.clear_filter()
    assert [r[0] for r in store.get_visible()] == ["b.jpg", "c.jpg", "a.jpg", "d.jpg"]


def test_commit_sort_preserves_hidden_records_in_sorted_order() -> None:
    """commit_sort() sorts ALL stored records including hidden ones and keeps the filter active."""
    rows = [
        ["c.jpg", "Lake", 30],
        ["a.jpg", "Coast", 10],
        ["d.jpg", "Lake", 5],
        ["b.jpg", "Coast", 40],
    ]
    store = CTkDataStore(rows, headers=["Photo", "Category", "Size"], sort_key={"Size": "int"})
    store.set_filter(lambda r: r[1] == "Lake")
    store.sort_by("Size", ascending=True)

    store.commit_sort()

    assert store.get_sort_state() == (None, True)
    assert [r[0] for r in store.get_visible()] == ["d.jpg", "c.jpg"]
    assert [r[0] for r in store.get_all()] == ["d.jpg", "a.jpg", "c.jpg", "b.jpg"]

    # Clearing filter now reveals the committed sorted baseline order
    store.clear_filter()
    assert [r[0] for r in store.get_visible()] == ["d.jpg", "a.jpg", "c.jpg", "b.jpg"]


def test_checked_only_combines_with_custom_filter() -> None:
    """checked_only works alone and combines cleanly with a custom filter predicate."""
    rows = [
        ["a.jpg", 500],
        ["b.jpg", 1500],
        ["c.jpg", 2000],
        ["d.jpg", 300],
    ]
    store = CTkDataStore(rows, headers=["Photo", "SizeKB"])
    store.set_checked(0, True)  # 500 KB, checked
    store.set_checked(1, True)  # 1500 KB, checked

    store.set_checked_only(True)
    assert [r[0] for r in store.get_visible()] == ["a.jpg", "b.jpg"]

    store.set_filter(lambda r: r[1] > 1000)
    assert [r[0] for r in store.get_visible()] == ["b.jpg"]

    # Unchecking b.jpg while checked_only is active hides it immediately
    store.set_checked(0, False)
    assert store.get_visible() == []
    assert store.total_count == 4

    # Checking hidden record ID 1 brings it back immediately
    store.set_id_checked(1, True)
    assert [r[0] for r in store.get_visible()] == ["b.jpg"]

    # clear_filter clears BOTH custom predicate and checked_only
    store.clear_filter()
    assert store.get_checked_only() is False
    assert store.get_filter() is None
    assert store.visible_count == 4


def test_hidden_lookup_delete_and_checkmark_scopes() -> None:
    """Hidden records return None for display index, stay readable by ID, and survive sort/filter clear."""
    rows = [
        ["a.jpg", "Keep"],
        ["b.jpg", "Hide"],
        ["c.jpg", "Keep"],
    ]
    store = CTkDataStore(rows, headers=["Photo", "Tag"])
    store.set_checked(0, True)
    store.set_checked(1, True)

    store.set_filter(lambda r: r[1] == "Keep")
    assert store.get_display_index(0) == 0
    assert store.get_display_index(1) is None
    assert store.get_display_index(2) == 1
    assert store.get_record_by_id(1) == ["b.jpg", "Hide"]

    assert store.get_checked_ids() == [0, 1]
    assert store.get_checked_ids(visible_only=True) == [0]

    # clear_checked(visible_only=True) keeps hidden tick on ID 1
    store.clear_checked(visible_only=True)
    assert store.get_checked_ids() == [1]

    # Default clear_checked() wipes hidden ticks too
    store.set_checked(0, True)
    store.clear_checked()
    assert store.get_checked_ids() == []

    # Deleting a visible record removes it forever; clearing filter never resurrects it
    store.delete_by_display_indexes(0)
    with pytest.raises(IndexError):
        store.get_display_index(0)
    store.clear_filter()
    assert [r[0] for r in store.get_visible()] == ["b.jpg", "c.jpg"]


def test_insert_and_update_under_live_filter() -> None:
    """Inserting or editing records re-evaluates the active filter immediately."""
    rows = [
        ["a.jpg", 10],
        ["b.jpg", 30],
    ]
    store = CTkDataStore(rows, headers=["Photo", "Score"], sort_key={"Score": "int"})
    store.set_filter(lambda r: r[1] >= 10)
    store.sort_by("Score", ascending=True)

    # Inserting a record that fails the filter stores it hidden and returns (None, rid)
    disp, hidden_id = store.insert(None, ["z.jpg", 2])
    assert disp is None
    assert store.get_record_by_id(hidden_id) == ["z.jpg", 2]
    assert store.total_count == 3
    assert store.visible_count == 2

    # Positional insert commits active sort across all stored records first
    pos, new_id = store.insert(1, ["mid.jpg", 20])
    assert store.get_sort_state() == (None, True)
    assert pos == 1
    assert store.get_record_id(1) == new_id
    assert [r[0] for r in store.get_all()] == ["z.jpg", "a.jpg", "mid.jpg", "b.jpg"]

    # Editing a cell so the row fails the filter hides it immediately
    store.update_cell(1, 1, 1)
    assert store.get_display_index(new_id) is None
    assert store.visible_count == 2


def test_default_1d_sort_keeps_blanks_at_end() -> None:
    """Built-in 1D gallery sorting keeps blank slots at the end for both A-Z and Z-A."""
    items = [Path("b.jpg"), None, (Path("a.jpg"), "Alpha"), ""]
    store = CTkDataStore(items)

    store.sort_by(default_1d_image_sort_key, ascending=True)
    vis_asc = store.get_visible()
    assert vis_asc[0] == (Path("a.jpg"), "Alpha")
    assert vis_asc[1] == Path("b.jpg")
    assert vis_asc[2:] == [None, ""]

    store.sort_by(default_1d_image_sort_key, ascending=False)
    vis_desc = store.get_visible()
    assert vis_desc[0] == Path("b.jpg")
    assert vis_desc[1] == (Path("a.jpg"), "Alpha")
    assert vis_desc[2:] == [None, ""]


def test_subscriptions_and_unsubscribe() -> None:
    """Subscribers receive structured events until unsubscribed."""
    events: list[StoreChangeEvent] = []
    store = CTkDataStore([["a.jpg", 1], ["b.jpg", 2]], headers=["Photo", "N"], on_change=events.append)

    store.set_checked(0, True, source="ui")
    assert events[-1].kind == "check"
    assert events[-1].source == "ui"

    store.sort_by("N", ascending=False)
    assert events[-1].kind == "sort"
    assert events[-1].old_view_ids == (0, 1)
    assert events[-1].new_view_ids == (1, 0)

    store.unsubscribe(events.append)
    count = len(events)
    store.clear_sort()
    assert len(events) == count
