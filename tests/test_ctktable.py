"""Comprehensive automated test suite for CTkTable."""

from __future__ import annotations

import threading
import time
import tkinter as tk
from contextlib import suppress
from pathlib import Path
from typing import Any

import customtkinter as ctk
import pytest
from PIL import Image

import ctkforge.thumbnail_cache as tc
from ctkforge.geometry import scale
from ctkforge.image_controls import get_image_action_rects
from ctkforge.table import CTkTable
from ctkforge.table.constants import DEFAULT_IMAGE_COLUMN_WIDTH, MIN_COLUMN_WIDTH
from ctkforge.thumbnail_cache import (
    ThumbnailCache,
    extract_image_sort_key,
    parse_image_cell,
    resolve_image_label,
)


def _wait_for_cache(root: ctk.CTk, cache: ThumbnailCache, timeout: float = 5.0) -> None:
    """Pump the Tk event loop until all queued background thumbnails finish."""
    deadline = time.monotonic() + timeout
    while cache.has_pending:
        root.update()
        if time.monotonic() >= deadline:
            raise AssertionError("Timed out waiting for background thumbnails to load")
        time.sleep(0.005)
    root.update()


def _get_thumbnail_async(
    root: ctk.CTk,
    cache: ThumbnailCache,
    path: Path | str,
    box_w: int,
    box_h: int,
) -> Any:
    """Request a thumbnail through the non-blocking cache and wait for it to finish."""
    photo = cache.get_thumbnail(path, box_w, box_h)
    if photo is None:
        _wait_for_cache(root, cache)
        photo = cache.get_thumbnail(path, box_w, box_h)
    return photo

DEMO_HEADERS: list[str] = ["ID", "Name", "Department", "Salary (£)", "Status"]
DEMO_SORT_KEY: dict[int | str, str] = {0: "int", 3: "int"}
DEMO_DATA: list[list[Any]] = [
    [101, "Alice Morgan", "Engineering", 125000, "Active"],
    [102, "Bob Vance", "Sales", 82000, "Active"],
    [103, "Charlie Day", "Logistics", 45000, "On Leave"],
    [104, "Dana Scully", "Research", 110000, "Active"],
    [105, "Edward Nygma", "Security", 95000, "Active"],
    [106, "Fiona Gallagher", "Operations", 67000, "Inactive"],
    [107, "George Costanza", "Management", 55000, "Probation"],
    [108, "Harriet Tubman", "Legal", 140000, "Active"],
]


def run_table_test_suite(table: CTkTable, root: ctk.CTk) -> None:
    """Execute all 24 automated tests on a table instance."""

    def step() -> None:
        root.update()

    def clean_slate_reset() -> None:
        """Reset table data, selection, sorting, configuration, and column widths to clean baseline."""
        table._cancel_edit()
        table.clear_selection()
        table.clear_sort()
        table.configure(
            values=[list(r) for r in DEMO_DATA],
            selection_target="row",
            selection_mode="multiple",
            row_height=28,
            column_widths=None,
        )
        table.scroll_to(row=0, col=0)
        root.update()

    # Clean-slate reset before test run begins
    clean_slate_reset()

    # 1. Initial State & Dimensions
    step()
    assert table.get_cell(0, 1) == "Alice Morgan", "Initial row 0 cell 1 mismatch"
    assert table.get_sort_state() == (None, True), "Initial sort state should be None"
    print("[1/25] Initial State & Dimensions: PASSED", flush=True)

    # 2. Sort by Salary Ascending (column 3)
    table.sort_by(3, ascending=True)
    step()
    assert table.get_cell(0, 1) == "Charlie Day", "Lowest salary Charlie Day should be row 0"
    assert table.get_cell(7, 1) == "Harriet Tubman", "Highest salary Harriet should be row 7"
    assert table.get_sort_state() == (3, True), "Sort state should be (3, True)"
    print("[2/25] Sort by Salary Ascending: PASSED", flush=True)

    # 3. Sort by Salary Descending (column 3)
    table.sort_by(3, ascending=False)
    step()
    assert table.get_cell(0, 1) == "Harriet Tubman", "Highest salary Harriet should be row 0"
    assert table.get_sort_state() == (3, False), "Sort state should be (3, False)"
    print("[3/25] Sort by Salary Descending: PASSED", flush=True)

    # 4. Clear Sort (Restore initial insertion order)
    table.clear_sort()
    step()
    assert table.get_cell(0, 1) == "Alice Morgan", "Alice should return to row 0"
    assert table.get_sort_state() == (None, True), "Sort state should be cleared"
    print("[4/25] Clear Sort (Restore insertion order): PASSED", flush=True)

    # 5. Row Selection
    table.clear_selection()
    table.select_row(1)
    step()
    assert table.get_selected_rows() == [1], "Row 1 should be selected"
    table.clear_selection()
    step()
    assert table.get_selected_rows() == [], "Selection should be empty"
    print("[5/25] Row Selection: PASSED", flush=True)

    # 6. Range Selection (Rows 1 to 3)
    table._selection_manager.apply_click(1, 0)
    table._selection_manager.apply_click(3, 0, is_shift=True)
    table._redraw()
    step()
    assert set(table.get_selected_rows()) == {1, 2, 3}, "Rows 1-3 should be selected"
    table.clear_selection()
    step()
    print("[6/25] Range Selection: PASSED", flush=True)

    # 7. Select All and Deselect
    table.select_all()
    step()
    assert len(table.get_selected_rows()) == 8, "All 8 rows should be selected"
    table.clear_selection()
    step()
    assert table.get_selected_rows() == [], "Selection should be empty after clear"
    print("[7/25] Select All and Deselect: PASSED", flush=True)

    # 8. In-Place Cell Editing and Commit
    table._start_editing(2, 2)
    assert table.is_editing and table._editor._entry is not None, "Editor failed to spawn on cell (2, 2)"
    step()
    table._editor._entry.delete(0, "end")
    table._editor._entry.insert(0, "Operations")
    step()
    table._commit_edit()
    assert table.get_cell(2, 2) == "Operations", "Cell (2, 2) should update to 'Operations'"
    table.update_cell(2, 2, "Logistics")
    step()
    print("[8/25] In-Place Cell Editing and Commit: PASSED", flush=True)

    # 9. In-Place Cell Editing Cancellation (Escape)
    table._start_editing(0, 1)
    assert table.is_editing and table._editor._entry is not None, "Editor failed to spawn on cell (0, 1)"
    step()
    table._editor._entry.delete(0, "end")
    table._editor._entry.insert(0, "Temporary Draft")
    step()
    table._cancel_edit()
    assert table.get_cell(0, 1) == "Alice Morgan", "Cell (0, 1) should remain unchanged"
    step()
    print("[9/25] In-Place Cell Editing Cancellation: PASSED", flush=True)

    # 10. Locked / Non-Editable Column and Replace Semantics
    # Baseline is True, column 0 locked:
    table.configure(editable={"default": True, 0: False})
    table._start_editing(0, 0)
    assert not table.is_editing, "Editing column 0 should be blocked"
    table._start_editing(0, 1)
    assert table.is_editing, "Editing column 1 should be allowed"
    table._cancel_edit()

    # Later reconfigure without 'default': scoped dicts replace rules (baseline resets to False)
    table.configure(editable={1: True})
    table._start_editing(0, 1)
    assert table.is_editing, "Editing column 1 should be allowed by explicit rule"
    table._cancel_edit()
    table._start_editing(0, 2)
    assert not table.is_editing, "Editing column 2 should reset to False when 'default' is omitted"

    table.configure(editable=True)

    # Header sortable dict and replace semantics:
    # Baseline is True, column 0 not sortable:
    table.configure(header_sortable={0: False})
    assert not table._header_controller.is_column_sortable(0), "Column 0 should not be sortable"
    assert table._header_controller.is_column_sortable(1), "Column 1 should be sortable under True default"

    # Reconfigure without 'default': previous overrides are replaced (col 0 resets to True)
    table.configure(header_sortable={2: False})
    assert not table._header_controller.is_column_sortable(2), "Column 2 should not be sortable"
    assert table._header_controller.is_column_sortable(0), "Column 0 should reset to True after dict replace"
    assert table._header_controller.is_column_sortable(1), "Column 1 should be sortable"

    table.configure(header_sortable=True)

    # Verify cget("on_cell_edit") tracks configure(on_cell_edit=...) updates
    def _dummy_edit(_r: int, _c: int, _old: Any, _new: Any) -> None:
        return None

    table.configure(on_cell_edit=_dummy_edit)
    assert table.cget("on_cell_edit") is _dummy_edit
    table.configure(on_cell_edit=None)
    assert table.cget("on_cell_edit") is None

    # Verify column_types dict replaces previous overrides
    table.configure(column_types={0: "image"})
    assert table._is_image_column(0)
    table.configure(column_types={1: "image"})
    assert not table._is_image_column(0)
    assert table._is_image_column(1)
    table.configure(column_types="text")

    # Verify sort_key="iso_date" compares ISO strings
    date_table = CTkTable(
        root,
        headers=["Date"],
        values=[["2026-10-23"], ["2025-12-01"], ["2026-03-15"]],
        sort_key={"Date": "iso_date"},
    )
    date_table.sort_by(0, ascending=True)
    assert [r[0] for r in date_table.get()] == ["2025-12-01", "2026-03-15", "2026-10-23"]
    date_table.destroy()
    step()
    print("[10/25] Locked / Non-Editable Column and Header Sortable Rules: PASSED", flush=True)

    # 11. Selection Modes (Cell vs Row)
    table.configure(selection_target="cell")
    table.select_cell(0, 1)
    step()
    assert table.get_selected_cells() == [(0, 1)], "Cell (0, 1) should be selected"
    table.clear_selection()
    table.configure(selection_target="row")
    step()
    print("[11/25] Selection Modes (Cell vs Row): PASSED", flush=True)

    # 12. Dirty Numeric Sorting
    table.configure(
        values=[
            [1, "Item A", "Dept", "$50", "Active"],
            [2, "Item B", "Dept", "12-34-56", "Active"],
            [3, "Item C", "Dept", "10", "Active"],
        ]
    )
    table.sort_by(3, ascending=True)
    step()
    assert table.get_sort_state() == (3, True), "Dirty numeric sort should succeed"
    table.configure(values=[list(r) for r in DEMO_DATA])
    table.clear_sort()
    step()
    print("[12/25] Dirty Numeric Sorting: PASSED", flush=True)

    # 13. Insert Row with Active Sort
    table.sort_by(3, ascending=True)
    table.insert_row(values=[109, "Zack Morris", "Support", 30000, "Active"])
    step()
    assert table.get_cell(0, 1) == "Zack Morris", "Lowest salary Zack should sort to row 0"
    print("[13/25] Insert Row with Active Sort: PASSED", flush=True)

    # 14. Delete Row
    table.delete_rows(0)
    step()
    assert table.get_cell(0, 1) == "Charlie Day", "Charlie Day should return to row 0"
    table.clear_sort()
    step()
    print("[14/25] Delete Row: PASSED", flush=True)

    # 15. Auto-Fit Column & Dynamic Style Configuration
    assert table._get_displayed_header(1) == table.get_header(1), "Unsorted header should match base title"
    table.sort_by(1, ascending=True)
    assert "▲" in table._get_displayed_header(1), "Sorted header should display up arrow"
    table.sort_by(1, ascending=False)
    assert "▼" in table._get_displayed_header(1), "Descending header should display down arrow"
    table.clear_sort()

    table.auto_fit_column(1)
    step()
    assert table._layout_mgr.column_widths is not None, "Column widths should be computed"
    table.configure(column_widths=None)
    step()
    table.configure(row_height=34)
    step()
    assert table.cget("row_height") == 34, "Row height should update to 34"
    table.configure(row_height=28)
    step()
    print("[15/25] Auto-Fit Column & Style Configuration: PASSED", flush=True)

    # 16. Scrolling and Viewport Clamping
    table.configure(values=[[100 + i, f"Employee {i}", "Dept", 50000 + i * 1000, "Active"] for i in range(40)])
    root.update()
    table.scroll_to(row=35)
    step()
    assert table._scroll_controller.scroll_y > 0.0, "Viewport should scroll down to row 35"
    table.scroll_to(row=0)
    step()
    assert table._scroll_controller.scroll_y == 0.0, "Viewport should scroll back to top"
    print("[16/25] Scrolling and Viewport Clamping: PASSED", flush=True)

    # 17. Row ID & Display Resolution and Freeze Sort
    clean_slate_reset()
    table.sort_by(3, ascending=True)
    step()
    assert table.get_row_id(0) == 2, "Lowest salary should map to row_id 2"
    assert table.get_display_row(2) == 0, "Row ID 2 should map to display row 0"
    assert table.get_row_id([0, 1]) == [2, 6], "List of display indexes should translate to row_ids"
    assert table.get_display_row([2, 6]) == [0, 1], "List of row_ids should translate to display indexes"
    assert table.get_row_by_id(2)[1] == "Charlie Day", "get_row_by_id should return row data"

    # Test commit_sort
    table.commit_sort()
    step()
    assert table.get_sort_state() == (None, True), "commit_sort should clear active sort state"
    assert table.get_row_id(0) == 2, "Lowest salary should STILL map to row_id 2 after commit_sort"
    assert table.get_display_row(2) == 0, "Row ID 2 should STILL map to display row 0 after commit_sort"

    # Verify inserted row receives unique row_id
    new_disp = table.insert_row(values=[777, "New Employee", "Tech", 80000, "Active"])
    new_id = table.get_row_id(new_disp)
    assert new_id >= 8, "New row should receive a unique auto-incremented row_id"
    assert table.get_row_by_id(new_id)[1] == "New Employee", "get_row_by_id should retrieve inserted row"
    table.delete_rows(new_disp)
    print("[17/25] Row ID & Display Resolution: PASSED", flush=True)

    # 18. Atomic Row Update
    table.update_row(0, [999, "Alice Updated", "Engineering", 130000, "Active"], notify=False)
    step()
    row_0 = table.get_row(0)
    assert row_0[0] == 999 and row_0[1] == "Alice Updated", "Row 0 should update atomically"
    table.sort_by(3, ascending=True)
    step()
    disp_lowest = 0
    id_target = table.get_row_id(disp_lowest)
    table.update_row(disp_lowest, [103, "Charlie Day", "Logistics", 200000, "Promoted"], notify=False)
    step()
    assert table.get_row_id(0) != id_target, "Re-sort should move promoted record"
    print("[18/25] Atomic Row Update: PASSED", flush=True)

    # 19. Batched Auto-Fit Columns
    table.auto_fit_columns()
    step()
    assert isinstance(table._layout_mgr.column_widths, dict), "Column widths should be populated as a dict"
    print("[19/25] Batched Auto-Fit Columns: PASSED", flush=True)

    # 20. Cell Alignment, Header Alignments, and Sort Key (Dict with default key)
    table.configure(
        cell_alignment={"default": "left", 0: "center", 3: "right"},
        header_alignment="center",
        sort_key={"default": "str", 0: "int", 3: "int"},
    )
    step()
    assert table.cget("cell_alignment") == {"default": "left", 0: "center", 3: "right"}
    assert table.cget("header_alignment") == "center"
    assert table.cget("sort_key") == {"default": "str", 0: "int", 3: "int"}

    # Custom callable sort key replaces previous dict rules
    table.configure(sort_key={1: lambda s: len(str(s))})
    assert 0 not in table.cget("sort_key")
    assert 3 not in table.cget("sort_key")
    table.sort_by(1, ascending=True)
    step()
    assert len(table.get_cell(0, 1)) <= len(table.get_cell(7, 1))
    table.configure(sort_key=None)
    assert table.cget("sort_key") == {"default": "str"}
    table.configure(sort_key={"default": "str", 0: "int", 3: "int"})
    table.clear_sort()

    col_norm = table._style.get_column_alignments()
    assert col_norm[0] == "center"
    assert col_norm[1] == "left"
    assert col_norm[3] == "right"
    h_norm = table._style.get_header_alignments()
    assert h_norm[0] == "center"
    assert h_norm[3] == "center"
    print("[20/25] Cell Alignment and Header Alignments: PASSED", flush=True)

    # 21. Unified Text Colors (with 'default' key and override)
    table.configure(
        text_color={"default": "#ffffff", 1: "#ff0000", 3: ("#112233", "#aabbcc")},
        header_text_color={"default": "#3b8ed0", 0: "#00ff00"},
    )
    step()
    assert table.cget("text_color") == {"default": "#ffffff", 1: "#ff0000", 3: ("#112233", "#aabbcc")}
    assert table.cget("header_text_color") == {"default": "#3b8ed0", 0: "#00ff00"}
    assert table._style.colors["text"] == "#ffffff"
    assert table._style.colors["header_text"] == "#3b8ed0"
    assert table._style.column_text_colors[1] == "#ff0000"
    assert table._style.header_text_colors[0] == "#00ff00"
    print("[21/25] Column and Header Text Colors: PASSED", flush=True)

    # 22. Unified Fonts with Shortcuts and 'default' key
    table.configure(
        font={1: "bold", 2: "italic", 3: "bold italic"},
        header_font={0: "bold"},
    )
    step()
    assert 1 in table._style.column_fonts
    assert 1 in table._style.column_font_objs
    assert 0 in table._style.header_fonts
    assert 0 in table._style.header_font_objs
    print("[22/25] Column and Header Fonts with Shortcuts: PASSED", flush=True)

    # 23. Header Hover State & Interactive Pointer Dispatching
    table.configure(
        header_hover_color="#335577",
        header_sortable={"default": True, 3: False},
    )
    step()
    assert table.cget("header_hover_color") == "#335577"

    class MockEvent:
        def __init__(self, x: int, y: int = 10) -> None:
            self.x = x
            self.y = y

    cw = table._table_canvas.winfo_width()
    _, offsets = table._layout_mgr.calculate_geometry(cw)

    # Sortable column 1 hover sets hover highlight and hand cursor
    col1_mid_x = (offsets[1] + offsets[2]) // 2
    table._header_controller.on_motion(MockEvent(col1_mid_x))
    assert table._header_controller.hovered_col == 1
    assert table._header_controller.current_cursor == "hand2"

    # Button release over header preserves hover and hand cursor
    table._header_controller.on_release(MockEvent(col1_mid_x))
    assert table._header_controller.hovered_col == 1
    assert table._header_controller.current_cursor == "hand2"

    # Rapid sequential clicks on header body toggle sorting through Double-Button-1 delegation
    table.clear_sort()
    table._header_controller.on_click(MockEvent(col1_mid_x))
    table._header_controller.on_release(MockEvent(col1_mid_x))
    assert table.get_sort_state() == (1, True)

    # Rapid second click arriving as Double-Button-1 toggles sort to descending
    table._header_controller.on_double_click(MockEvent(col1_mid_x))
    table._header_controller.on_release(MockEvent(col1_mid_x))
    assert table.get_sort_state() == (1, False)

    # Rapid third click arriving as Triple-Button-1 clears sort
    table._header_controller.on_double_click(MockEvent(col1_mid_x))
    table._header_controller.on_release(MockEvent(col1_mid_x))
    assert table.get_sort_state() == (None, True)

    # Unsortable column 3 hover does not highlight and keeps default arrow cursor
    col3_mid_x = (offsets[3] + offsets[4]) // 2
    table._header_controller.on_motion(MockEvent(col3_mid_x))
    assert table._header_controller.hovered_col is None
    assert table._header_controller.current_cursor == ""

    # Mouse leave resets hover highlight and restores cursor
    table._header_controller.on_leave(MockEvent(0))
    assert table._header_controller.hovered_col is None
    assert table._header_controller.current_cursor == ""
    print("[23/25] Header Hover & Interactive Pointer Dispatching: PASSED", flush=True)

    # 24. Divider Double-Click Auto-Fit & Resizing Drag Immunity
    div1_x = offsets[1]
    table._header_controller.on_motion(MockEvent(div1_x))
    assert table._header_controller.current_cursor == "sb_h_double_arrow"

    # Pressing down divider arms drag resizing
    table._header_controller.on_click(MockEvent(div1_x))
    assert table._header_controller.column_resizer.is_resizing

    # Double click auto-fits and immediately disarms drag resizing
    table._header_controller.on_double_click(MockEvent(div1_x))
    assert not table._header_controller.column_resizer.is_resizing
    w_autofit = table._layout_mgr.column_widths[0]

    # Subsequent motion jitter while lifting mouse button must be ignored
    table._header_controller.on_drag(MockEvent(div1_x + 5))
    assert table._layout_mgr.column_widths[0] == w_autofit
    table._header_controller.on_release(MockEvent(div1_x + 5))

    # Coordinate fallback when divider hover was momentarily cleared
    table._header_controller.column_resizer.clear_hover()
    table._header_controller.on_double_click(MockEvent(div1_x + 3))
    assert table._layout_mgr.column_widths[0] == w_autofit
    print("[24/25] Divider Double-Click Auto-Fit & Drag Immunity: PASSED", flush=True)

    # 25. In-Place Editor Custom Font & Justify Pass-Through
    table._start_editing(0, 3)
    step()
    assert table._editor.is_editing
    assert table._editor._entry is not None
    assert table._editor._entry.cget("justify") == "right"
    table._cancel_edit()
    step()
    assert not table._editor.is_editing
    print("[25/25] Cell Editor Styling Integration: PASSED", flush=True)

    # Baseline State Restoration (Identical Clean-Slate Reset)
    clean_slate_reset()


def run_headless_tests() -> None:
    """Run comprehensive automated assertions in headless mode."""
    print("Running automated sanity tests (headless)...")
    root = ctk.CTk()
    root.geometry("800x600+9999+9999")
    root.deiconify()
    root.update()

    table = CTkTable(
        root,
        headers=DEMO_HEADERS,
        values=[list(r) for r in DEMO_DATA],
        editable=True,
        sort_key=DEMO_SORT_KEY,
        selection_mode="multiple",
        selection_target="row",
    )
    table.pack(fill="both", expand=True)
    root.update()

    run_table_test_suite(table, root)
    root.destroy()
    print("All automated checks (25/25) passed successfully!")


def test_ctktable() -> None:
    """Entry point for automated pytest test runner discovery."""
    run_headless_tests()


def test_theme_color_pair_not_unpacked_as_columns() -> None:
    """Verify that 2-element theme color lists are not unpacked as per-column colors."""
    ctk.set_appearance_mode("Dark")
    root = ctk.CTk()
    root.geometry("400x300+9999+9999")
    table = CTkTable(root, headers=["ID", "Name"], values=[[1, "Alice"]])
    table.pack()
    root.update()

    assert table._style.column_text_colors == {}
    assert table._style.header_text_colors == {}

    header_fills = [
        table._header_canvas.itemcget(item, "fill")
        for item in table._header_canvas.find_all()
        if table._header_canvas.type(item) == "text"
    ]
    assert header_fills == ["#DCE4EE", "#DCE4EE"]

    body_fills = [
        table._table_canvas.itemcget(item, "fill")
        for item in table._table_canvas.find_all()
        if table._table_canvas.type(item) == "text"
    ]
    assert body_fills == ["#DCE4EE", "#DCE4EE"]
    root.destroy()


def test_column_color_dict_styling() -> None:
    """Verify dictionary-based column color overrides with default declared first."""
    ctk.set_appearance_mode("Dark")
    root = ctk.CTk()
    root.geometry("400x300+9999+9999")
    table = CTkTable(
        root,
        headers=["ID", "Status"],
        values=[[101, "Active"]],
        text_color={"default": ("gray10", "#DCE4EE"), 1: "#2ecc71"},
        header_text_color={"default": ("gray10", "#DCE4EE"), 1: "#3a7ebf"},
    )
    table.pack()
    root.update()

    header_text_items = [
        (table._header_canvas.itemcget(i, "text"), table._header_canvas.itemcget(i, "fill"))
        for i in table._header_canvas.find_all()
        if table._header_canvas.type(i) == "text"
    ]
    assert ("ID", "#DCE4EE") in header_text_items
    assert ("Status", "#3a7ebf") in header_text_items

    body_text_items = [
        (table._table_canvas.itemcget(i, "text"), table._table_canvas.itemcget(i, "fill"))
        for i in table._table_canvas.find_all()
        if table._table_canvas.type(i) == "text"
    ]
    assert ("101", "#DCE4EE") in body_text_items
    assert ("Active", "#2ecc71") in body_text_items

    ctk.set_appearance_mode("Light")
    root.update()

    light_body_items = [
        (table._table_canvas.itemcget(i, "text"), table._table_canvas.itemcget(i, "fill"))
        for i in table._table_canvas.find_all()
        if table._table_canvas.type(i) == "text"
    ]
    assert ("101", "gray10") in light_body_items
    assert ("Active", "#2ecc71") in light_body_items

    root.destroy()
    ctk.set_appearance_mode("Dark")


def test_column_widths_flex_and_auto() -> None:
    """Verify column_widths flex and auto layout calculation and clamping."""
    root = ctk.CTk()
    root.geometry("600x400+9999+9999")
    table = CTkTable(
        root,
        headers=["Col 0", "Col 1", "Col 2"],
        values=[[1, 2, 3]],
    )
    table.pack(fill="both", expand=True)
    root.update()

    min_w = scale(table, MIN_COLUMN_WIDTH)

    # 1. Uniform int width: all columns fixed to 120px scaled
    table.configure(column_widths=120)
    col_w, _ = table._layout_mgr.calculate_geometry(600)
    assert col_w == [scale(table, 120), scale(table, 120), scale(table, 120)]

    # 2. Uniform auto: all columns evenly split available canvas width (600 / 3 = 200)
    table.configure(column_widths="fill")
    col_w, _ = table._layout_mgr.calculate_geometry(600)
    assert col_w == [200, 200, 200]

    # 3. None also defaults to uniform auto
    table.configure(column_widths=None)
    col_w, _ = table._layout_mgr.calculate_geometry(600)
    assert col_w == [200, 200, 200]

    # 4. Dict with "default": "fill", fixed col 0 (100) and fixed col 2 (150).
    # Col 1 is auto, taking the remaining slack: 600 - scale(100) - scale(150)
    table.configure(column_widths={"default": "fill", 0: 100, 2: 150})
    col_w, _ = table._layout_mgr.calculate_geometry(600)
    expected_w0 = scale(table, 100)
    expected_w2 = scale(table, 150)
    expected_w1 = 600 - expected_w0 - expected_w2
    assert col_w == [expected_w0, expected_w1, expected_w2]

    # 5. Dict where "default" is omitted: defaults to "fill"
    table.configure(column_widths={0: 100, 2: 150})
    col_w, _ = table._layout_mgr.calculate_geometry(600)
    assert col_w == [expected_w0, expected_w1, expected_w2]

    # 6. Multiple auto columns distribute slack equally
    # Col 0 is fixed (100). Remaining slack is 600 - expected_w0.
    # Col 1 and Col 2 split slack evenly.
    table.configure(column_widths={"default": "fill", 0: 100})
    col_w, _ = table._layout_mgr.calculate_geometry(600)
    slack = 600 - expected_w0
    assert col_w[0] == expected_w0
    assert col_w[1] + col_w[2] == slack
    assert abs(col_w[1] - col_w[2]) <= 1

    # 7. Fixed width below MIN_COLUMN_WIDTH (40px) clamps to min_col_w
    table.configure(column_widths={"default": "fill", 0: 15, 1: 180, 2: 170})
    col_w, _ = table._layout_mgr.calculate_geometry(600)
    assert col_w[0] == min_w
    assert col_w[1] == scale(table, 180)
    assert col_w[2] == scale(table, 170)

    # 8. Viewport narrower than fixed widths clamps auto columns to min_col_w
    table.configure(column_widths={"default": "fill", 0: 200, 2: 200})
    col_w, _ = table._layout_mgr.calculate_geometry(300)
    assert col_w[0] == scale(table, 200)
    assert col_w[1] == min_w
    assert col_w[2] == scale(table, 200)

    # 9. Resizing any column when "fill" is active freezes all columns (Behavior A: no squishing)
    table.configure(column_widths={"default": "fill"})
    root.update()
    canvas_w = table._layout_mgr._get_canvas_width()
    col_w_before, _ = table._layout_mgr.calculate_geometry(canvas_w)
    table._layout_mgr.set_column_width(0, scale(table, 400))
    col_w_after, _ = table._layout_mgr.calculate_geometry(canvas_w)
    assert col_w_after[0] == scale(table, 400)
    assert col_w_after[1] == col_w_before[1]
    assert col_w_after[2] == col_w_before[2]

    # 10. Expanding window retains fixed widths for all columns, including the last column
    col_w_expanded, _ = table._layout_mgr.calculate_geometry(canvas_w + 500)
    assert col_w_expanded[0] == scale(table, 400)
    assert col_w_expanded[1] == col_w_before[1]
    assert col_w_expanded[2] == col_w_before[2]

    root.destroy()


def test_show_headers_visibility() -> None:
    """Verify show_headers controls header grid visibility, preserves names, and enables blank headers."""

    class Event:
        def __init__(self, x: int = 0, y: int = 10) -> None:
            self.x = x
            self.y = y

    root = ctk.CTk()
    root.geometry("600x400+9999+9999")

    # 1. Default with headers: show_headers is True and canvas is mapped
    table1 = CTkTable(root, headers=["A", "B"], values=[[1, 2]])
    table1.pack(fill="both", expand=True)
    root.update()
    assert table1.cget("show_headers") is True
    assert table1._header_canvas.winfo_ismapped()

    # 2. Hide headers: show_headers is False, headers preserved, canvas un-gridded
    table1.configure(show_headers=False)
    root.update()
    assert table1.cget("show_headers") is False
    assert table1.cget("headers") == ["A", "B"]
    assert not table1._header_canvas.winfo_ismapped()

    # 3. Restore headers: show_headers is True, canvas re-gridded
    table1.configure(show_headers=True)
    root.update()
    assert table1.cget("show_headers") is True
    assert table1._header_canvas.winfo_ismapped()
    table1.destroy()

    # 4. Default without headers: show_headers is False and canvas un-gridded
    table2 = CTkTable(root, values=[[10, 20]])
    table2.pack(fill="both", expand=True)
    root.update()
    assert table2.cget("show_headers") is False
    assert not table2._header_canvas.winfo_ismapped()
    table2.destroy()

    # 5. Explicit show_headers=True with headers=None: blank clickable headers for sorting
    table3 = CTkTable(root, values=[[20, 2], [10, 1]], show_headers=True)
    table3.pack(fill="both", expand=True)
    root.update()
    assert table3.cget("show_headers") is True
    assert table3.cget("headers") is None
    assert table3._get_total_cols() == 2
    assert table3._header_canvas.winfo_ismapped()

    # Click col 0 header to sort ascending
    table3._header_controller.on_click(Event(x=20))
    root.update()
    assert table3.get_sort_state() == (0, True)
    assert table3.get_cell(0, 0) == 10

    # Click col 0 header again to sort descending
    table3._header_controller.on_click(Event(x=20))
    root.update()
    assert table3.get_sort_state() == (0, False)
    assert table3.get_cell(0, 0) == 20

    table3.destroy()
    root.destroy()


def test_dictionary_and_partial_headers() -> None:
    """Verify dictionary-based header creation, partial patching, get_header, and set_header."""
    root = ctk.CTk()
    root.geometry("600x400+9999+9999")

    # 1. Initialize with list
    table = CTkTable(root, headers=["ID", "Name", "Role"], values=[[1, "Alice", "Admin"]])
    table.pack()
    root.update()
    assert table.cget("headers") == ["ID", "Name", "Role"]
    assert table.get_header(1) == "Name"

    # 2. Update specific header via set_header
    table.set_header(1, "Full Name")
    root.update()
    assert table.cget("headers") == ["ID", "Full Name", "Role"]
    assert table.get_header(1) == "Full Name"
    assert table.get_header(0) == "ID"
    assert table.get_header(2) == "Role"

    # 3. Patch via configure dict
    table.configure(headers={2: "Job Title"})
    root.update()
    assert table.cget("headers") == ["ID", "Full Name", "Job Title"]

    # 4. Sparse dict initialization
    table2 = CTkTable(root, headers={0: "Code", 2: "Cost"}, values=[[101, "Widget", 19.99]])
    table2.pack()
    root.update()
    assert table2.cget("headers") == ["Code", "", "Cost"]
    assert table2.get_header(0) == "Code"
    assert table2.get_header(1) == ""
    assert table2.get_header(2) == "Cost"

    # 5. Dict with "default" key
    table3 = CTkTable(root, headers={"default": "Data", 0: "ID"}, values=[[1, 2, 3]])
    table3.pack()
    root.update()
    assert table3.cget("headers") == ["ID", "Data", "Data"]

    table.destroy()
    table2.destroy()
    table3.destroy()
    root.destroy()


def test_copy_selection_asymmetric_column_and_row_lengths() -> None:
    """Verify clipboard export hides surplus/hidden columns and pads short rows to visible columns."""
    root = ctk.CTk()
    root.geometry("500x350+9999+9999")

    # Table with 3 headers:
    # Row 0 has 5 values (2 surplus values outside headers: "Hidden1", "Hidden2")
    # Row 1 has 2 values (1 missing value for column 2)
    table = CTkTable(
        root,
        headers=["Col 0", "Col 1", "Col 2"],
        values=[
            [101, "Alice", "Active", "Hidden1", "Hidden2"],
            [102, "Bob"],
        ],
        copyable=True,
        selection_mode="multiple",
    )
    table.pack()
    root.update()

    # --- Scenario A: Surplus values (5 values in 3 visible columns) ---
    # 1. Row mode exports only visible columns, dropping trailing surplus fields
    table.select_row(0)
    assert table.copy_selection() == "101\tAlice\tActive"

    # 2. Cell mode exports only visible selected cells (3 values)
    table.configure(selection_target="cell")
    table.clear_selection(notify=False)
    table.select_cell(0, 0)
    table.select_cell(0, 1)
    table.select_cell(0, 2)
    assert table.copy_selection() == "101\tAlice\tActive"

    # --- Scenario B: Missing values (2 values in 3 visible columns) ---
    # 3. Row mode pads missing visible columns with empty string (matches cell mode and keeps TSV aligned)
    table.configure(selection_target="row")
    table.clear_selection(notify=False)
    table.select_row(1)
    assert table.copy_selection() == "102\tBob\t"

    # 4. Cell mode exports 3 slots, with missing column 2 as empty string
    table.configure(selection_target="cell")
    table.clear_selection(notify=False)
    table.select_cell(1, 0)
    table.select_cell(1, 1)
    table.select_cell(1, 2)
    assert table.copy_selection() == "102\tBob\t"

    # 5. Missing visible cells are not passed through formatters
    table.configure(selection_target="row", formatters={2: lambda v: f"[{v}]"})
    table.clear_selection(notify=False)
    table.select_row(0)
    table.select_row(1)
    assert table.copy_selection() == "101\tAlice\t[Active]\n102\tBob\t"

    # --- Scenario C: Hidden columns via show_columns ---
    table.configure(show_columns={"Col 1": False}, formatters=None)
    assert table.copy_selection() == "101\tActive\n102\t"

    # Cell mode and focused-cell fallback also ignore hidden columns
    table.configure(selection_target="cell")
    table.clear_selection(notify=False)
    table.select_cell(0, 0)
    table.select_cell(0, 1)  # hidden
    table.select_cell(0, 2)
    assert table.copy_selection() == "101\tActive"

    table.clear_selection(notify=False)
    table._selection_manager.focused_row = 0
    table._selection_manager.focused_col = 1  # hidden
    assert table.copy_selection() == ""

    # All columns hidden exports empty string
    table.configure(selection_target="row", show_columns=False)
    table.select_row(0)
    assert table.copy_selection() == ""

    table.destroy()
    root.destroy()


def test_cross_mode_selection_inspection() -> None:
    """Verify get_selected_rows() and get_selected_cells() work in both target modes."""
    root = ctk.CTk()
    root.geometry("600x400+9999+9999")

    table = CTkTable(
        root,
        headers=["ID", "Name", "Secret", "Status"],
        values=[
            [1, "Alice", "S1", "Active"],
            [2, "Bob", "S2", "Idle"],
            [3, "Cara", "S3", "Active"],
        ],
        show_columns={"Secret": False},
        selection_mode="multiple",
        selection_target="row",
    )
    table.pack()
    root.update()

    # Row mode: get_selected_cells() expands selected rows to visible columns only
    table.select_row(0)
    table.select_row(2)
    assert table.get_selected_rows() == [0, 2]
    assert table.get_selected_cells() == [
        (0, 0),
        (0, 1),
        (0, 3),
        (2, 0),
        (2, 1),
        (2, 3),
    ]

    # When all columns are hidden, selected rows remain reported while visible cells list is empty
    table.configure(show_columns=False)
    assert table.get_selected_rows() == [0, 2]
    assert table.get_selected_cells() == []

    # Cell mode: get_selected_rows() returns unique sorted row indexes from selected cells
    table.configure(show_columns={"Secret": False}, selection_target="cell")
    assert table.get_selected_rows() == []
    assert table.get_selected_cells() == []

    table.select_cell(2, 1)
    table.select_cell(0, 3)
    table.select_cell(2, 3)
    assert table.get_selected_cells() == [(0, 3), (2, 1), (2, 3)]
    assert table.get_selected_rows() == [0, 2]

    # on_select payload still matches the active selection_target
    payloads: list[object] = []
    table.configure(on_select=payloads.append)
    table.select_cell(1, 0)
    assert payloads[-1] == [(0, 3), (1, 0), (2, 1), (2, 3)]

    table.configure(selection_target="row")
    table.select_row(1)
    assert payloads[-1] == [1]

    # Empty selection returns [] in both modes
    table.clear_selection()
    assert table.get_selected_rows() == []
    assert table.get_selected_cells() == []

    table.destroy()
    root.destroy()


def test_show_columns_visibility_and_interaction() -> None:
    """Verify show_columns boolean and dictionary overrides, geometry, hit-testing, and dynamic toggling."""
    root = ctk.CTk()
    root.geometry("800x500+9999+9999")

    table = CTkTable(
        root,
        headers=["ID", "Name", "Department", "Salary", "Status"],
        values=[
            [101, "Alice", "Engineering", 120000, "Active"],
            [102, "Bob", "Sales", 80000, "Active"],
            [103, "Charlie", "Logistics", 45000, "On Leave"],
        ],
        show_columns={"default": True, "Department": False, 3: False},
    )
    table.pack(fill="both", expand=True)
    root.update()

    # 1. Active visible columns should only be [0, 1, 4] ("ID", "Name", "Status")
    assert table._layout_mgr.get_visible_columns() == [0, 1, 4]
    cw = table._table_canvas.winfo_width()
    col_w, col_offsets = table._layout_mgr.calculate_geometry(cw)
    assert len(col_w) == 3
    assert len(col_offsets) == 4

    # 2. Hit testing: clicking visible column index 2 maps to logical column 4 ("Status")
    x_pos = (col_offsets[2] + col_offsets[3]) // 2
    cell = table._get_cell_at(x_pos, 10)
    assert cell == (0, 4)

    # 3. Dynamic toggle via configure replaces rules ("Department" resets to True)
    table.configure(show_columns={"Name": False, "Salary": True})
    root.update()
    assert table._layout_mgr.get_visible_columns() == [0, 2, 3, 4]
    # Explicit full dict hides both Department (2) and Name (1)
    table.configure(show_columns={"Department": False, "Name": False, "Salary": True})
    root.update()
    assert table._layout_mgr.get_visible_columns() == [0, 3, 4]

    # 4. Hide all columns: show_columns=False
    table.configure(show_columns=False)
    root.update()
    assert table._layout_mgr.get_visible_columns() == []
    cw, co = table._layout_mgr.calculate_geometry(600)
    assert cw == []
    assert co == [0]

    # 5. Restore all columns: show_columns=True
    table.configure(show_columns=True)
    root.update()
    assert table._layout_mgr.get_visible_columns() == [0, 1, 2, 3, 4]

    table.destroy()
    root.destroy()


def test_named_header_keys_scoped_attributes() -> None:
    """Verify that all column-scoped attributes accept header title strings as dictionary keys."""
    root = ctk.CTk()
    root.geometry("800x500+9999+9999")

    table = CTkTable(
        root,
        headers=["ID", "Name", "Department", "Salary", "Status"],
        values=[
            [101, "Alice", "Engineering", 120000, "Active"],
            [102, "Bob", "Sales", 80000, "Active"],
        ],
        column_widths={"default": "fill", "ID": 70, "Salary": 140},
        editable={"default": False, "Name": True},
        header_sortable={"default": True, "Status": False},
        cell_alignment={"default": "left", "ID": "center", "Salary": "right"},
        text_color={"Salary": "#2ecc71"},
        font={"Name": "bold"},
        sort_key={"ID": "int", "Salary": "int"},
        header_alignment={"ID": "center", "Salary": "right"},
        header_text_color={"ID": "#ff0000"},
        header_font={"Status": "bold"},
        show_columns={"Department": False},
    )
    table.pack(fill="both", expand=True)
    root.update()

    # Verify column_widths resolved "ID" -> 0 (70) and "Salary" -> 3 (140)
    default_w, norm_w = table._style.normalize_scoped_dict(table.cget("column_widths"))
    assert default_w == "fill"
    assert norm_w[0] == 70
    assert norm_w[3] == 140

    # Verify editable resolved "Name" -> 1
    assert table._is_column_editable(0) is False
    assert table._is_column_editable(1) is True
    assert table._is_column_editable(3) is False

    # Verify header_sortable resolved "Status" -> 4
    assert table._header_controller.is_column_sortable(0) is True
    assert table._header_controller.is_column_sortable(4) is False

    # Verify cell_alignment resolved "ID" -> 0, "Salary" -> 3
    alignments = table._style.get_column_alignments()
    assert alignments[0] == "center"
    assert alignments[3] == "right"
    assert alignments[1] == "left"

    # Verify text_color resolved "Salary" -> 3
    text_colors = table._style.get_column_text_colors()
    assert text_colors[3] == "#2ecc71"

    # Verify sort_key resolved "ID" -> 0, "Salary" -> 3
    assert table._data_store._sort_key_cols[0] == "int"
    assert table._data_store._sort_key_cols[3] == "int"

    # Verify header_alignment resolved "ID" -> 0, "Salary" -> 3
    h_align = table._style.get_header_alignments()
    assert h_align[0] == "center"
    assert h_align[3] == "right"

    # Verify show_columns resolved "Department" -> 2
    assert table._layout_mgr.is_column_shown(2) is False
    assert table._layout_mgr.is_column_shown(0) is True
    assert table._layout_mgr.get_visible_columns() == [0, 1, 3, 4]

    table.destroy()
    root.destroy()


def test_keyboard_navigation_and_shortcuts() -> None:
    """Verify arrow, paging, Home/End, Space, Escape, and Ctrl+A keys move focus and change selection."""
    root = ctk.CTk()
    root.geometry("800x500+9999+9999")

    table = CTkTable(
        root,
        headers=["ID", "Name", "Department", "Salary"],
        values=[[i, f"Name {i}", "Dept", i * 1000] for i in range(100)],
        selection_mode="multiple",
        show_columns={"Department": False},
        selection_target="cell",
    )
    table.pack(fill="both", expand=True)
    root.update()
    table._table_canvas.focus_force()
    root.update()

    def press(key: str) -> None:
        table._table_canvas.event_generate(key)
        root.update()

    selection = table._selection_manager

    # With no prior focus, navigation starts from the first visible cell and moves one step per press
    press("<Down>")
    assert (selection.focused_row, selection.focused_col) == (1, 0)
    press("<Down>")
    press("<Right>")
    assert (selection.focused_row, selection.focused_col) == (2, 1)

    # Moving right from Name skips the hidden Department column and lands on Salary
    press("<Right>")
    assert selection.focused_col == 3

    # Moving past the last column or the first row stays put
    press("<Right>")
    assert selection.focused_col == 3
    press("<Home>")
    assert selection.focused_row == 0
    press("<Up>")
    assert selection.focused_row == 0

    # End jumps to the last row, and Page Up moves back by a screenful
    press("<End>")
    assert selection.focused_row == 99
    page_rows = table._scroll_controller.get_page_row_count()
    press("<Prior>")
    assert selection.focused_row == 99 - page_rows
    press("<Next>")
    assert selection.focused_row == 99

    # Navigation selects the focused cell, so Space toggles it off and then back on
    assert selection.selected_cells == {(99, 3)}
    press("<space>")
    assert not selection.selected_cells
    press("<space>")
    assert selection.selected_cells == {(99, 3)}

    # Escape clears the selection
    press("<Escape>")
    assert not selection.selected_cells

    # Ctrl+A selects all visible cells (hidden Department column 2 is skipped)
    press("<Control-a>")
    assert len(selection.selected_cells) == 100 * 3
    assert all(col != 2 for _, col in selection.selected_cells)

    table.destroy()
    root.destroy()


def test_divider_drag_resizes_column_left_of_divider() -> None:
    """Verify dragging a divider widens only the column on its left, even when columns are hidden."""
    root = ctk.CTk()
    root.geometry("900x500+9999+9999")

    table = CTkTable(
        root,
        headers=["ID", "Name", "Department", "Salary", "Status"],
        values=[[1, "Alice", "Engineering", 120000, "Active"]],
        show_columns={"Name": False},
    )
    table.pack(fill="both", expand=True)
    root.update()

    class MockEvent:
        def __init__(self, x: int) -> None:
            self.x = x
            self.y = 10

    header = table._header_controller
    visible_cols = table._layout_mgr.get_visible_columns()
    assert visible_cols == [0, 2, 3, 4]

    for divider in range(1, len(visible_cols) + 1):
        table.configure(column_widths={"default": 120})
        root.update()
        _, offsets = table._layout_mgr.calculate_geometry(table._table_canvas.winfo_width())
        divider_x = offsets[divider]

        header.on_motion(MockEvent(divider_x))
        header.on_click(MockEvent(divider_x))
        assert header.column_resizer.resizing_col == visible_cols[divider - 1]

        header.on_drag(MockEvent(divider_x + 60))
        header.on_release(MockEvent(divider_x + 60))

        widths = table.cget("column_widths")
        resized = {col for col in widths if col != "default"}
        assert resized == {visible_cols[divider - 1]}
        assert widths[visible_cols[divider - 1]] > 120

    table.destroy()
    root.destroy()


def test_scroll_wheel_scrollbars_and_clamping() -> None:
    """Verify mouse wheel, scrollbar commands, edge clamping, and scroll_to move the view correctly."""
    root = ctk.CTk()
    root.geometry("600x400+9999+9999")

    table = CTkTable(
        root,
        headers=["A", "B", "C", "D", "E", "F"],
        values=[[f"{r}-{c}" for c in range(6)] for r in range(200)],
        column_widths=300,
    )
    table.pack(fill="both", expand=True)
    root.update()

    class WheelEvent:
        def __init__(self, delta: int) -> None:
            self.delta = delta

    scroller = table._scroll_controller
    assert scroller.scroll_x == 0.0
    assert scroller.scroll_y == 0.0

    # Wheel down scrolls the body, and wheel up cannot go above the first row
    scroller._on_mousewheel_v(WheelEvent(-120))
    assert scroller.scroll_y > 0.0
    scroller._on_mousewheel_v(WheelEvent(120 * 50))
    assert scroller.scroll_y == 0.0

    # Shift+wheel scrolls sideways and cannot go past the left edge
    scroller._on_mousewheel_h(WheelEvent(-120))
    assert scroller.scroll_x > 0.0
    scroller._on_mousewheel_h(WheelEvent(120 * 50))
    assert scroller.scroll_x == 0.0

    # Dragging the vertical scrollbar to the very end stops at the furthest scroll position
    scroller.on_v_scrollbar_command("moveto", "1.0")
    assert scroller.scroll_y == scroller._get_max_scroll_y() > 0.0
    scroller.on_v_scrollbar_command("scroll", "-1", "pages")
    assert 0.0 < scroller.scroll_y < scroller._get_max_scroll_y()

    # Dragging the horizontal scrollbar to the very end stops at the furthest scroll position
    scroller.on_h_scrollbar_command("moveto", "1.0")
    assert scroller.scroll_x == scroller._get_max_scroll_x() > 0.0

    # Deleting rows near the end pulls the view back so no blank space shows below the last row
    table.delete_rows(list(range(100, 200)))
    root.update()
    assert scroller.scroll_y == scroller._get_max_scroll_y()

    # Shrinking row_height while scrolled to the bottom clamps scroll_y and keeps the last row visible
    table.configure(row_height=130)
    root.update()
    scroller.on_v_scrollbar_command("moveto", "1.0")
    tall_scroll_y = scroller.scroll_y
    assert tall_scroll_y == scroller._get_max_scroll_y() > 0.0
    table.configure(row_height=28)
    root.update()
    assert scroller.scroll_y == scroller._get_max_scroll_y() < tall_scroll_y
    canvas = table._table_canvas
    visible_texts = {canvas.itemcget(item, "text") for item in canvas.find_all() if canvas.type(item) == "text"}
    assert any(text.startswith("99-") for text in visible_texts)

    # scroll_to brings a far-away row into view, and replacing the data returns to the top
    table.scroll_to(row=0)
    assert scroller.scroll_y == 0.0
    table.scroll_to(row=99)
    assert scroller.scroll_y == scroller._get_max_scroll_y()
    # scroll_to also resolves column header titles and integer indexes horizontally
    table.scroll_to(col=0)
    assert scroller.scroll_x == 0.0
    table.scroll_to(col="F")
    assert scroller.scroll_x == scroller._get_max_scroll_x() > 0.0
    table.scroll_to(col="NonExistent")
    assert scroller.scroll_x == scroller._get_max_scroll_x()
    table.scroll_to(col=0)
    assert scroller.scroll_x == 0.0

    table.configure(values=[[f"{r}-{c}" for c in range(6)] for r in range(50)])
    assert scroller.scroll_y == 0.0

    table.destroy()
    root.destroy()


def test_style_reconfigure_theme_defaults_and_appearance_mode() -> None:
    """Verify style options reconfigure live, None restores theme defaults, and colors follow appearance mode."""
    root = ctk.CTk()
    root.geometry("800x500+9999+9999")
    previous_mode = ctk.get_appearance_mode()

    table = CTkTable(
        root,
        headers=["ID", "Name", "Status"],
        values=[[1, "Alice", "Active"], [2, "Bob", "Inactive"]],
        text_color=("#111111", "#eeeeee"),
    )
    table.pack(fill="both", expand=True)
    root.update()

    try:
        # Colors follow the appearance mode through the widget's own callback
        ctk.set_appearance_mode("Dark")
        table._set_appearance_mode("Dark")
        assert table._style.colors["text"] == "#eeeeee"
        ctk.set_appearance_mode("Light")
        table._set_appearance_mode("Light")
        assert table._style.colors["text"] == "#111111"

        # Row colors and per-column fonts update the ready-to-draw caches immediately
        table.configure(row_color="#101010", alternate_row_color="#202020", font={"Name": "bold"})
        assert table._style.colors["row_even"] == "#101010"
        assert table._style.colors["row_odd"] == "#202020"
        assert 1 in table._style.column_fonts
        assert table.cget("row_color") == "#101010"

        # Passing None puts the theme default back instead of storing None
        theme = ctk.ThemeManager.theme
        table.configure(text_color=None, selected_color=None, selected_text_color=None, font=None)
        assert table.cget("text_color") == theme["CTkLabel"]["text_color"]
        assert table.cget("selected_color") == theme["CTkButton"]["fg_color"]
        assert table._style.colors["text"]
        assert table._style.colors["selected_bg"]
        assert table._style.colors["selected_text"]
        assert table._style.column_fonts == {}

        # Alignment settings can be replaced and read back, and header_fg_color is readable too
        table.configure(cell_alignment={"default": "left", "ID": "right"}, header_alignment="center")
        assert table._style.get_column_alignments() == {0: "right", 1: "left", 2: "left"}
        assert table._style.get_header_alignments() == {0: "center", 1: "center", 2: "center"}
        assert table.cget("header_fg_color")
    finally:
        ctk.set_appearance_mode(previous_mode)
        table.destroy()
        root.destroy()


def test_individual_cell_text_colors() -> None:
    """Test assigning, reading, sorting, and clearing individual cell text colors."""
    root = ctk.CTk()
    root.withdraw()

    headers = ["ID", "Name", "Status"]
    values = [
        [101, "Alice", "Active"],
        [102, "Bob", "Probation"],
        [103, "Charlie", "Inactive"],
    ]

    table = CTkTable(root, headers=headers, values=values)
    root.update()

    try:
        # Initial state should have no custom cell colors
        assert table.get_cell_text_color(0, 2) is None
        assert table.get_cell_text_color(1, "Status") is None

        # Set colors by index and header string
        table.set_cell_text_color(1, "Status", "#e74c3c")
        table.set_cell_text_color(2, 2, ("#c0392b", "#e74c3c"))
        root.update()

        assert table.get_cell_text_color(1, 2) == "#e74c3c"
        assert table.get_cell_text_color(2, "Status") == ("#c0392b", "#e74c3c")

        # Invalid column title raises IndexError
        try:
            table.set_cell_text_color(0, "NonExistent", "red")
            assert False, "Should have raised IndexError"
        except IndexError:
            pass

        # Sort descending by Name: Charlie (disp 0), Bob (disp 1), Alice (disp 2)
        table.sort_by(1, ascending=False)
        root.update()

        # Bob is now visual row 1, Charlie is visual row 0, Alice is visual row 2
        assert table.get_cell(0, 1) == "Charlie"
        assert table.get_cell(1, 1) == "Bob"
        assert table.get_cell(2, 1) == "Alice"

        # Charlie had ("#c0392b", "#e74c3c") and Bob had "#e74c3c"
        assert table.get_cell_text_color(0, "Status") == ("#c0392b", "#e74c3c")
        assert table.get_cell_text_color(1, "Status") == "#e74c3c"
        assert table.get_cell_text_color(2, "Status") is None

        # Freeze sort preserves colors
        table.commit_sort()
        root.update()
        assert table.get_cell_text_color(0, "Status") == ("#c0392b", "#e74c3c")
        assert table.get_cell_text_color(1, "Status") == "#e74c3c"

        # Clearing a single cell's color
        table.set_cell_text_color(1, "Status", None)
        root.update()
        assert table.get_cell_text_color(1, "Status") is None
        assert table.get_cell_text_color(0, "Status") == ("#c0392b", "#e74c3c")

        # Clear all cell colors
        table.clear_cell_text_colors()
        root.update()
        assert table.get_cell_text_color(0, "Status") is None

        # Setting and deleting a row removes color from memory
        table.set_cell_text_color(0, "Status", "red")
        row_id_0 = table.get_row_id(0)
        assert isinstance(row_id_0, int)
        assert row_id_0 in table._cell_text_colors
        table.delete_rows(0)
        root.update()
        assert row_id_0 not in table._cell_text_colors

        # Resetting values clears all colors
        table.set_cell_text_color(0, "Status", "orange")
        table.configure(values=[[1, "Test", "Active"]])
        root.update()
        assert len(table._cell_text_colors) == 0

        print("test_individual_cell_text_colors: PASSED", flush=True)
    finally:
        table.destroy()
        root.destroy()


def test_column_formatters() -> None:
    """Test custom column presentation formatters, read-only defaults, auto-fit, and TSV export."""
    root = ctk.CTk()
    root.withdraw()
    try:
        headers = ["ID", "Progress", "Price", "EditableCol"]
        values = [
            [1, 50, 1200.5, "Can Edit"],
            [2, 90, 49.0, "Can Edit 2"],
            [3, 10, 350.0, "Can Edit 3"],
        ]

        # 1. Initialize with scoped dict formatters by header name and integer index
        table = CTkTable(
            root,
            headers=headers,
            values=values,
            editable=True,
            formatters={
                "Progress": lambda v: f"[{'=' * (int(v) // 10):<10}]",
                2: lambda v: f"${float(v):,.2f}",
            },
        )
        root.update()

        # Visual formatting check
        assert table.get_displayed_cell(0, "Progress") == "[=====     ]"
        assert table.get_displayed_cell(0, 1) == "[=====     ]"
        assert table.get_displayed_cell(1, "Progress") == "[========= ]"
        assert table.get_displayed_cell(0, "Price") == "$1,200.50"
        assert table.get_displayed_cell(0, 2) == "$1,200.50"
        assert table.get_displayed_cell(0, "ID") == "1"

        # Raw data remains intact and supports header names or integer indexes
        assert table.get_cell(0, 1) == 50
        assert table.get_cell(0, "Progress") == 50
        assert table.get(0, 1) == 50
        assert table.get(0, "Progress") == 50
        assert table.get(column="Progress") == [50, 90, 10]
        assert table.get_cell(0, 2) == 1200.5
        assert table.get_cell(0, "Price") == 1200.5

        # Update cell by header name
        table.update_cell(0, "Progress", 55)
        assert table.get_cell(0, "Progress") == 55
        table.update_cell(0, 1, 50)
        assert table.get_cell(0, 1) == 50

        # Invalid column title raises IndexError
        with pytest.raises(IndexError):
            table.get_cell(0, "NonExistent")
        with pytest.raises(IndexError):
            table.get(column="NonExistent")
        with pytest.raises(IndexError):
            table.update_cell(0, "NonExistent", 99)

        # 2. Formatted columns are read-only by default even when editable=True globally
        assert not table._is_column_editable(1)
        assert not table._is_column_editable(2)
        assert table._is_column_editable(3)

        table.start_editing(0, 1)
        root.update()
        assert not table.is_editing

        table.start_editing(0, 3)
        root.update()
        assert table.is_editing
        table._cancel_edit()
        root.update()

        # 3. Explicit column-level editable override takes precedence
        table.configure(editable={"Progress": True})
        assert table._is_column_editable(1)
        table.start_editing(0, 1)
        root.update()
        assert table.is_editing
        table._cancel_edit()
        root.update()

        # 4. Error tolerance: bad formatter does not crash, falls back to str(val)
        def _faulty_formatter(_val: Any) -> str:
            raise ValueError("Simulated formatter failure")

        table.set_column_formatter("Progress", _faulty_formatter)
        root.update()
        assert table.get_displayed_cell(0, "Progress") == "50"

        # 5. TSV export exports formatted values
        table.set_column_formatter("Progress", lambda v: f"{v}%")
        table.select_row(0)
        tsv = table.copy_selection()
        assert "50%\t$1,200.50" in tsv

        # 6. Auto-fit columns with formatted text
        table.auto_fit_columns()
        root.update()
        col_widths, _ = table._layout_mgr.calculate_geometry(root.winfo_width())
        assert len(col_widths) == 4

        # 7. Getter, Setter, Clear, and cget
        assert table.get_column_formatter("Price") is not None
        table.set_column_formatter(2, None)
        assert table.get_column_formatter("Price") is None
        assert table.get_displayed_cell(0, "Price") == "1200.5"

        table.clear_column_formatters()
        root.update()
        assert table.get_displayed_cell(0, "Progress") == "50"
        assert table.cget("formatters") is None

        # 8. Dynamic configure
        table.configure(formatters={"ID": lambda v: f"#{v:04d}"})
        root.update()
        assert table.get_displayed_cell(0, "ID") == "#0001"

        print("test_column_formatters: PASSED", flush=True)
    finally:
        table.destroy()
        root.destroy()


def test_image_columns_parsing_and_labels() -> None:
    """Verify image cell parsing, label resolution, formatter path extraction, and filename sort keys."""
    assert parse_image_cell(None) == (None, None)
    assert parse_image_cell("") == (None, None)
    assert parse_image_cell("   ") == (None, None)
    assert parse_image_cell((None, "Ignored")) == (None, None)
    assert parse_image_cell(("", "Ignored")) == (None, None)
    assert parse_image_cell(("C:/photos/cat.jpg", None)) == ("C:/photos/cat.jpg", "")
    assert parse_image_cell(("C:/photos/cat.jpg", "Kitty")) == ("C:/photos/cat.jpg", "Kitty")
    assert parse_image_cell(Path("photos/dog.png")) == (Path("photos/dog.png"), None)
    assert parse_image_cell("photos/bird.webp") == ("photos/bird.webp", None)

    assert resolve_image_label("photos/Cat.JPG") == "Cat.JPG"
    assert resolve_image_label(("photos/Cat.JPG", "Custom")) == "Custom"
    assert resolve_image_label(("photos/Cat.JPG", "")) == ""
    assert resolve_image_label(None) == ""

    seen_paths: list[Any] = []

    def _label_from_path(path: Any) -> str:
        seen_paths.append(path)
        return Path(path).stem.upper()

    assert resolve_image_label(("photos/alpha.jpg", "Ignored"), _label_from_path) == "ALPHA"
    assert resolve_image_label("photos/beta.jpg", _label_from_path) == "BETA"
    assert seen_paths == ["photos/alpha.jpg", "photos/beta.jpg"]

    def _broken_formatter(_path: Any) -> str:
        raise ValueError("boom")

    assert resolve_image_label(("photos/gamma.jpg", "Fallback"), _broken_formatter) == "Fallback"
    assert resolve_image_label("photos/delta.jpg", _broken_formatter) == "delta.jpg"

    assert extract_image_sort_key("dir_z/Alpha.jpg") == "alpha.jpg"
    assert extract_image_sort_key(("dir_a/beta.PNG", "ZZZ")) == "beta.png"
    assert extract_image_sort_key(None) == ""


def test_image_columns_rendering_alignment_and_fallback(tmp_path: Path) -> None:
    """Verify thumbnail scaling, EXIF rotation, empty-label alignment, blank cells, and broken fallback."""
    wide_path = tmp_path / "wide.png"
    Image.new("RGB", (400, 200), (40, 120, 200)).save(wide_path)

    tiny_path = tmp_path / "tiny.png"
    Image.new("RGB", (16, 16), (220, 80, 40)).save(tiny_path)

    exif_path = tmp_path / "exif_rot.jpg"
    exif_img = Image.new("RGB", (200, 100), (40, 180, 90))
    exif = Image.Exif()
    exif[274] = 6  # Rotate 90 degrees clockwise -> 100x200 portrait
    exif_img.save(exif_path, exif=exif)

    corrupt_path = tmp_path / "corrupt.jpg"
    corrupt_path.write_bytes(b"not-a-valid-image")

    missing_path = tmp_path / "does_not_exist.jpg"

    root = ctk.CTk()
    root.geometry("600x900+9999+9999")
    root.deiconify()
    table = CTkTable(
        root,
        width=600,
        height=850,
        headers=["Photo", "Notes"],
        values=[
            [wide_path, "labeled"],
            [(wide_path, ""), "empty label"],
            [tiny_path, "tiny"],
            [exif_path, "exif"],
            [missing_path, "missing"],
            [corrupt_path, "corrupt"],
            [None, "blank"],
        ],
        column_types={"Photo": "image"},
        column_widths={"Photo": 160, "Notes": "fill"},
        row_height=100,
    )
    try:
        table.pack(fill="both", expand=True)
        root.update()
        _wait_for_cache(root, table._thumbnail_cache)

        canvas = table._table_canvas
        image_items = [item for item in canvas.find_all() if canvas.type(item) == "image"]
        # Six non-blank rows render thumbnails; the blank None row renders none
        assert len(image_items) == 6

        # Thumbnail Y center stays aligned even when the label is empty
        coords_labeled = canvas.coords(image_items[0])
        coords_empty_label = canvas.coords(image_items[1])
        scaled_row = table._get_scaled_row_height()
        rel_y_labeled = coords_labeled[1]
        rel_y_empty = coords_empty_label[1] - scaled_row
        assert abs(rel_y_labeled - rel_y_empty) <= 1.0

        # Empty-label row omits the label text inside the Photo column
        photo_col_w = table._layout_mgr.calculate_geometry(canvas.winfo_width())[0][0]
        text_items = [
            canvas.itemcget(item, "text")
            for item in canvas.find_all()
            if canvas.type(item) == "text" and canvas.coords(item)[0] < photo_col_w
        ]
        assert "wide.png" in text_items
        assert text_items.count("wide.png") == 1

        # Verify scaling rules directly through the cache
        tiny_photo = _get_thumbnail_async(root, table._thumbnail_cache, tiny_path, 120, 80)
        assert tiny_photo is not None
        assert (tiny_photo.width(), tiny_photo.height()) == (16, 16)

        wide_photo = _get_thumbnail_async(root, table._thumbnail_cache, wide_path, 120, 80)
        assert wide_photo is not None
        assert wide_photo.width() <= 120 and wide_photo.height() <= 80
        assert abs((wide_photo.width() / wide_photo.height()) - 2.0) < 0.05

        exif_photo = _get_thumbnail_async(root, table._thumbnail_cache, exif_path, 120, 80)
        assert exif_photo is not None
        assert exif_photo.height() > exif_photo.width()

        # Missing and corrupt images return the shared broken placeholder without crashing
        missing_photo = _get_thumbnail_async(root, table._thumbnail_cache, missing_path, 120, 80)
        corrupt_photo = _get_thumbnail_async(root, table._thumbnail_cache, corrupt_path, 120, 80)
        assert missing_photo is not None
        assert corrupt_photo is missing_photo
    finally:
        table.destroy()
        root.destroy()


def test_image_columns_dynamic_labels_and_cache(tmp_path: Path) -> None:
    """Verify dynamic label switching hits the cache, LRU eviction works, and row_height resets cache."""
    paths: list[Path] = []
    for idx in range(3):
        img_path = tmp_path / f"img_{idx}.png"
        Image.new("RGB", (80, 60), (40 * idx, 100, 180)).save(img_path)
        paths.append(img_path)

    root = ctk.CTk()
    root.geometry("500x400+9999+9999")
    root.deiconify()
    table = CTkTable(
        root,
        width=500,
        height=400,
        headers=["Photo", "Name"],
        values=[[paths[0], "A"], [paths[1], "B"]],
        column_types={0: "image"},
        image_cache_size=2,
        row_height=90,
    )
    try:
        table.pack(fill="both", expand=True)
        root.update()
        _wait_for_cache(root, table._thumbnail_cache)

        assert table.cget("image_cache_size") == 2
        loads_after_initial = table._thumbnail_cache._load_count
        assert loads_after_initial == 2

        # Dynamic formatter label switch must not reload thumbnails from disk
        table.set_column_formatter("Photo", lambda p: f"LABEL:{Path(p).stem}")
        root.update()
        assert table.get_displayed_cell(0, "Photo") == "LABEL:img_0"
        assert table._thumbnail_cache._load_count == loads_after_initial

        # Updating tuple label for the same path also reuses the cached thumbnail
        table.set_column_formatter("Photo", None)
        table.update_cell(0, "Photo", (paths[0], "Renamed"))
        root.update()
        assert table.get_displayed_cell(0, "Photo") == "Renamed"
        assert table._thumbnail_cache._load_count == loads_after_initial

        # Loading a third distinct path evicts the least-recently-used entry
        table._thumbnail_cache.get_thumbnail(paths[2], 100, 60)
        _wait_for_cache(root, table._thumbnail_cache)
        assert table._thumbnail_cache.size == 2

        # Replacing values keeps cached thumbnails intact
        table.configure(values=[[paths[0], "A2"], [paths[1], "B2"]])
        root.update()
        assert table._thumbnail_cache.size == 2

        # Changing row_height clears cached thumbnails so they regenerate at the new size
        table.configure(row_height=120)
        root.update()
        _wait_for_cache(root, table._thumbnail_cache)
        assert table._thumbnail_cache._load_count > loads_after_initial

        # Explicit clear empties the cache
        table.clear_image_cache(redraw=False)
        assert table._thumbnail_cache.size == 0
    finally:
        table.destroy()
        root.destroy()


def test_image_columns_widths_resize_lock_and_autofit(tmp_path: Path) -> None:
    """Verify default image width, blocked right-edge resize/auto-fit, and unlocked text columns."""
    img_path = tmp_path / "sample.png"
    Image.new("RGB", (60, 60), (90, 90, 200)).save(img_path)

    root = ctk.CTk()
    root.geometry("600x300+9999+9999")
    root.deiconify()
    table = CTkTable(
        root,
        width=600,
        height=300,
        headers=["Name", "Photo", "Notes"],
        values=[["Long Name Value", img_path, "Some Notes"]],
        column_types={"Photo": "image"},
        row_height=90,
    )
    try:
        table.pack(fill="both", expand=True)
        root.update()

        canvas_w = table._table_canvas.winfo_width()
        col_widths, col_offsets = table._layout_mgr.calculate_geometry(canvas_w)
        assert col_widths[1] == scale(table, DEFAULT_IMAGE_COLUMN_WIDTH)

        class _Evt:
            def __init__(self, x: int) -> None:
                self.x = x

        # Divider to the right of Photo (index 2) is locked
        hc = table._header_controller
        hc.on_motion(_Evt(col_offsets[2]))
        assert hc.current_cursor != "sb_h_double_arrow"
        hc.on_click(_Evt(col_offsets[2]))
        assert not hc.column_resizer.is_resizing
        hc.on_double_click(_Evt(col_offsets[2]))
        assert table._layout_mgr.calculate_geometry(canvas_w)[0][1] == col_widths[1]

        # Divider to the left of Photo (index 1) still resizes the Name column
        hc.on_motion(_Evt(col_offsets[1]))
        assert hc.current_cursor == "sb_h_double_arrow"
        hc.on_click(_Evt(col_offsets[1]))
        assert hc.column_resizer.is_resizing
        assert hc.column_resizer.resizing_col == 0
        hc.on_drag(_Evt(col_offsets[1] + 30))
        hc.on_release(_Evt(col_offsets[1] + 30))
        assert table._layout_mgr.calculate_geometry(canvas_w)[0][0] > col_widths[0]
        assert table._layout_mgr.calculate_geometry(canvas_w)[0][1] == col_widths[1]

        # auto_fit_columns and auto_fit_column skip the image column
        before_photo_w = table._layout_mgr.calculate_geometry(canvas_w)[0][1]
        table.auto_fit_column("Photo")
        table.auto_fit_columns()
        assert table._layout_mgr.calculate_geometry(canvas_w)[0][1] == before_photo_w

        # Explicit integer width is honored
        table.configure(column_widths={"default": "fill", "Photo": 180})
        root.update()
        assert table._layout_mgr.calculate_geometry(canvas_w)[0][1] == scale(table, 180)
    finally:
        table.destroy()
        root.destroy()


def test_image_columns_sorting_readonly_double_click_and_clipboard(tmp_path: Path) -> None:
    """Verify filename sorting, sort_key override, read-only lock, double-click callback, and copy disable."""
    p_zebra = tmp_path / "dir_a" / "zebra.png"
    p_alpha = tmp_path / "dir_z" / "Alpha.png"
    p_middle = tmp_path / "dir_m" / "middle.png"
    for p in (p_zebra, p_alpha, p_middle):
        p.parent.mkdir(parents=True, exist_ok=True)
        Image.new("RGB", (40, 40), (100, 150, 200)).save(p)

    double_clicks: list[tuple[int, int]] = []

    root = ctk.CTk()
    root.geometry("600x400+9999+9999")
    root.deiconify()
    table = CTkTable(
        root,
        width=600,
        height=400,
        headers=["Photo", "ReadOnlyText", "EditableText"],
        values=[
            [(p_zebra, "Label A"), "RO 0", "ED 0"],
            [(p_alpha, "Label Z"), "RO 1", "ED 1"],
            [p_middle, "RO 2", "ED 2"],
            [None, "RO 3", "ED 3"],
        ],
        column_types={"Photo": "image"},
        editable={"default": False, "EditableText": True},
        copyable=True,
        row_height=80,
        on_cell_double_click=lambda row_id, col: double_clicks.append((row_id, col)),
    )
    try:
        table.pack(fill="both", expand=True)
        root.update()

        # Image columns are never editable even when forced via editable dict
        table.configure(editable={"default": False, "EditableText": True, "Photo": True})
        assert not table._is_column_editable(0)
        table.start_editing(0, 0)
        assert not table.is_editing

        # Default sorting uses case-insensitive filename (blank sorts first)
        table.sort_by(0, ascending=True)
        root.update()
        assert table.get_cell(0, 0) is None
        assert table.get_cell(1, 0) == (p_alpha, "Label Z")
        assert table.get_cell(2, 0) == p_middle
        assert table.get_cell(3, 0) == (p_zebra, "Label A")

        # Explicit sort_key overrides default filename sorting
        table.configure(sort_key={0: lambda v: v[1] if isinstance(v, tuple) else ""})
        table.sort_by(0, ascending=True)
        root.update()
        assert table.get_cell(2, 0) == (p_zebra, "Label A")
        assert table.get_cell(3, 0) == (p_alpha, "Label Z")

        # Double-clicking image or non-editable text fires callback with permanent row_id
        canvas_w = table._table_canvas.winfo_width()
        _, col_offsets = table._layout_mgr.calculate_geometry(canvas_w)
        scaled_row = table._get_scaled_row_height()

        class _Evt:
            def __init__(self, x: int, y: int) -> None:
                self.x = x
                self.y = y

        row_id_at_2 = table.get_row_id(2)
        table._on_body_double_click(_Evt(col_offsets[0] + 10, 2 * scaled_row + 10))
        table._on_body_double_click(_Evt(col_offsets[1] + 10, 2 * scaled_row + 10))
        assert double_clicks == [(row_id_at_2, 0), (row_id_at_2, 1)]

        # Double-clicking an editable cell opens the editor instead of firing on_cell_double_click
        table._on_body_double_click(_Evt(col_offsets[2] + 10, 2 * scaled_row + 10))
        assert table.is_editing
        assert len(double_clicks) == 2
        table._cancel_edit()

        # Enter key does NOT trigger on_cell_double_click
        table.select_row(2)
        table._keyboard_router._on_enter_key(None)
        assert len(double_clicks) == 2

        # Clipboard copies visible label text for image columns, and excludes hidden columns
        assert table._keyboard_router._is_copyable()
        assert table.copy_selection() == "Label A\tRO 0\tED 0"

        table.configure(show_columns={"Photo": False})
        root.update()
        assert table.copy_selection() == "RO 0\tED 0"

        # Switching back to text restores raw value export
        table.configure(column_types="text", show_columns=True)
        root.update()
        assert table.cget("column_types") == "text"
        assert table._keyboard_router._is_copyable()
        assert table.copy_selection() != ""

        # Invalid column types fail fast
        with pytest.raises(ValueError, match="Invalid column type"):
            table.configure(column_types={"Photo": "hologram"})  # type: ignore[dict-item]
    finally:
        table.destroy()
        root.destroy()


def test_image_checkboxes_hit_testing_and_state(tmp_path: Path) -> None:
    """Verify upper-left image checkboxes toggle only on hitbox clicks and survive sorting."""
    p_b = tmp_path / "b_img.png"
    p_a = tmp_path / "a_img.png"
    p_missing = tmp_path / "missing.png"
    Image.new("RGB", (60, 60), (40, 120, 220)).save(p_b)
    Image.new("RGB", (60, 60), (220, 120, 40)).save(p_a)

    check_events: list[tuple[int, int, bool]] = []
    select_events: list[Any] = []
    dbl_events: list[tuple[int, int]] = []

    class _Evt:
        def __init__(self, x: float, y: float, state: int = 0) -> None:
            self.x = x
            self.y = y
            self.state = state

    root = ctk.CTk()
    root.geometry("600x700+9999+9999")
    root.deiconify()
    table = CTkTable(
        root,
        width=600,
        height=650,
        headers=["Photo", "Notes"],
        values=[
            [p_b, "row b"],
            [p_a, "row a"],
            [p_missing, "missing"],
            [None, "blank"],
        ],
        column_types={"Photo": "image"},
        column_widths={"Photo": 160, "Notes": "fill"},
        row_height=120,
        image_checkboxes=False,
        on_select=lambda items: select_events.append(items),
        on_image_check=lambda row_id, checked: check_events.append((row_id, checked)),
        on_cell_double_click=lambda row_id, col: dbl_events.append((row_id, col)),
    )
    try:
        table.pack(fill="both", expand=True)
        root.update()
        _wait_for_cache(root, table._thumbnail_cache)

        canvas = table._table_canvas
        assert len(canvas.find_withtag("image_checkbox")) == 0

        # Clicking the upper-left corner with checkboxes disabled selects normally
        table._on_body_click(_Evt(12, 12))
        assert table.get_selected_rows() == [0]
        assert check_events == []
        table.clear_selection()
        select_events.clear()

        # Enabling image_checkboxes clears the thumbnail cache and draws checkboxes on non-blank cells
        _wait_for_cache(root, table._thumbnail_cache)
        loads_before = table._thumbnail_cache._load_count
        table.configure(image_checkboxes=True)
        root.update()
        _wait_for_cache(root, table._thumbnail_cache)
        assert table._thumbnail_cache._load_count > loads_before

        checkbox_items = canvas.find_withtag("image_checkbox")
        assert len(checkbox_items) == 3  # valid + valid + missing; blank None cell has none

        # First checkbox sits in the upper-left corner inside horizontal padding
        first_box = canvas.coords(checkbox_items[0])
        scaled_pad = scale(table, 8)
        assert abs(first_box[0] - scaled_pad) <= 1.0
        assert first_box[0] < 40

        box_cx = (first_box[0] + first_box[2]) / 2
        box_cy = (first_box[1] + first_box[3]) / 2
        scaled_row = table._get_scaled_row_height()

        # Clicking checkbox toggles state without changing selection or firing command
        row_id_0 = table.get_row_id(0)
        table._on_body_click(_Evt(box_cx, box_cy))
        assert table.is_row_checked(0)
        assert table.get_selected_rows() == []
        assert select_events == []
        assert check_events == [(row_id_0, True)]
        assert len(canvas.find_withtag("image_checkbox_mark")) == 1

        # Missing image row also supports checking
        row_id_2 = table.get_row_id(2)
        table._on_body_click(_Evt(box_cx, 2 * scaled_row + box_cy))
        assert table.is_row_checked(2)
        assert check_events[-1] == (row_id_2, True)

        # Clicking checkbox works even when selection_mode is "none"
        table.configure(selection_mode="none")
        table._on_body_click(_Evt(box_cx, 2 * scaled_row + box_cy))
        assert not table.is_row_checked(2)
        table._on_body_click(_Evt(box_cx, 2 * scaled_row + box_cy))
        assert table.is_row_checked(2)
        table.configure(selection_mode="single")

        # Clicking thumbnail center selects row and does not toggle checkbox
        table._on_body_click(_Evt(80, 1 * scaled_row + 65))
        assert table.get_selected_rows() == [1]
        assert not table.is_row_checked(1)
        assert len(select_events) == 1

        # Double-clicking checkbox is ignored; double-clicking thumbnail fires callback
        table._on_body_double_click(_Evt(box_cx, box_cy))
        assert dbl_events == []
        table._on_body_double_click(_Evt(80, 1 * scaled_row + 65))
        assert dbl_events == [(table.get_row_id(1), 0)]

        # Checkmarks follow permanent row_id across sorting
        table.sort_by(0, ascending=True)  # None, a_img, b_img, missing
        root.update()
        assert table.get_checked_rows() == [2, 3]
        assert table.is_row_checked(2)
        assert table.is_row_checked(3)

        # Programmatic setter & clear helpers
        table.set_row_checked(1, True)
        assert table.get_checked_rows() == [1, 2, 3]
        table.delete_rows(2)
        root.update()
        assert table.get_checked_rows() == [1, 2]
        table.clear_checked_rows()
        assert table.get_checked_rows() == []

        # Replacing values clears all checked rows
        table.set_row_checked(1, True)
        table.configure(values=[[p_a, "fresh"]])
        assert table.get_checked_rows() == []
    finally:
        table.destroy()
        root.destroy()


def test_image_action_icons_hit_testing_and_callbacks(tmp_path: Path) -> None:
    """Verify right-aligned upper-right expand/remove icons, independent toggles, and callbacks."""
    p_b = tmp_path / "b_img.png"
    p_a = tmp_path / "a_img.png"
    p_missing = tmp_path / "missing.png"
    Image.new("RGB", (80, 60), (40, 120, 220)).save(p_b)
    Image.new("RGB", (80, 60), (220, 120, 40)).save(p_a)

    expand_events: list[tuple[int, int]] = []
    remove_events: list[tuple[int, int]] = []
    select_events: list[Any] = []
    dbl_events: list[tuple[int, int]] = []
    check_events: list[tuple[int, int, bool]] = []

    class _Evt:
        def __init__(self, x: float, y: float, state: int = 0) -> None:
            self.x = x
            self.y = y
            self.state = state

    root = ctk.CTk()
    root.geometry("600x700+9999+9999")
    root.deiconify()
    table = CTkTable(
        root,
        width=600,
        height=650,
        headers=["Photo", "Notes"],
        values=[
            [p_b, "row b"],
            [p_a, "row a"],
            [p_missing, "missing"],
            [None, "blank"],
        ],
        column_types={"Photo": "image"},
        column_widths={"Photo": 160, "Notes": "fill"},
        row_height=120,
        image_checkboxes=False,
        image_expand_button=False,
        image_remove_button=False,
        on_select=lambda items: select_events.append(items),
        on_image_check=lambda row_id, checked: check_events.append((row_id, checked)),
        on_image_expand=lambda row_id, col: expand_events.append((row_id, col)),
        on_image_remove=lambda row_id, col: remove_events.append((row_id, col)),
        on_cell_double_click=lambda row_id, col: dbl_events.append((row_id, col)),
    )
    try:
        table.pack(fill="both", expand=True)
        root.update()
        _wait_for_cache(root, table._thumbnail_cache)

        canvas = table._table_canvas
        assert len(canvas.find_withtag("image_action_expand")) == 0
        assert len(canvas.find_withtag("image_action_remove")) == 0

        # Turning on only expand reserves the top strip and places expand in the far-right corner
        _wait_for_cache(root, table._thumbnail_cache)
        loads_before = table._thumbnail_cache._load_count
        table.configure(image_expand_button=True)
        root.update()
        _wait_for_cache(root, table._thumbnail_cache)
        assert table._thumbnail_cache._load_count > loads_before
        assert len(canvas.find_withtag("image_action_expand")) > 0
        assert len(canvas.find_withtag("image_action_remove")) == 0

        _, col_offsets = table._layout_mgr.calculate_geometry(canvas.winfo_width())
        scaled_pad = scale(table, 8)
        scaled_v_pad = scale(table, 4)
        scaled_size = scale(table, 14)
        scaled_gap = scale(table, 8)
        scaled_row = table._get_scaled_row_height()

        # Verify expand sits at the far-right edge when remove is off
        only_expand_rects = get_image_action_rects(
            col_offsets[1], 0, scaled_pad, scaled_v_pad, scaled_size, scaled_gap, has_expand=True, has_remove=False
        )
        assert abs(only_expand_rects["expand"][2] - (col_offsets[1] - scaled_pad)) <= 0.1

        # Turning on remove shifts expand left next to remove, still right-aligned
        loads_with_expand = table._thumbnail_cache._load_count
        table.configure(image_remove_button=True)
        root.update()
        assert table._thumbnail_cache._load_count == loads_with_expand  # strip was already reserved

        both_rects = get_image_action_rects(
            col_offsets[1], 0, scaled_pad, scaled_v_pad, scaled_size, scaled_gap, has_expand=True, has_remove=True
        )
        assert both_rects["expand"][2] < both_rects["remove"][0]
        assert abs(both_rects["remove"][2] - (col_offsets[1] - scaled_pad)) <= 0.1

        # 3 non-blank cells * 3 lines for expand = 9; 3 non-blank cells * 2 lines for remove = 6
        assert len(canvas.find_withtag("image_action_expand")) == 9
        assert len(canvas.find_withtag("image_action_remove")) == 6

        exp_cx = (both_rects["expand"][0] + both_rects["expand"][2]) / 2
        exp_cy = (both_rects["expand"][1] + both_rects["expand"][3]) / 2
        rem_cx = (both_rects["remove"][0] + both_rects["remove"][2]) / 2
        rem_cy = (both_rects["remove"][1] + both_rects["remove"][3]) / 2

        # Clicking icons fires callbacks with permanent row_id and skips selection/checkbox
        row_id_0 = table.get_row_id(0)
        row_id_2 = table.get_row_id(2)
        table._on_body_click(_Evt(exp_cx, exp_cy))
        table._on_body_click(_Evt(rem_cx, 2 * scaled_row + rem_cy))
        assert expand_events == [(row_id_0, 0)]
        assert remove_events == [(row_id_2, 0)]
        assert table.get_selected_rows() == []
        assert select_events == []
        assert check_events == []

        # Blank cell (row 3) ignores clicks on the upper-right area
        table._on_body_click(_Evt(rem_cx, 3 * scaled_row + rem_cy))
        assert len(remove_events) == 1

        # Icons still work when selection_mode is "none"
        table.configure(selection_mode="none")
        table._on_body_click(_Evt(exp_cx, exp_cy))
        assert len(expand_events) == 2
        table.configure(selection_mode="single")

        # Double-clicking icons never triggers on_cell_double_click
        table._on_body_double_click(_Evt(exp_cx, exp_cy))
        table._on_body_double_click(_Evt(rem_cx, rem_cy))
        assert dbl_events == []

        # Callbacks still track permanent row_id after sorting
        table.sort_by(0, ascending=True)  # None, a_img, b_img, missing
        root.update()
        table._on_body_click(_Evt(rem_cx, 2 * scaled_row + rem_cy))
        assert remove_events[-1] == (row_id_0, 0)

        # Turning off the last top-strip button clears the cache so thumbnails reclaim height
        loads_before_off = table._thumbnail_cache._load_count
        table.configure(image_expand_button=False, image_remove_button=False)
        root.update()
        _wait_for_cache(root, table._thumbnail_cache)
        assert table._thumbnail_cache._load_count > loads_before_off
        assert len(canvas.find_withtag("image_action_expand")) == 0
        assert len(canvas.find_withtag("image_action_remove")) == 0
    finally:
        table.destroy()
        root.destroy()


def test_ctrl_c_shortcut_and_clipboard() -> None:
    """Verify Ctrl+C respects copyable, hidden columns, surplus fields, and off-screen rows."""
    root = ctk.CTk()
    root.geometry("600x260+9999+9999")

    previous_clip: str | None = None
    with suppress(tk.TclError):
        previous_clip = root.clipboard_get()

    values = [[i, f"User {i}", f"Secret {i}", "Active", f"Extra {i}"] for i in range(40)]
    table = CTkTable(
        root,
        headers=["ID", "Name", "Secret", "Status"],
        values=values,
        show_columns={"Secret": False},
        selection_mode="multiple",
        selection_target="row",
        copyable=False,
    )

    def press(key: str) -> None:
        table._table_canvas.event_generate(key)
        root.update()

    try:
        table.pack(fill="both", expand=True)
        root.update()
        table._table_canvas.focus_force()
        root.update()

        # 1. copyable=False blocks Ctrl+C and leaves clipboard unchanged
        root.clipboard_clear()
        root.clipboard_append("SENTINEL")
        root.update()
        table.select_row(0)
        press("<Control-c>")
        assert root.clipboard_get() == "SENTINEL"

        # 2. Row mode with copyable=True exports visible columns only, including scrolled-off rows
        table.configure(copyable=True)
        table.select_row(39)
        press("<Control-c>")
        assert root.clipboard_get() == "0\tUser 0\tActive\n39\tUser 39\tActive"

        # 3. Cell mode Ctrl+A followed by Ctrl+C exports visible cells only (no hidden column leak)
        table.configure(selection_target="cell")
        press("<Control-a>")
        press("<Control-c>")
        lines = root.clipboard_get().splitlines()
        assert len(lines) == 40
        assert lines[0] == "0\tUser 0\tActive"
        assert lines[39] == "39\tUser 39\tActive"
        assert "Secret" not in "\n".join(lines)
        assert "Extra" not in "\n".join(lines)

        # 4. All columns hidden leaves previous clipboard contents untouched
        root.clipboard_clear()
        root.clipboard_append("KEEP_ME")
        root.update()
        table.configure(selection_target="row", show_columns=False)
        table.select_row(0)
        press("<Control-c>")
        assert root.clipboard_get() == "KEEP_ME"
    finally:
        with suppress(tk.TclError):
            root.clipboard_clear()
            if previous_clip is not None:
                root.clipboard_append(previous_clip)
            root.update()
        table.destroy()
        root.destroy()


def test_rough_edge_fixes_formatters_selection_checks_sort_and_macos() -> None:
    """Verify formatter persistence, target-guarded selection, deselect_cell, image-only checks, regex numeric sort, and macOS bindings."""
    from unittest.mock import patch

    root = ctk.CTk()
    root.withdraw()
    events: list[Any] = []
    check_events: list[tuple[int, int, bool]] = []
    table = CTkTable(
        root,
        headers=["ID", "Label", "Price", "Photo"],
        values=[
            ["Item 10 v2", "Alpha", "$1,420.50", "a.png"],
            ["Item 2 v9", "Beta", "v1.2.3", "b.png"],
            ["-50kg", "Gamma", "N/A", "c.png"],
        ],
        column_types={"Photo": "image"},
        selection_target="row",
        selection_mode="multiple",
        on_select=lambda items: events.append(items),
        on_image_check=lambda row_id, checked: check_events.append((row_id, checked)),
        sort_key={"ID": "int", "Price": "float"},
        formatters={"default": lambda v: f"<{v}>"},
    )
    table.pack()
    root.update()
    try:
        # 1. set_column_formatter() persists across configure(headers=...)
        table.set_column_formatter("Label", lambda v: str(v).upper())
        assert table.get_displayed_cell(0, "Label") == "ALPHA"
        table.configure(headers=["ID", "Label", "Cost", "Photo"])
        assert table.get_displayed_cell(0, "Label") == "ALPHA"
        assert table.get_displayed_cell(0, "Cost") == "<$1,420.50>"

        # Removing override falls back to default and stays removed after header reconfigure
        table.set_column_formatter("Label", None)
        table.configure(headers=["ID", "Label", "Price", "Photo"])
        assert table.get_displayed_cell(0, "Label") == "<Alpha>"

        # 2. Target-guarded selection & deselect_cell()
        events.clear()
        table.select_cell(0, 1)  # ignored in row mode
        table.deselect_cell(0, 1)  # ignored in row mode
        assert table.get_selected_rows() == []
        assert table.get_selected_cells() == []
        assert events == []

        table.select_row(0)
        assert table.get_selected_rows() == [0]
        table.deselect_row(0)
        assert table.get_selected_rows() == []

        table.configure(selection_target="cell")
        events.clear()
        table.select_row(0)  # ignored in cell mode
        table.deselect_row(0)  # ignored in cell mode
        assert table.get_selected_cells() == []
        assert events == []

        table.select_cell(0, 1)
        table.select_cell(1, 2)
        assert table.get_selected_cells() == [(0, 1), (1, 2)]
        table.deselect_cell(0, 1)
        assert table.get_selected_cells() == [(1, 2)]

        # 3. macOS Command-a / Command-c bindings on darwin
        bound_sequences: list[str] = []

        class _FakeCanvas:
            def bind(self, sequence: str, _func: Any) -> None:
                bound_sequences.append(sequence)

        with patch("ctkforge.table.keyboard_router.sys.platform", "darwin"):
            table._keyboard_router.bind_to(_FakeCanvas())  # type: ignore[arg-type]
        assert "<Command-a>" in bound_sequences
        assert "<Command-c>" in bound_sequences

        # 4. Row-level checking notifies with (row_id, checked)
        check_events.clear()
        table.set_row_checked(0, True, notify=True)
        assert table.get_checked_rows() == [0]
        assert check_events == [(table.get_row_id(0), True)]

        # 5. Regex numeric sort extraction (no digit gluing)
        table.sort_by(0, ascending=True)
        assert [row[0] for row in table.get()] == ["-50kg", "Item 2 v9", "Item 10 v2"]

        table.sort_by(2, ascending=True)
        assert [row[2] for row in table.get()] == ["N/A", "v1.2.3", "$1,420.50"]
    finally:
        table.destroy()
        root.destroy()


def test_table_font_objects_reused_across_redraws(monkeypatch: pytest.MonkeyPatch) -> None:
    """TableRenderer reuses cached measuring font objects instead of creating new ones per redraw."""
    import ctkforge.table.canvas_renderer as cr

    root = ctk.CTk()
    root.geometry("600x400+9999+9999")
    root.deiconify()
    table = CTkTable(
        root,
        width=600,
        height=400,
        headers=["Name", "Role"],
        values=[[f"User {i}", "Engineer"] for i in range(10)],
    )
    try:
        table.pack(fill="both", expand=True)
        root.update()

        body_font_obj = table._style.body_font_obj
        header_font_obj = table._style.header_font_obj
        created_fonts = 0
        real_font = cr.tkfont.Font

        def _counting_font(*args: Any, **kwargs: Any) -> Any:
            nonlocal created_fonts
            created_fonts += 1
            return real_font(*args, **kwargs)

        monkeypatch.setattr(cr.tkfont, "Font", _counting_font)
        for _ in range(5):
            table._redraw()

        assert created_fonts == 0
        assert table._style.body_font_obj is body_font_obj
        assert table._style.header_font_obj is header_font_obj

        table.configure(font=("Arial", 14), header_font=("Arial", 15, "bold"))
        root.update()
        assert table._style.body_font_obj is not body_font_obj
        assert table._style.header_font_obj is not header_font_obj
        # StyleResolver.update_fonts() builds the 2 new cached measuring fonts on configure.
        assert created_fonts == 2

        created_fonts = 0
        for _ in range(5):
            table._redraw()
        assert created_fonts == 0
    finally:
        table.destroy()
        root.destroy()


def test_table_image_placeholder_scroll_coalesce_and_destroy_mid_load(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Table draws placeholders while loading, coalesces scroll bursts, and destroys cleanly mid-load."""
    photos: list[Path] = []
    for idx in range(4):
        img_path = tmp_path / f"tbl_{idx}.png"
        Image.new("RGB", (80, 60), (40 * idx, 100, 180)).save(img_path)
        photos.append(img_path)

    started = threading.Event()
    gate = threading.Event()
    real_decode = tc._decode_image_to_pil

    def _gated_decode(file_path: Path, box_w: int, box_h: int) -> Image.Image | None:
        started.set()
        gate.wait(timeout=2.0)
        return real_decode(file_path, box_w, box_h)

    monkeypatch.setattr(tc, "_decode_image_to_pil", _gated_decode)

    root = ctk.CTk()
    root.geometry("600x400+9999+9999")
    root.deiconify()
    values = [[photos[i % 4], f"Row {i}"] for i in range(40)]
    table = CTkTable(
        root,
        width=600,
        height=400,
        headers=["Photo", "Name"],
        values=values,
        column_types={"Photo": "image"},
        row_height=80,
    )
    try:
        table.pack(fill="both", expand=True)
        root.update()
        assert started.wait(timeout=2.0)

        canvas = table._table_canvas
        assert len(canvas.find_withtag("table_thumbnail_placeholder")) > 0
        assert len(canvas.find_withtag("table_thumbnail")) == 0

        gate.set()
        _wait_for_cache(root, table._thumbnail_cache)
        assert len(canvas.find_withtag("table_thumbnail_placeholder")) == 0
        assert len(canvas.find_withtag("table_thumbnail")) > 0

        # Rapid wheel scroll burst coalesces into far fewer redraws
        redraw_count = 0
        original_redraw = table._redraw

        def _counting_redraw() -> None:
            nonlocal redraw_count
            redraw_count += 1
            original_redraw()

        table._redraw = _counting_redraw  # type: ignore[method-assign]
        table._scroll_controller._redraw = _counting_redraw
        table._scroll_controller._last_redraw_time = 0.0

        class _WheelEvent:
            delta = -120

        for _ in range(25):
            table._scroll_controller._on_mousewheel_v(_WheelEvent())

        deadline = time.monotonic() + 0.06
        while time.monotonic() < deadline:
            root.update()
            time.sleep(0.005)

        assert redraw_count <= 4

        # Clear cache to trigger another in-flight decode, then destroy mid-load
        gate.clear()
        started.clear()
        table.clear_image_cache(redraw=True)
        assert started.wait(timeout=2.0)

        cache = table._thumbnail_cache
        table.destroy()
        gate.set()
        deadline = time.monotonic() + 0.08
        while time.monotonic() < deadline:
            root.update()
            time.sleep(0.005)
        assert cache._closed is True
    finally:
        gate.set()
        if table.winfo_exists():
            table.destroy()
        root.destroy()


def test_table_filter_selection_remap_and_colors(tmp_path: Path) -> None:
    """Filtering keeps ticks, sort state, and cell text colors; selection follows sort and drops hidden rows."""
    p_a = tmp_path / "a.png"
    p_b = tmp_path / "b.png"
    Image.new("RGB", (60, 40), (20, 120, 220)).save(p_a)
    Image.new("RGB", (60, 40), (220, 120, 20)).save(p_b)

    root = ctk.CTk()
    root.geometry("700x420+9999+9999")
    root.deiconify()
    select_events: list[Any] = []
    table = CTkTable(
        root,
        headers=["Photo", "Name", "Score"],
        values=[
            [p_a, "Charlie", 30],
            [p_b, "Alice", 10],
            [None, "Blank", 20],
        ],
        column_types={"Photo": "image"},
        selection_mode="multiple",
        image_checkboxes=True,
        sort_key={"Score": "int"},
        on_select=select_events.append,
    )
    try:
        table.pack(fill="both", expand=True)
        root.update()

        table.set_row_checked(0, True)  # Charlie (id 0)
        table.set_cell_text_color(0, "Name", "#ff0000")
        table.select_row(0)
        table.select_row(1)
        select_events.clear()

        # Selection follows moved rows on sort
        table.sort_by("Score", ascending=True)  # Alice(10), Blank(20), Charlie(30)
        assert table.get_selected_rows() == [0, 2]
        assert table.get_cell_text_color(2, "Name") == "#ff0000"
        assert table.get_checked_rows() == [2]
        assert select_events[-1] == [0, 2]

        # Header-name and callable sorting
        table.sort_by(lambda row: len(row[1]), ascending=True)
        assert "▲" not in table._get_displayed_header("Score")
        assert "▼" not in table._get_displayed_header("Score")

        # Restore Score sort, then filter out Charlie -> loses selection, keeps tick & color
        table.sort_by("Score", ascending=True)
        select_events.clear()
        table.set_filter(lambda row: row[2] < 30)
        assert table.visible_count == 2
        assert table.total_count == 3
        assert table.get_display_row(0) is None
        assert table.get_row_by_id(0)[1] == "Charlie"
        assert table.get_selected_rows() == [0]  # Alice stayed selected
        assert select_events[-1] == [0]

        # Un-filtering puts Charlie back sorted, keeps tick & color, does NOT resurrect selection
        table.clear_filter()
        assert table.get_selected_rows() == [0]
        assert table.get_checked_rows() == [2]
        assert table.get_cell_text_color(2, "Name") == "#ff0000"

        # Insert hidden row returns None
        assert table.insert_row(values=[p_a, "Hidden", 5]) == 0
        table.set_filter(lambda row: row[2] >= 20)
        assert table.insert_row(values=[p_a, "TooLow", 1]) is None

        # Updating cell to hide the row immediately removes it from visible view
        table.clear_filter()
        table.set_filter(lambda row: row[2] >= 20)
        target_id = table.get_row_id(0)
        table.update_cell(0, "Score", 5)
        assert table.get_display_row(target_id) is None

        # Per-cell colors prune on delete
        table.clear_filter()
        charlie_disp = table.get_display_row(0)
        assert charlie_disp is not None
        table.delete_rows(charlie_disp)
        assert 0 not in table._cell_text_colors
    finally:
        table.destroy()
        root.destroy()


def test_table_multi_image_columns_single_checkbox(tmp_path: Path) -> None:
    """Only the first visible image column draws and hit-tests the row checkbox."""
    p_a = tmp_path / "a.png"
    p_b = tmp_path / "b.png"
    Image.new("RGB", (60, 40), (40, 120, 220)).save(p_a)
    Image.new("RGB", (60, 40), (220, 120, 40)).save(p_b)

    root = ctk.CTk()
    root.geometry("700x360+9999+9999")
    root.deiconify()
    table = CTkTable(
        root,
        headers=["Name", "Primary", "Secondary"],
        values=[[f"Row {i}", p_a, p_b] for i in range(2)],
        column_types={"Primary": "image", "Secondary": "image"},
        column_widths={"Name": 100, "Primary": 140, "Secondary": 140},
        row_height=110,
        image_checkboxes=True,
    )
    try:
        table.pack(fill="both", expand=True)
        root.update()

        boxes = table._table_canvas.find_withtag("image_checkbox")
        assert len(boxes) == 2  # One checkbox per row, NOT two per row
        assert table._get_first_visible_image_column() == 1

        # Hiding Primary moves the checkbox cleanly onto Secondary
        table.configure(show_columns={"Primary": False})
        root.update()
        assert table._get_first_visible_image_column() == 2
        boxes = table._table_canvas.find_withtag("image_checkbox")
        assert len(boxes) == 2

        # Clearing the first visible image column clears the row's checkmark
        table.set_row_checked(0, True)
        assert table.is_row_checked(0) is True
        table.update_cell(0, "Secondary", None)
        assert table.is_row_checked(0) is False
    finally:
        table.destroy()
        root.destroy()


def test_table_data_store_exclusivity_and_reset_in_place() -> None:
    """CTkTable rejects data+values together and resets a shared store in place on configure(values=...)."""
    from ctkforge.data_store import CTkDataStore

    root = ctk.CTk()
    root.geometry("500x300+9999+9999")
    store = CTkDataStore([["a", 1], ["b", 2]], headers=["Name", "N"])

    with pytest.raises(ValueError, match="Cannot pass both"):
        CTkTable(root, data=store, values=[["x", 9]])

    table = CTkTable(root, data=store)
    try:
        with pytest.raises(ValueError, match="Cannot pass both"):
            table.configure(data=store, values=[["x", 9]])

        table.configure(values=[["only", 42]])
        assert table.cget("data") is store
        assert store.get_all() == [["only", 42]]
    finally:
        table.destroy()
        root.destroy()


def test_gallery_to_table_linking_and_1d_guard(tmp_path) -> None:
    """CTkTable links cleanly to a 2D CTkGallery and rejects a plain 1D photo gallery."""
    from PIL import Image

    from ctkforge import CTkGallery

    photo_a = tmp_path / "alpha.png"
    photo_b = tmp_path / "beta.png"
    Image.new("RGB", (24, 24), (200, 50, 50)).save(photo_a)
    Image.new("RGB", (24, 24), (50, 120, 220)).save(photo_b)

    root = ctk.CTk()
    root.geometry("700x400+9999+9999")
    gallery_1d = CTkGallery(root, items=[photo_a, photo_b])
    gallery_2d = CTkGallery(
        root,
        headers=["Photo", "Name", "Score"],
        items=[[photo_b, "Beta", 20], [photo_a, "Alpha", 10]],
        image_column="Photo",
        label_column="Name",
        checkboxes=True,
    )
    table: CTkTable | None = None
    try:
        with pytest.raises(ValueError, match="multi-column"):
            CTkTable(root, data=gallery_1d.cget("data"))

        table = CTkTable(
            root,
            data=gallery_2d.cget("data"),
            column_types={"Photo": "image"},
            sort_key={"Score": "int"},
            image_checkboxes=True,
        )
        assert table.cget("headers") == ["Photo", "Name", "Score"]
        assert table.total_count == 2

        # Rejecting a 1D gallery via configure(data=...) leaves existing table data intact
        with pytest.raises(ValueError, match="multi-column"):
            table.configure(data=gallery_1d.cget("data"))
        assert table.total_count == 2
        assert table.get_cell(0, "Name") == "Beta"

        # Live sync works both ways: tick & edit in table/gallery, filter & sort together
        gallery_2d.set_item_checked(1, True)
        assert table.is_row_checked(1) is True

        table.update_cell(0, "Name", "Beta Edited")
        assert gallery_2d.get_displayed_label(0) == "Beta Edited"

        table.sort_by("Score", ascending=True)
        assert [gallery_2d.get_displayed_label(i) for i in range(2)] == ["Alpha", "Beta Edited"]
        assert gallery_2d.get_checked_items() == [0]

        gallery_2d.set_checked_only(True)
        assert table.visible_count == 1
        assert table.get_cell(0, "Name") == "Alpha"
    finally:
        if table is not None:
            table.destroy()
        gallery_2d.destroy()
        gallery_1d.destroy()
        root.destroy()


def test_header_width_ignores_stale_header_canvas_width_and_binds_configure(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Header stretches to the body width even when header_canvas.winfo_width() lags behind."""
    root = ctk.CTk()
    root.geometry("760x320+9999+9999")
    table = CTkTable(
        root,
        headers=["A", "B", "Fill"],
        values=[["1", "2", "wide value"]],
        column_widths={"A": 80, "B": 80, "Fill": "fill"},
    )
    table.pack(fill="both", expand=True)
    try:
        root.update_idletasks()
        root.update()

        assert table._header_canvas.bind("<Configure>")

        body_w = table._table_canvas.winfo_width()
        stale_w = max(10, body_w // 2)
        monkeypatch.setattr(table._header_canvas, "winfo_width", lambda: stale_w)

        table._redraw_header()
        bbox = table._header_canvas.bbox("all")
        assert bbox is not None
        assert bbox[2] >= body_w
    finally:
        table.destroy()
        root.destroy()


if __name__ == "__main__":
    run_headless_tests()
    test_theme_color_pair_not_unpacked_as_columns()
    test_column_color_dict_styling()
    test_column_widths_flex_and_auto()
    test_show_headers_visibility()
    test_dictionary_and_partial_headers()
    test_copy_selection_asymmetric_column_and_row_lengths()
    test_cross_mode_selection_inspection()
    test_ctrl_c_shortcut_and_clipboard()
    test_show_columns_visibility_and_interaction()
    test_named_header_keys_scoped_attributes()
    test_keyboard_navigation_and_shortcuts()
    test_divider_drag_resizes_column_left_of_divider()
    test_scroll_wheel_scrollbars_and_clamping()
    test_style_reconfigure_theme_defaults_and_appearance_mode()
    test_individual_cell_text_colors()
    test_column_formatters()
