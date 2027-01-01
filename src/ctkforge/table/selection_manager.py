"""Calculates cell and row selections from clicks, tracks keyboard navigation, and exports text for copying.

Handles single, multiple, and range selections using mouse clicks and arrow keys.
Formats selected cells into tab-separated text ready for the clipboard.
"""

from collections.abc import Callable, Sequence
from typing import Any, Literal

from ctkforge.data_store import CTkDataStore


class SelectionManager:
    """Manages active cell and row selections, keyboard focus anchors, and TSV export."""

    def __init__(
        self,
        target: Literal["row", "cell"] = "row",
        mode: Literal["single", "multiple", "none"] = "single",
    ) -> None:
        """Initialize selection state, target mode, and focus tracking.

        Raises:
            ValueError: If ``target`` or ``mode`` is invalid.
        """
        self._selected_rows: set[int] = set()
        self._selected_cells: set[tuple[int, int]] = set()

        self._focused_row: int | None = None
        self._focused_col: int | None = None
        self._anchor_row: int | None = None
        self._anchor_col: int | None = None

        self.set_target(target)
        self.set_mode(mode)

    @property
    def target(self) -> Literal["row", "cell"]:
        """Return active selection target ('row' or 'cell')."""
        return self._target

    def set_target(self, target: Literal["row", "cell"]) -> None:
        """Switch between 'row' and 'cell' selection targets, clearing the current selection and focus.

        Raises:
            ValueError: If ``target`` is not 'row' or 'cell'.
        """
        if target not in ("row", "cell"):
            raise ValueError(f"Invalid selection_target '{target}'; expected 'row' or 'cell'")
        self._target: Literal["row", "cell"] = target
        self.clear()

    @property
    def mode(self) -> Literal["single", "multiple", "none"]:
        """Return active selection mode ('single', 'multiple', 'none')."""
        return self._mode

    def set_mode(self, mode: Literal["single", "multiple", "none"]) -> None:
        """Switch selection mode between 'single', 'multiple', and 'none'.

        Clears selection when set to 'none', and trims multi-row selections down to
        one row when switching to 'single'.

        Raises:
            ValueError: If ``mode`` is not 'single', 'multiple', or 'none'.
        """
        if mode not in ("single", "multiple", "none"):
            raise ValueError(f"Invalid selection_mode '{mode}'; expected 'single', 'multiple', or 'none'")
        self._mode: Literal["single", "multiple", "none"] = mode
        if mode == "none":
            self.clear()
        elif mode == "single" and len(self._selected_rows) > 1:
            first_row = next(iter(self._selected_rows))
            self._selected_rows = {first_row}

    @property
    def selected_rows(self) -> set[int]:
        """Return current set of selected display row indexes."""
        return self._selected_rows

    @property
    def selected_cells(self) -> set[tuple[int, int]]:
        """Return current set of selected (row, column) tuples."""
        return self._selected_cells

    def get_selected_rows(self) -> list[int]:
        """Return sorted display row indexes for selected rows or rows containing selected cells."""
        rows = set(self._selected_rows)
        for row_idx, _ in self._selected_cells:
            rows.add(row_idx)
        return sorted(rows)

    def get_selected_cells(self, visible_cols: Sequence[int]) -> list[tuple[int, int]]:
        """Return sorted (row, column) coordinates for selected cells or visible cells of selected rows."""
        cells = set(self._selected_cells)
        for row_idx in self._selected_rows:
            for col_idx in visible_cols:
                cells.add((row_idx, col_idx))
        return sorted(cells)

    @property
    def focused_row(self) -> int | None:
        """Return the current display row holding keyboard focus."""
        return self._focused_row

    @focused_row.setter
    def focused_row(self, row: int | None) -> None:
        """Set the current display row holding keyboard focus."""
        self._focused_row = row

    @property
    def focused_col(self) -> int | None:
        """Return the current column index holding keyboard focus."""
        return self._focused_col

    @focused_col.setter
    def focused_col(self, col: int | None) -> None:
        """Set the current column index holding keyboard focus."""
        self._focused_col = col

    def clear(self) -> None:
        """Clear all highlighted rows, cells, and keyboard focus outlines."""
        self._selected_rows.clear()
        self._selected_cells.clear()
        self._focused_row = None
        self._focused_col = None
        self._anchor_row = None
        self._anchor_col = None

    def apply_click(
        self,
        row: int,
        col: int,
        is_ctrl: bool = False,
        is_shift: bool = False,
    ) -> None:
        """Update selection and focus for a click (no-op when mode is 'none').

        In 'multiple' mode, ``is_ctrl`` toggles the clicked item and ``is_shift``
        selects a range or cell box from the anchor.
        """
        if self._mode == "none":
            return

        self._focused_row = row
        self._focused_col = col

        if self._target == "row":
            self._apply_row_click(row, is_ctrl=is_ctrl, is_shift=is_shift)
        else:
            self._apply_cell_click(row, col, is_ctrl=is_ctrl, is_shift=is_shift)

    def _apply_row_click(self, row: int, is_ctrl: bool, is_shift: bool) -> None:
        if self._mode == "single" or not (is_ctrl or is_shift):
            self._selected_rows = {row}
            self._anchor_row = row
            return

        if self._mode == "multiple":
            if is_ctrl:
                if row in self._selected_rows:
                    self._selected_rows.remove(row)
                else:
                    self._selected_rows.add(row)
                self._anchor_row = row
            elif is_shift and self._anchor_row is not None:
                start_row = min(self._anchor_row, row)
                end_row = max(self._anchor_row, row)
                self._selected_rows = set(range(start_row, end_row + 1))

    def _apply_cell_click(self, row: int, col: int, is_ctrl: bool, is_shift: bool) -> None:
        cell = (row, col)
        if self._mode == "single" or not (is_ctrl or is_shift):
            self._selected_cells = {cell}
            self._anchor_row = row
            self._anchor_col = col
            return

        if self._mode == "multiple":
            if is_ctrl:
                if cell in self._selected_cells:
                    self._selected_cells.remove(cell)
                else:
                    self._selected_cells.add(cell)
                self._anchor_row = row
                self._anchor_col = col
            elif is_shift and self._anchor_row is not None and self._anchor_col is not None:
                r_low = min(self._anchor_row, row)
                r_high = max(self._anchor_row, row)
                c_low = min(self._anchor_col, col)
                c_high = max(self._anchor_col, col)

                cells: set[tuple[int, int]] = set()
                for r in range(r_low, r_high + 1):
                    for c in range(c_low, c_high + 1):
                        cells.add((r, c))
                self._selected_cells = cells

    def navigate(
        self,
        delta_row: int,
        delta_col: int,
        total_rows: int,
        total_cols: int,
        is_shift: bool = False,
    ) -> tuple[int, int]:
        """Move keyboard focus by (delta_row, delta_col), clamped to bounds, and return the new (row, col).

        Returns ``(0, 0)`` without changing selection when ``total_rows`` or
        ``total_cols`` is 0. Starts at ``(0, 0)`` when nothing is focused, and
        ignores ``is_shift`` unless mode is 'multiple'.
        """
        if total_rows == 0 or total_cols == 0:
            return 0, 0

        if self._focused_row is None:
            new_r = 0
            new_c = 0
        else:
            new_r = max(0, min(total_rows - 1, self._focused_row + delta_row))
            cur_c = self._focused_col if self._focused_col is not None else 0
            new_c = max(0, min(total_cols - 1, cur_c + delta_col))

        use_shift = is_shift and self._mode == "multiple"
        self.apply_click(new_r, new_c, is_ctrl=False, is_shift=use_shift)
        return new_r, new_c

    def select_all(self, total_rows: int, visible_cols: Sequence[int]) -> None:
        """Select all rows or all visible cells (no-op unless mode is 'multiple')."""
        if self._mode != "multiple":
            return

        if self._target == "row":
            self._selected_rows = set(range(total_rows))
        else:
            all_cells: set[tuple[int, int]] = set()
            for r in range(total_rows):
                for c in visible_cols:
                    all_cells.add((r, c))
            self._selected_cells = all_cells

    def select_row(self, row_index: int, total_rows: int) -> bool:
        """Select a single row by display index; returns False without changing state outside 'row' target or when mode is 'none'.

        Raises:
            IndexError: If ``row_index`` is outside ``[0, total_rows)``.
        """
        if not (0 <= row_index < total_rows):
            raise IndexError(f"Row index {row_index} out of range [0, {total_rows})")

        if self._target != "row" or self._mode == "none":
            return False
        if self._mode == "single":
            self._selected_rows = {row_index}
        else:
            self._selected_rows.add(row_index)
        self._focused_row = row_index
        return True

    def deselect_row(self, row_index: int) -> bool:
        """Remove a row from the current selection. Returns False outside 'row' target mode."""
        if self._target != "row":
            return False
        self._selected_rows.discard(row_index)
        return True

    def select_cell(self, row_index: int, col_index: int, total_rows: int, total_cols: int) -> bool:
        """Select a single cell by display coordinates; returns False without changing state outside 'cell' target or when mode is 'none'.

        Raises:
            IndexError: If ``row_index`` or ``col_index`` is out of range.
        """
        if not (0 <= row_index < total_rows):
            raise IndexError(f"Row index {row_index} out of range [0, {total_rows})")
        if not (0 <= col_index < total_cols):
            raise IndexError(f"Column index {col_index} out of range [0, {total_cols})")

        if self._target != "cell" or self._mode == "none":
            return False
        cell = (row_index, col_index)
        if self._mode == "single":
            self._selected_cells = {cell}
        else:
            self._selected_cells.add(cell)
        self._focused_row = row_index
        self._focused_col = col_index
        return True

    def deselect_cell(self, row_index: int, col_index: int) -> bool:
        """Remove a cell from the current selection. Returns False outside 'cell' target mode."""
        if self._target != "cell":
            return False
        self._selected_cells.discard((row_index, col_index))
        return True

    def adjust_indexes_after_insert(self, insert_display_pos: int) -> None:
        """Shift selected row and cell positions down when a new row is inserted."""
        if self._selected_rows:
            self._selected_rows = {r + 1 if r >= insert_display_pos else r for r in self._selected_rows}
        if self._selected_cells:
            self._selected_cells = {(r + 1, c) if r >= insert_display_pos else (r, c) for r, c in self._selected_cells}
        if self._focused_row is not None and self._focused_row >= insert_display_pos:
            self._focused_row += 1
        if self._anchor_row is not None and self._anchor_row >= insert_display_pos:
            self._anchor_row += 1

    def adjust_indexes_after_delete(self, deleted_display_targets: set[int], new_total_rows: int) -> None:
        """Shift selected row and cell positions up after rows are deleted, clamping deleted focus/anchor to the last remaining row (or None if empty)."""
        self._selected_rows.difference_update(deleted_display_targets)

        # Build clean index mapping in a single pass instead of looping set rebuilds
        new_row_map: dict[int, int] = {}
        offset = 0
        max_idx = max(max(deleted_display_targets, default=0), new_total_rows + len(deleted_display_targets))
        for old_idx in range(max_idx + 1):
            if old_idx in deleted_display_targets:
                offset += 1
            else:
                new_row_map[old_idx] = old_idx - offset

        self._selected_rows = {new_row_map[r] for r in self._selected_rows if r in new_row_map}

        new_cells: set[tuple[int, int]] = set()
        for r, c in self._selected_cells:
            if r not in deleted_display_targets and r in new_row_map:
                new_cells.add((new_row_map[r], c))
        self._selected_cells = new_cells

        if self._focused_row is not None:
            if self._focused_row in deleted_display_targets:
                self._focused_row = min(self._focused_row, new_total_rows - 1) if new_total_rows > 0 else None
            elif self._focused_row in new_row_map:
                self._focused_row = new_row_map[self._focused_row]

        if self._anchor_row is not None:
            if self._anchor_row in deleted_display_targets:
                self._anchor_row = min(self._anchor_row, new_total_rows - 1) if new_total_rows > 0 else None
            elif self._anchor_row in new_row_map:
                self._anchor_row = new_row_map[self._anchor_row]

    def remap_rows(
        self,
        old_view_ids: Sequence[int],
        new_view_ids: Sequence[int],
        *,
        snap_removed_focus: bool = False,
    ) -> bool:
        """Remap selected rows, cells, focus, and anchor by permanent row ID.

        When ``snap_removed_focus`` is True, a removed focus or anchor clamps to the
        last visible row instead of being cleared to None.

        Returns:
            True if the visible selection indexes changed.
        """
        new_id_to_pos = {rid: idx for idx, rid in enumerate(new_view_ids)}

        def _map_row(old_row: int) -> int | None:
            if 0 <= old_row < len(old_view_ids):
                return new_id_to_pos.get(old_view_ids[old_row])
            return None

        old_rows = self._selected_rows
        old_cells = self._selected_cells

        new_rows = {mapped for r in old_rows if (mapped := _map_row(r)) is not None}
        new_cells = {(mapped, c) for r, c in old_cells if (mapped := _map_row(r)) is not None}

        self._selected_rows = new_rows
        self._selected_cells = new_cells

        if self._focused_row is not None:
            mapped_focus = _map_row(self._focused_row)
            if mapped_focus is not None:
                self._focused_row = mapped_focus
            elif snap_removed_focus and new_view_ids:
                self._focused_row = min(self._focused_row, len(new_view_ids) - 1)
            else:
                self._focused_row = None
                self._focused_col = None

        if self._anchor_row is not None:
            mapped_anchor = _map_row(self._anchor_row)
            if mapped_anchor is not None:
                self._anchor_row = mapped_anchor
            elif snap_removed_focus and new_view_ids:
                self._anchor_row = min(self._anchor_row, len(new_view_ids) - 1)
            else:
                self._anchor_row = None
                self._anchor_col = None

        return (new_rows != old_rows) or (new_cells != old_cells)

    def export_tsv(
        self,
        data_store: CTkDataStore,
        visible_cols: Sequence[int],
        format_cell: Callable[[int, Any], str] | None = None,
    ) -> str:
        """Format visible selected rows or cells as tab-separated text for the clipboard.

        Returns '' when ``visible_cols`` is empty or nothing is selected or focused.
        Falls back to the single focused cell when no rows or cells are selected,
        and excludes hidden columns from cell selections.
        """
        if not visible_cols:
            return ""

        visible_set = set(visible_cols)
        lines: list[str] = []
        row_count = data_store.visible_count

        def _format_cell_at(display_row: int, col_idx: int) -> str:
            try:
                val = data_store.get_cell(display_row, col_idx)
            except IndexError:
                return ""
            if format_cell is not None:
                return format_cell(col_idx, val)
            return str(val)

        if self._target == "row" and self._selected_rows:
            for display_row in sorted(self._selected_rows):
                if display_row < row_count:
                    lines.append("\t".join(_format_cell_at(display_row, col_idx) for col_idx in visible_cols))
        elif self._selected_cells:
            grouped: dict[int, list[int]] = {}
            for display_row, col_idx in self._selected_cells:
                if display_row < row_count and col_idx in visible_set:
                    grouped.setdefault(display_row, []).append(col_idx)

            for display_row in sorted(grouped):
                cols = sorted(grouped[display_row])
                lines.append("\t".join(_format_cell_at(display_row, col_idx) for col_idx in cols))
        elif (
            self._focused_row is not None
            and self._focused_col is not None
            and self._focused_row < row_count
            and self._focused_col in visible_set
        ):
            lines.append(_format_cell_at(self._focused_row, self._focused_col))

        return "\n".join(lines)
