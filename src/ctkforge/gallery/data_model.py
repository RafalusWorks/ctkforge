"""Stores gallery items, tracks permanent item IDs, and manages checkbox state."""

from collections.abc import Sequence
from typing import Any

from ctkforge.thumbnail_cache import parse_image_cell

__all__ = ["GalleryDataModel"]


class GalleryDataModel:
    """Owns the flat gallery item list, permanent item IDs, and checked item state."""

    def __init__(self, items: Sequence[Any] | None = None) -> None:
        """Initialize the model with an optional sequence of image items."""
        self._items: list[Any] = list(items) if items is not None else []
        self._item_ids: list[int] = list(range(len(self._items)))
        self._next_item_id: int = len(self._items)
        self._checked_ids: set[int] = set()

    @property
    def items(self) -> list[Any]:
        """Return the underlying item list."""
        return self._items

    @property
    def item_count(self) -> int:
        """Return the total number of items in the gallery."""
        return len(self._items)

    def reset_items(self, new_items: Sequence[Any] | None) -> None:
        """Replace all items, regenerate item IDs from zero, and clear checkmarks."""
        self._items = list(new_items) if new_items is not None else []
        self._item_ids = list(range(len(self._items)))
        self._next_item_id = len(self._items)
        self._checked_ids.clear()

    def get_item(self, display_index: int) -> Any:
        """Return the item stored at display_index."""
        self._validate_display_index(display_index)
        return self._items[display_index]

    def get_all_items(self) -> list[Any]:
        """Return a shallow copy of all items in visual display order."""
        return list(self._items)

    def get_item_id(self, display_index: int) -> int:
        """Return the permanent item ID for the card at display_index."""
        self._validate_display_index(display_index)
        return self._item_ids[display_index]

    def get_display_item(self, item_id: int) -> int:
        """Translate a permanent item ID into its current display position."""
        try:
            return self._item_ids.index(item_id)
        except ValueError as err:
            raise IndexError(f"Item ID {item_id} not found in active gallery") from err

    def get_item_by_id(self, item_id: int) -> Any:
        """Return the item value matching the given permanent item ID."""
        return self._items[self.get_display_item(item_id)]

    def insert_item(self, display_index: int | None, item: Any = None) -> tuple[int, int]:
        """Insert an item at display_index (or append if None) and return (position, item_id)."""
        new_item_id = self._next_item_id
        self._next_item_id += 1

        if display_index is None or display_index >= len(self._items):
            insert_pos = len(self._items)
            self._items.append(item)
            self._item_ids.append(new_item_id)
        else:
            insert_pos = max(0, display_index)
            self._items.insert(insert_pos, item)
            self._item_ids.insert(insert_pos, new_item_id)

        return insert_pos, new_item_id

    def update_item(self, display_index: int, item: Any) -> int:
        """Replace an item in place while keeping its permanent ID, returning that ID."""
        self._validate_display_index(display_index)
        item_id = self._item_ids[display_index]
        self._items[display_index] = item
        if parse_image_cell(item)[0] is None:
            self._checked_ids.discard(item_id)
        return item_id

    def delete_items(self, display_indexes: int | Sequence[int] | set[int]) -> set[int]:
        """Delete one or more items by display position and return the valid deleted positions."""
        targets = {display_indexes} if isinstance(display_indexes, int) else set(display_indexes)
        valid_targets = {idx for idx in targets if 0 <= idx < len(self._items)}
        if not valid_targets:
            return set()

        kept_items: list[Any] = []
        kept_ids: list[int] = []
        for idx, (item, item_id) in enumerate(zip(self._items, self._item_ids, strict=True)):
            if idx in valid_targets:
                self._checked_ids.discard(item_id)
            else:
                kept_items.append(item)
                kept_ids.append(item_id)

        self._items = kept_items
        self._item_ids = kept_ids
        return valid_targets

    def is_id_checked(self, item_id: int) -> bool:
        """Return whether the item with the given permanent ID is checked."""
        return item_id in self._checked_ids

    def is_item_checked(self, display_index: int) -> bool:
        """Return whether the card at display_index is checked."""
        return self.get_item_id(display_index) in self._checked_ids

    def set_item_checked(self, display_index: int, checked: bool) -> int:
        """Set the checked state of the card at display_index and return its permanent ID."""
        item_id = self.get_item_id(display_index)
        if checked:
            self._checked_ids.add(item_id)
        else:
            self._checked_ids.discard(item_id)
        return item_id

    def toggle_item_checked(self, display_index: int) -> tuple[bool, int]:
        """Flip the checked state of the card at display_index and return (new_state, item_id)."""
        new_state = not self.is_item_checked(display_index)
        item_id = self.set_item_checked(display_index, new_state)
        return new_state, item_id

    def get_checked_items(self) -> list[int]:
        """Return checked display positions in current visual order."""
        return [idx for idx, item_id in enumerate(self._item_ids) if item_id in self._checked_ids]

    def clear_checked_items(self) -> None:
        """Uncheck every card in the gallery."""
        self._checked_ids.clear()

    def _validate_display_index(self, display_index: int) -> None:
        """Raise IndexError when display_index falls outside the active item list."""
        if not (0 <= display_index < len(self._items)):
            raise IndexError(f"Item index {display_index} out of range [0, {len(self._items)})")
