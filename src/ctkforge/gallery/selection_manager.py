"""Tracks selected gallery items, focus position, and Shift-click range anchors."""

from collections.abc import Sequence
from typing import Literal

__all__ = ["GallerySelectionManager"]


class GallerySelectionManager:
    """Manages active gallery card selection and keyboard focus state."""

    def __init__(self, mode: Literal["single", "multiple", "none"] = "single") -> None:
        """Initialize empty selection state with the given selection mode.

        Raises:
            ValueError: If mode is not 'single', 'multiple', or 'none'.
        """
        self._selected_items: set[int] = set()
        self._focused_item: int | None = None
        self._anchor_item: int | None = None
        self._mode: Literal["single", "multiple", "none"] = "single"
        self.set_mode(mode)

    @property
    def mode(self) -> Literal["single", "multiple", "none"]:
        """Return active selection mode ('single', 'multiple', or 'none')."""
        return self._mode

    def set_mode(self, mode: Literal["single", "multiple", "none"]) -> None:
        """Change selection mode and trim or clear existing selections if needed.

        'none' clears selection, focus, and range anchor. 'single' keeps only the
        lowest selected index when multiple items were selected.

        Raises:
            ValueError: If mode is not 'single', 'multiple', or 'none'.
        """
        if mode not in ("single", "multiple", "none"):
            raise ValueError(f"Invalid selection_mode '{mode}'; expected 'single', 'multiple', or 'none'")
        self._mode = mode
        if mode == "none":
            self.clear()
        elif mode == "single" and len(self._selected_items) > 1:
            first_item = min(self._selected_items)
            self._selected_items = {first_item}

    @property
    def selected_items(self) -> set[int]:
        """Return the set of currently selected display item indexes."""
        return self._selected_items

    @property
    def focused_item(self) -> int | None:
        """Return the display item index currently holding keyboard focus."""
        return self._focused_item

    @focused_item.setter
    def focused_item(self, index: int | None) -> None:
        """Set the display item index holding keyboard focus."""
        self._focused_item = index

    def clear(self) -> None:
        """Clear all selected items, focus state, and range anchor."""
        self._selected_items.clear()
        self._focused_item = None
        self._anchor_item = None

    def apply_click(
        self,
        index: int,
        *,
        is_ctrl: bool = False,
        is_shift: bool = False,
    ) -> None:
        """Update selection and focus after clicking or navigating to index.

        Does nothing in 'none' mode. In 'single' mode, modifier flags are ignored.
        In 'multiple' mode, is_ctrl takes priority over is_shift when both are True;
        is_shift without a prior anchor selects only index.
        """
        if self._mode == "none":
            return

        self._focused_item = index

        if self._mode == "single" or not (is_ctrl or is_shift):
            self._selected_items = {index}
            self._anchor_item = index
            return

        if is_ctrl:
            if index in self._selected_items:
                self._selected_items.remove(index)
            else:
                self._selected_items.add(index)
            self._anchor_item = index
            return

        if is_shift:
            if self._anchor_item is None:
                self._selected_items = {index}
                self._anchor_item = index
            else:
                start_idx = min(self._anchor_item, index)
                end_idx = max(self._anchor_item, index)
                self._selected_items = set(range(start_idx, end_idx + 1))

    def select_item(self, index: int, total_items: int) -> None:
        """Select the item at index according to the active selection mode.

        Validates index even in 'none' mode, then does nothing in 'none' mode.
        In 'single' and 'multiple' modes, also moves focused_item and range anchor to index.

        Raises:
            IndexError: If index is outside [0, total_items).
        """
        if not (0 <= index < total_items):
            raise IndexError(f"Item index {index} out of range [0, {total_items})")
        if self._mode == "none":
            return
        if self._mode == "single":
            self._selected_items = {index}
        else:
            self._selected_items.add(index)
        self._focused_item = index
        self._anchor_item = index

    def deselect_item(self, index: int) -> None:
        """Remove index from the active selection.

        Does nothing if index is not selected. Leaves focus and range anchor unchanged.
        """
        self._selected_items.discard(index)

    def select_all(self, total_items: int) -> None:
        """Select every item in 'multiple' mode; does nothing in other modes."""
        if self._mode != "multiple":
            return
        self._selected_items = set(range(total_items))

    def remap_items(
        self,
        old_view_ids: Sequence[int],
        new_view_ids: Sequence[int],
        *,
        snap_removed_focus: bool = False,
    ) -> bool:
        """Remap selected items, focus, and anchor by permanent item ID.

        Args:
            snap_removed_focus: When True and new_view_ids is non-empty, clamps a
                removed focus or anchor to the nearest surviving index instead of None.

        Returns:
            True when the visible selection indexes changed.
        """
        new_id_to_pos = {rid: idx for idx, rid in enumerate(new_view_ids)}

        def _map_index(old_index: int) -> int | None:
            if 0 <= old_index < len(old_view_ids):
                return new_id_to_pos.get(old_view_ids[old_index])
            return None

        old_items = self._selected_items
        new_items = {mapped for idx in old_items if (mapped := _map_index(idx)) is not None}
        self._selected_items = new_items

        if self._focused_item is not None:
            mapped_focus = _map_index(self._focused_item)
            if mapped_focus is not None:
                self._focused_item = mapped_focus
            elif snap_removed_focus and new_view_ids:
                self._focused_item = min(self._focused_item, len(new_view_ids) - 1)
            else:
                self._focused_item = None

        if self._anchor_item is not None:
            mapped_anchor = _map_index(self._anchor_item)
            if mapped_anchor is not None:
                self._anchor_item = mapped_anchor
            elif snap_removed_focus and new_view_ids:
                self._anchor_item = min(self._anchor_item, len(new_view_ids) - 1)
            else:
                self._anchor_item = None

        return new_items != old_items

    def adjust_indexes_after_insert(self, insert_pos: int) -> None:
        """Shift selected, focused, and anchor positions forward after an insertion."""
        if self._selected_items:
            self._selected_items = {idx + 1 if idx >= insert_pos else idx for idx in self._selected_items}
        if self._focused_item is not None and self._focused_item >= insert_pos:
            self._focused_item += 1
        if self._anchor_item is not None and self._anchor_item >= insert_pos:
            self._anchor_item += 1

    def adjust_indexes_after_delete(self, deleted_targets: set[int], new_total: int) -> None:
        """Shift selected, focused, and anchor positions up after deleting items.

        When the focused or anchor item is deleted, clamps it to
        min(old_index, new_total - 1), or sets it to None when new_total == 0.
        """
        self._selected_items.difference_update(deleted_targets)

        new_index_map: dict[int, int] = {}
        offset = 0
        max_idx = max(max(deleted_targets, default=0), new_total + len(deleted_targets))
        for old_idx in range(max_idx + 1):
            if old_idx in deleted_targets:
                offset += 1
            else:
                new_index_map[old_idx] = old_idx - offset

        self._selected_items = {new_index_map[idx] for idx in self._selected_items if idx in new_index_map}

        if self._focused_item is not None:
            if self._focused_item in deleted_targets:
                self._focused_item = min(self._focused_item, new_total - 1) if new_total > 0 else None
            elif self._focused_item in new_index_map:
                self._focused_item = new_index_map[self._focused_item]

        if self._anchor_item is not None:
            if self._anchor_item in deleted_targets:
                self._anchor_item = min(self._anchor_item, new_total - 1) if new_total > 0 else None
            elif self._anchor_item in new_index_map:
                self._anchor_item = new_index_map[self._anchor_item]
