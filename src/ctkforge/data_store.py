"""Shared non-visual record, filter, sort, and checkmark store for CTkTable and CTkGallery.

Holds untouched original records with permanent sequential integer IDs, stores one
checkmark per record ID outside the user records, and layers live filtering and
sorting on top without modifying stored order.
"""

import re
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Final, Literal

from ctkforge.thumbnail_cache import extract_image_sort_key, parse_image_cell

type SortKey = Literal["str", "int", "float", "iso_date"] | Callable[[Any], Any]
type StoreChangeKind = Literal[
    "reset",
    "filter",
    "sort",
    "commit_sort",
    "insert",
    "update",
    "delete",
    "check",
    "headers",
]

_VALID_SORT_KEYS: Final[frozenset[str]] = frozenset({"str", "int", "float", "iso_date"})
_INT_PATTERN: Final[re.Pattern[str]] = re.compile(r"-?\d[\d,]*")
_FLOAT_PATTERN: Final[re.Pattern[str]] = re.compile(r"-?(?:\d[\d,]*(?:\.\d+)?|\.\d+)")
_SORT_KEY_ERRORS: Final[tuple[type[Exception], ...]] = (
    ValueError,
    TypeError,
    KeyError,
    IndexError,
    AttributeError,
    ZeroDivisionError,
    OSError,
)

__all__ = [
    "CTkDataStore",
    "SortKey",
    "StoreChangeEvent",
    "StoreChangeKind",
    "default_1d_image_sort_key",
]


@dataclass(slots=True, kw_only=True)
class StoreChangeEvent:
    """Describes one change made to a CTkDataStore so attached views can stay in sync."""

    kind: StoreChangeKind
    source: Any = None
    deleted_ids: frozenset[int] = frozenset()
    old_view_ids: tuple[int, ...] = ()
    new_view_ids: tuple[int, ...] = ()


def default_1d_image_sort_key(item: Any) -> str:
    """Return lowercase label or filename for sorting 1D gallery items."""
    path, explicit_label = parse_image_cell(item)
    if path is None:
        return ""
    name = explicit_label if explicit_label else Path(path).name
    return name.lower()


def _is_blank_1d_image(item: Any) -> bool:
    """Return True when a 1D gallery item has no image path."""
    return parse_image_cell(item)[0] is None


def _is_default_1d_sort_target(target: int | Callable[[Any], Any] | None) -> bool:
    """Return True when target is the built-in 1D gallery sort key."""
    return target is default_1d_image_sort_key


class CTkDataStore:
    """Stores original records, permanent IDs, checkmarks, live filter rules, and live sort rules.

    Multiple widgets (for example a CTkTable and a CTkGallery) can attach to the same
    store so edits, deletions, ticks, filters, and sorting stay in sync across views.
    """

    def __init__(
        self,
        records: Sequence[Any] | None = None,
        *,
        headers: Sequence[str] | None = None,
        sort_key: SortKey | dict[int | str, SortKey] | None = None,
        filter: Callable[[Any], bool] | None = None,
        checked_only: bool = False,
        on_change: Callable[[StoreChangeEvent], None] | None = None,
        is_tabular: bool | None = None,
    ) -> None:
        """Create a data store for either 1D photo lists or 2D table rows."""
        self._headers: list[str] | None = [str(h) for h in headers] if headers is not None else None
        self._is_tabular: bool = self._infer_is_tabular(records, self._headers, is_tabular)

        self._records: list[Any] = self._copy_input_records(records, self._is_tabular)
        self._record_ids: list[int] = list(range(len(self._records)))
        self._id_to_storage: dict[int, int] = {rid: idx for idx, rid in enumerate(self._record_ids)}
        self._next_record_id: int = len(self._records)
        self._checked_ids: set[int] = set()

        self._filter_fn: Callable[[Any], bool] | None = filter if callable(filter) else None
        self._checked_only: bool = bool(checked_only)
        self._sort_target: int | Callable[[Any], Any] | None = None
        self._sort_ascending: bool = True

        self._view_indexes: list[int] = []
        self._storage_to_view: dict[int, int] = {}

        self._raw_sort_key: SortKey | dict[int | str, SortKey] | None = sort_key
        self._sort_key_default: SortKey = "str"
        self._sort_key_cols: dict[int, SortKey] = {}
        self._image_col_predicates: list[Callable[[int], bool]] = []
        self._listeners: list[Callable[[StoreChangeEvent], None]] = []

        if callable(on_change):
            self._listeners.append(on_change)

        self.set_sort_key_rules(sort_key)
        self._rebuild_view()

    # -------------------------------------------------------------------------
    # Read-Only Properties
    # -------------------------------------------------------------------------

    @property
    def records(self) -> list[Any]:
        """Return the underlying stored records list in baseline order."""
        return self._records

    @property
    def headers(self) -> list[str] | None:
        """Return the column headers list, or None if no headers are defined."""
        return list(self._headers) if self._headers is not None else None

    @property
    def is_tabular(self) -> bool:
        """Return True when the store holds 2D row records."""
        return self._is_tabular

    @property
    def visible_count(self) -> int:
        """Return how many records are currently visible after filtering."""
        return len(self._view_indexes)

    @property
    def total_count(self) -> int:
        """Return the total number of stored records, including hidden ones."""
        return len(self._records)

    @property
    def sort_column(self) -> int | None:
        """Return the active sorted column index, or None if unsorted or sorted by a callable."""
        return self._sort_target if isinstance(self._sort_target, int) else None

    @property
    def sort_target(self) -> int | Callable[[Any], Any] | None:
        """Return the active sort target (column index, callable, or None)."""
        return self._sort_target

    @property
    def sort_ascending(self) -> bool:
        """Return True when sorting ascending, False when descending."""
        return self._sort_ascending

    @property
    def checked_only(self) -> bool:
        """Return True when only checked records are allowed through the filter."""
        return self._checked_only

    @property
    def sort_key(self) -> dict[str | int, SortKey]:
        """Return the active sort key rules as a dict including 'default'."""
        result: dict[str | int, SortKey] = {"default": self._sort_key_default}
        result.update(self._sort_key_cols)
        return result

    # -------------------------------------------------------------------------
    # Subscriptions & Image Column Hooks
    # -------------------------------------------------------------------------

    def subscribe(self, callback: Callable[[StoreChangeEvent], None]) -> None:
        """Register a listener called whenever the store changes."""
        if callable(callback) and callback not in self._listeners:
            self._listeners.append(callback)

    def unsubscribe(self, callback: Callable[[StoreChangeEvent], None]) -> None:
        """Remove a previously registered change listener."""
        if callback in self._listeners:
            self._listeners.remove(callback)

    def register_image_column_predicate(self, predicate: Callable[[int], bool]) -> None:
        """Register a check telling the store which columns hold images for default filename sorting."""
        if callable(predicate) and predicate not in self._image_col_predicates:
            self._image_col_predicates.append(predicate)

    def unregister_image_column_predicate(self, predicate: Callable[[int], bool]) -> None:
        """Remove a previously registered image-column check."""
        if predicate in self._image_col_predicates:
            self._image_col_predicates.remove(predicate)

    # -------------------------------------------------------------------------
    # Headers & Sort Key Rules
    # -------------------------------------------------------------------------

    def set_headers(self, headers: Sequence[str] | None, *, source: Any = None) -> None:
        """Update stored column headers and re-resolve any header-named sort key rules."""
        self._headers = [str(h) for h in headers] if headers is not None else None
        if self._headers is not None and not self._records:
            self._is_tabular = True
        self.set_sort_key_rules(self._raw_sort_key)
        self._emit(StoreChangeEvent(kind="headers", source=source))

    def resolve_column_index(self, col: int | str) -> int | None:
        """Turn a column index or header title into a zero-based integer index, or None if not found."""
        if isinstance(col, int) and not isinstance(col, bool):
            return col if col >= 0 else None
        if isinstance(col, str):
            if self._headers is not None and col in self._headers:
                return self._headers.index(col)
            try:
                idx = int(col)
            except ValueError:
                return None
            return idx if idx >= 0 else None
        return None

    def set_sort_key_rules(self, rules: SortKey | dict[int | str, SortKey] | None) -> None:
        """Replace column sorting rules with a single key, a per-column dict, or None ('str')."""
        self._raw_sort_key = dict(rules) if isinstance(rules, dict) else rules
        self._sort_key_default = "str"
        self._sort_key_cols.clear()
        if rules is None:
            return
        if callable(rules):
            self._sort_key_default = rules
            return
        if isinstance(rules, str):
            key = rules.lower()
            if key in _VALID_SORT_KEYS:
                self._sort_key_default = key  # type: ignore[assignment]
            return
        if isinstance(rules, dict):
            if "default" in rules:
                val = rules["default"]
                if callable(val):
                    self._sort_key_default = val
                elif isinstance(val, str) and val.lower() in _VALID_SORT_KEYS:
                    self._sort_key_default = val.lower()  # type: ignore[assignment]
            for col_key, key_val in rules.items():
                if str(col_key).lower() == "default":
                    continue
                col_idx = self.resolve_column_index(col_key)
                if col_idx is None:
                    continue
                if callable(key_val):
                    self._sort_key_cols[col_idx] = key_val
                elif isinstance(key_val, str) and key_val.lower() in _VALID_SORT_KEYS:
                    self._sort_key_cols[col_idx] = key_val.lower()  # type: ignore[assignment]

    # -------------------------------------------------------------------------
    # Reset & Read Access
    # -------------------------------------------------------------------------

    def reset(
        self,
        records: Sequence[Any] | None = None,
        *,
        is_tabular: bool | None = None,
        source: Any = None,
    ) -> None:
        """Replace all stored records, restart permanent IDs at zero, and clear ticks, filter, and sort."""
        old_view_ids = self.get_view_ids()
        if is_tabular is not None:
            self._is_tabular = bool(is_tabular)
        self._records = self._copy_input_records(records, self._is_tabular)
        self._record_ids = list(range(len(self._records)))
        self._rebuild_id_map()
        self._next_record_id = len(self._records)
        self._checked_ids.clear()
        self._filter_fn = None
        self._checked_only = False
        self._sort_target = None
        self._sort_ascending = True
        self._rebuild_view()
        self._emit(
            StoreChangeEvent(
                kind="reset",
                source=source,
                old_view_ids=old_view_ids,
                new_view_ids=self.get_view_ids(),
            )
        )

    def get_view_ids(self) -> tuple[int, ...]:
        """Return the permanent record IDs currently visible, in display order."""
        return tuple(self._record_ids[s_idx] for s_idx in self._view_indexes)

    def get_visible(self) -> list[Any]:
        """Return shallow copies of all currently visible records in display order."""
        if self._is_tabular:
            return [list(self._records[s_idx]) for s_idx in self._view_indexes]
        return [self._records[s_idx] for s_idx in self._view_indexes]

    def get_all(self) -> list[Any]:
        """Return shallow copies of all stored records (including hidden ones) in baseline order."""
        if self._is_tabular:
            return [list(rec) for rec in self._records]
        return list(self._records)

    def get_storage_index(self, display_index: int) -> int:
        """Translate a visible display index into its internal storage slot."""
        if not (0 <= display_index < len(self._view_indexes)):
            raise IndexError(f"Display index {display_index} out of range [0, {len(self._view_indexes)})")
        return self._view_indexes[display_index]

    def get_record(self, display_index: int) -> Any:
        """Return the record at display_index (copying row lists in 2D mode)."""
        rec = self._records[self.get_storage_index(display_index)]
        return list(rec) if self._is_tabular else rec

    def get_record_raw(self, display_index: int) -> Any:
        """Return the direct record reference at display_index for fast read-only rendering."""
        return self._records[self.get_storage_index(display_index)]

    def get_cell(self, display_index: int, col_index: int) -> Any:
        """Return the cell value at display_index and col_index."""
        row_data = self._records[self.get_storage_index(display_index)]
        if not (0 <= col_index < len(row_data)):
            raise IndexError(f"Column index {col_index} out of range [0, {len(row_data)})")
        return row_data[col_index]

    def get_record_id(self, display_index: int) -> int:
        """Return the permanent record ID at visible display_index."""
        return self._record_ids[self.get_storage_index(display_index)]

    def get_record_by_id(self, record_id: int) -> Any:
        """Return the stored record for record_id even when hidden by an active filter."""
        storage_idx = self._id_to_storage.get(record_id)
        if storage_idx is None:
            raise IndexError(f"Record ID {record_id} not found in store")
        rec = self._records[storage_idx]
        return list(rec) if self._is_tabular else rec

    def get_display_index(self, record_id: int) -> int | None:
        """Return the visible display index for record_id, None if hidden, or raise IndexError if missing."""
        storage_idx = self._id_to_storage.get(record_id)
        if storage_idx is None:
            raise IndexError(f"Record ID {record_id} not found in store")
        return self._storage_to_view.get(storage_idx)

    # -------------------------------------------------------------------------
    # Live Filtering & Sorting
    # -------------------------------------------------------------------------

    def set_filter(self, predicate: Callable[[Any], bool] | None, *, source: Any = None) -> None:
        """Set or clear the live record filter function without losing ticks, sort, or hidden records."""
        old_view_ids = self.get_view_ids()
        self._filter_fn = predicate if callable(predicate) else None
        self._rebuild_view()
        self._emit(
            StoreChangeEvent(
                kind="filter",
                source=source,
                old_view_ids=old_view_ids,
                new_view_ids=self.get_view_ids(),
            )
        )

    def get_filter(self) -> Callable[[Any], bool] | None:
        """Return the active filter function, or None."""
        return self._filter_fn

    def set_checked_only(self, enabled: bool, *, source: Any = None) -> None:
        """Show only checked records (combining with any active filter function)."""
        new_value = bool(enabled)
        if new_value == self._checked_only:
            return
        old_view_ids = self.get_view_ids()
        self._checked_only = new_value
        self._rebuild_view()
        self._emit(
            StoreChangeEvent(
                kind="filter",
                source=source,
                old_view_ids=old_view_ids,
                new_view_ids=self.get_view_ids(),
            )
        )

    def get_checked_only(self) -> bool:
        """Return whether the checked-only filter is currently turned on."""
        return self._checked_only

    def clear_filter(self, *, source: Any = None) -> None:
        """Clear both the custom filter function and the checked-only filter."""
        old_view_ids = self.get_view_ids()
        self._filter_fn = None
        self._checked_only = False
        self._rebuild_view()
        self._emit(
            StoreChangeEvent(
                kind="filter",
                source=source,
                old_view_ids=old_view_ids,
                new_view_ids=self.get_view_ids(),
            )
        )

    def sort_by(
        self,
        column_or_key: int | str | Callable[[Any], Any],
        ascending: bool = True,
        *,
        source: Any = None,
    ) -> None:
        """Apply a live sort rule by column index, header name, or custom key function."""
        if callable(column_or_key):
            target: int | Callable[[Any], Any] = column_or_key
        else:
            col_idx = self.resolve_column_index(column_or_key)
            if col_idx is None:
                if isinstance(column_or_key, str):
                    raise IndexError(f"Column '{column_or_key}' not found")
                return
            target = col_idx

        old_view_ids = self.get_view_ids()
        self._sort_target = target
        self._sort_ascending = bool(ascending)
        self._rebuild_view()
        self._emit(
            StoreChangeEvent(
                kind="sort",
                source=source,
                old_view_ids=old_view_ids,
                new_view_ids=self.get_view_ids(),
            )
        )

    def clear_sort(self, *, source: Any = None) -> None:
        """Clear the active sort rule while keeping any active filter applied."""
        old_view_ids = self.get_view_ids()
        self._sort_target = None
        self._sort_ascending = True
        self._rebuild_view()
        self._emit(
            StoreChangeEvent(
                kind="sort",
                source=source,
                old_view_ids=old_view_ids,
                new_view_ids=self.get_view_ids(),
            )
        )

    def commit_sort(self, *, source: Any = None) -> None:
        """Bake the active sort order into baseline storage for all records (including hidden ones)."""
        if self._sort_target is None:
            return
        self._commit_sort_in_place()
        self._rebuild_view()
        self._emit(StoreChangeEvent(kind="commit_sort", source=source))

    def get_sort_state(self) -> tuple[int | Callable[[Any], Any] | None, bool]:
        """Return (sort_target, is_ascending)."""
        return self._sort_target, self._sort_ascending

    # -------------------------------------------------------------------------
    # Insert, Update, Delete
    # -------------------------------------------------------------------------

    def insert(
        self,
        display_index: int | None,
        record: Any,
        *,
        min_cols: int | None = None,
        source: Any = None,
    ) -> tuple[int | None, int]:
        """Insert a record and return (visible_display_index_or_None, permanent_record_id)."""
        old_view_ids = self.get_view_ids()
        new_record = self._normalize_record(record, min_cols=min_cols)
        new_id = self._next_record_id
        self._next_record_id += 1

        if display_index is None:
            self._records.append(new_record)
            self._record_ids.append(new_id)
            self._id_to_storage[new_id] = len(self._records) - 1
        else:
            if self._sort_target is not None:
                self._commit_sort_in_place()
                self._rebuild_view()
            if not self._view_indexes:
                storage_pos = len(self._records)
            elif display_index <= 0:
                storage_pos = self._view_indexes[0]
            elif display_index >= len(self._view_indexes):
                storage_pos = len(self._records)
            else:
                storage_pos = self._view_indexes[display_index]
            self._records.insert(storage_pos, new_record)
            self._record_ids.insert(storage_pos, new_id)
            self._rebuild_id_map()

        self._rebuild_view()
        new_view_ids = self.get_view_ids()
        self._emit(
            StoreChangeEvent(
                kind="insert",
                source=source,
                old_view_ids=old_view_ids,
                new_view_ids=new_view_ids,
            )
        )
        return self.get_display_index(new_id), new_id

    def update_record(
        self,
        display_index: int,
        record: Any,
        *,
        min_cols: int | None = None,
        source: Any = None,
    ) -> tuple[Any, int]:
        """Replace the record at display_index while keeping its permanent ID, returning (old_record, id)."""
        old_view_ids = self.get_view_ids()
        storage_idx = self.get_storage_index(display_index)
        record_id = self._record_ids[storage_idx]
        old_record = list(self._records[storage_idx]) if self._is_tabular else self._records[storage_idx]
        self._records[storage_idx] = self._normalize_record(record, min_cols=min_cols)

        self._rebuild_view()
        self._emit(
            StoreChangeEvent(
                kind="update",
                source=source,
                old_view_ids=old_view_ids,
                new_view_ids=self.get_view_ids(),
            )
        )
        return old_record, record_id

    def update_cell(
        self,
        display_index: int,
        col_index: int,
        value: Any,
        *,
        commit_sort_on_sorted_col: bool = False,
        source: Any = None,
    ) -> tuple[Any, int]:
        """Update one cell in storage, returning (old_value, record_id).

        When commit_sort_on_sorted_col is True and the edited column is currently
        sorted, the active sort order is baked across all stored records before
        applying the new value so the edited row stays where the user was typing
        (unless it now fails the active filter).
        """
        old_view_ids = self.get_view_ids()
        storage_idx = self.get_storage_index(display_index)
        record_id = self._record_ids[storage_idx]

        if commit_sort_on_sorted_col and self._sort_target == col_index:
            self._commit_sort_in_place()
            storage_idx = self._id_to_storage[record_id]

        row_data = self._records[storage_idx]
        while len(row_data) <= col_index:
            row_data.append("")
        old_value = row_data[col_index]
        row_data[col_index] = value

        self._rebuild_view()
        self._emit(
            StoreChangeEvent(
                kind="update",
                source=source,
                old_view_ids=old_view_ids,
                new_view_ids=self.get_view_ids(),
            )
        )
        return old_value, record_id

    def delete_by_display_indexes(
        self,
        display_indexes: int | Sequence[int] | set[int],
        *,
        source: Any = None,
    ) -> set[int]:
        """Delete records at visible display indexes permanently so clearing sort/filter never restores them."""
        targets = {display_indexes} if isinstance(display_indexes, int) else set(display_indexes)
        valid_targets = {idx for idx in targets if 0 <= idx < len(self._view_indexes)}
        if not valid_targets:
            return set()

        ids_to_delete = {self._record_ids[self._view_indexes[idx]] for idx in valid_targets}
        self._delete_ids_internal(ids_to_delete, source=source)
        return valid_targets

    def delete_by_ids(self, record_ids: int | Iterable[int], *, source: Any = None) -> set[int]:
        """Delete records by permanent ID, returning the set of IDs that existed and were removed."""
        targets = {record_ids} if isinstance(record_ids, int) else set(record_ids)
        existing = {rid for rid in targets if rid in self._id_to_storage}
        if not existing:
            return set()
        self._delete_ids_internal(existing, source=source)
        return existing

    # -------------------------------------------------------------------------
    # Checkmarks (1 Checkmark per Permanent Record ID)
    # -------------------------------------------------------------------------

    def is_id_checked(self, record_id: int) -> bool:
        """Return True when the given permanent record ID is checked."""
        return record_id in self._checked_ids

    def set_id_checked(self, record_id: int, checked: bool, *, source: Any = None) -> None:
        """Set checked state for a permanent record ID (even if hidden by a filter)."""
        if record_id not in self._id_to_storage:
            raise IndexError(f"Record ID {record_id} not found in store")
        want_checked = bool(checked)
        was_checked = record_id in self._checked_ids
        if want_checked == was_checked:
            return

        old_view_ids = self.get_view_ids() if self._checked_only else ()
        if want_checked:
            self._checked_ids.add(record_id)
        else:
            self._checked_ids.discard(record_id)

        if self._checked_only:
            self._rebuild_view()
            new_view_ids = self.get_view_ids()
        else:
            new_view_ids = ()

        self._emit(
            StoreChangeEvent(
                kind="check",
                source=source,
                old_view_ids=old_view_ids,
                new_view_ids=new_view_ids,
            )
        )

    def is_checked(self, display_index: int) -> bool:
        """Return True when the visible record at display_index is checked."""
        return self.get_record_id(display_index) in self._checked_ids

    def set_checked(self, display_index: int, checked: bool, *, source: Any = None) -> int:
        """Set checked state for the visible record at display_index and return its permanent ID."""
        record_id = self.get_record_id(display_index)
        self.set_id_checked(record_id, checked, source=source)
        return record_id

    def toggle_checked(self, display_index: int, *, source: Any = None) -> tuple[bool, int]:
        """Flip the checked state of the visible record at display_index and return (new_state, record_id)."""
        record_id = self.get_record_id(display_index)
        new_state = record_id not in self._checked_ids
        self.set_id_checked(record_id, new_state, source=source)
        return new_state, record_id

    def get_checked_indexes(self) -> list[int]:
        """Return checked visible display positions in current display order."""
        return [
            display_idx
            for display_idx, storage_idx in enumerate(self._view_indexes)
            if self._record_ids[storage_idx] in self._checked_ids
        ]

    def get_checked_ids(self, visible_only: bool = False) -> list[int]:
        """Return checked permanent record IDs (all stored by default, or only visible ones)."""
        if visible_only:
            return [
                self._record_ids[storage_idx]
                for storage_idx in self._view_indexes
                if self._record_ids[storage_idx] in self._checked_ids
            ]
        return [rid for rid in self._record_ids if rid in self._checked_ids]

    def clear_checked(self, visible_only: bool = False, *, source: Any = None) -> None:
        """Clear checkmarks across all stored records by default, or only visible ones when visible_only=True."""
        if not self._checked_ids:
            return
        old_view_ids = self.get_view_ids() if self._checked_only else ()
        if visible_only:
            visible_ids = {self._record_ids[s_idx] for s_idx in self._view_indexes}
            self._checked_ids.difference_update(visible_ids)
        else:
            self._checked_ids.clear()

        if self._checked_only:
            self._rebuild_view()
            new_view_ids = self.get_view_ids()
        else:
            new_view_ids = ()

        self._emit(
            StoreChangeEvent(
                kind="check",
                source=source,
                old_view_ids=old_view_ids,
                new_view_ids=new_view_ids,
            )
        )

    # -------------------------------------------------------------------------
    # Sort Value Extraction
    # -------------------------------------------------------------------------

    def extract_sort_value(self, raw_val: Any, col: int) -> Any:
        """Convert a cell value into a safe, comparable sort key."""
        is_image = any(pred(col) for pred in self._image_col_predicates)
        if is_image and col not in self._sort_key_cols and not callable(self._sort_key_default):
            return extract_image_sort_key(raw_val)

        key = self._sort_key_cols.get(col, self._sort_key_default)

        if callable(key):
            try:
                return key(raw_val)
            except _SORT_KEY_ERRORS:
                return str(raw_val).lower()

        if key == "int":
            try:
                return int(raw_val)
            except (ValueError, TypeError):
                match = _INT_PATTERN.search(str(raw_val))
                if match is None:
                    return 0
                return int(match.group(0).replace(",", ""))

        if key == "float":
            try:
                return float(raw_val)
            except (ValueError, TypeError):
                match = _FLOAT_PATTERN.search(str(raw_val))
                if match is None:
                    return 0.0
                return float(match.group(0).replace(",", ""))

        if key == "iso_date":
            return str(raw_val)

        return str(raw_val).lower()

    # -------------------------------------------------------------------------
    # Internal Helpers
    # -------------------------------------------------------------------------

    @staticmethod
    def _infer_is_tabular(
        records: Sequence[Any] | None,
        headers: list[str] | None,
        explicit: bool | None,
    ) -> bool:
        """Decide whether the store holds 2D rows or a flat 1D photo list."""
        if explicit is not None:
            return bool(explicit)
        if headers is not None:
            return True
        if records is not None and len(records) > 0 and isinstance(records[0], list):
            return True
        return False

    @staticmethod
    def _copy_input_records(records: Sequence[Any] | None, is_tabular: bool) -> list[Any]:
        """Copy incoming records so caller list mutations cannot corrupt store state."""
        if records is None:
            return []
        if is_tabular:
            return [list(row) for row in records]
        return list(records)

    def _normalize_record(self, record: Any, *, min_cols: int | None = None) -> Any:
        """Normalize a single record before inserting or updating storage."""
        if not self._is_tabular:
            return record
        if record is None:
            row = []
        else:
            row = list(record)
        if min_cols is not None and len(row) < min_cols:
            row.extend([""] * (min_cols - len(row)))
        return row

    def _rebuild_id_map(self) -> None:
        """Rebuild the permanent-ID-to-storage-slot lookup table."""
        self._id_to_storage = {rid: idx for idx, rid in enumerate(self._record_ids)}

    def _passes_filter(self, storage_idx: int) -> bool:
        """Return True when the record at storage_idx passes checked_only and the custom filter."""
        if self._checked_only and self._record_ids[storage_idx] not in self._checked_ids:
            return False
        if self._filter_fn is not None and not bool(self._filter_fn(self._records[storage_idx])):
            return False
        return True

    def _get_cell_for_sort(self, storage_idx: int, col: int) -> Any:
        """Safely read a column value from storage for sorting."""
        rec = self._records[storage_idx]
        if isinstance(rec, (list, tuple)) and col < len(rec):
            return rec[col]
        return ""

    @staticmethod
    def _safe_callable_sort_value(key_fn: Callable[[Any], Any], record: Any) -> Any:
        """Run a custom record sort key without crashing on minor conversion issues."""
        try:
            return key_fn(record)
        except _SORT_KEY_ERRORS:
            return str(record).lower()

    def _sort_storage_indexes(self, indexes: list[int]) -> list[int]:
        """Sort a list of storage indexes according to the active sort rule."""
        target = self._sort_target
        if target is None or not indexes:
            return indexes

        if _is_default_1d_sort_target(target):
            non_blank: list[int] = []
            blank: list[int] = []
            for idx in indexes:
                if _is_blank_1d_image(self._records[idx]):
                    blank.append(idx)
                else:
                    non_blank.append(idx)
            non_blank.sort(
                key=lambda idx: default_1d_image_sort_key(self._records[idx]),
                reverse=not self._sort_ascending,
            )
            return non_blank + blank

        if isinstance(target, int):
            col = target
            indexes.sort(
                key=lambda idx: self.extract_sort_value(self._get_cell_for_sort(idx, col), col),
                reverse=not self._sort_ascending,
            )
            return indexes

        indexes.sort(
            key=lambda idx: self._safe_callable_sort_value(target, self._records[idx]),
            reverse=not self._sort_ascending,
        )
        return indexes

    def _rebuild_view(self) -> None:
        """Recompute visible storage indexes from the active filter and sort rules."""
        surviving = [idx for idx in range(len(self._records)) if self._passes_filter(idx)]
        surviving = self._sort_storage_indexes(surviving)
        self._view_indexes = surviving
        self._storage_to_view = {s_idx: v_idx for v_idx, s_idx in enumerate(surviving)}

    def _commit_sort_in_place(self) -> None:
        """Reorder all stored records (including hidden ones) using the active sort rule."""
        ordered_indexes = self._sort_storage_indexes(list(range(len(self._records))))
        self._records = [self._records[idx] for idx in ordered_indexes]
        self._record_ids = [self._record_ids[idx] for idx in ordered_indexes]
        self._rebuild_id_map()
        self._sort_target = None
        self._sort_ascending = True

    def _delete_ids_internal(self, ids_to_delete: set[int], *, source: Any) -> None:
        """Remove a non-empty set of existing permanent IDs from storage and emit a delete event."""
        old_view_ids = self.get_view_ids()
        for rid in ids_to_delete:
            self._checked_ids.discard(rid)

        kept_records: list[Any] = []
        kept_ids: list[int] = []
        for rec, rid in zip(self._records, self._record_ids, strict=True):
            if rid not in ids_to_delete:
                kept_records.append(rec)
                kept_ids.append(rid)

        self._records = kept_records
        self._record_ids = kept_ids
        self._rebuild_id_map()
        self._rebuild_view()
        self._emit(
            StoreChangeEvent(
                kind="delete",
                source=source,
                deleted_ids=frozenset(ids_to_delete),
                old_view_ids=old_view_ids,
                new_view_ids=self.get_view_ids(),
            )
        )

    def _emit(self, event: StoreChangeEvent) -> None:
        """Notify all current subscribers about a store change."""
        for listener in tuple(self._listeners):
            listener(event)
