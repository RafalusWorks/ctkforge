"""Detects column divider hover, tracks drag resizing, and calculates auto-fit widths."""

from collections.abc import Callable


class ColumnResizer:
    """Manages the interactive dragging, hover detection, and auto-fitting of table columns."""

    def __init__(self) -> None:
        """Initialize divider drag tracking and hover state."""
        self._hover_divider_col: int | None = None
        self._resizing_col: int | None = None
        self._resize_start_x: int = 0
        self._resize_start_w: int = 0

    @property
    def hover_divider_col(self) -> int | None:
        """Return the divider index currently under the mouse cursor, or None."""
        return self._hover_divider_col

    @property
    def is_resizing(self) -> bool:
        """Return True if a column drag-resize operation is actively in progress."""
        return self._resizing_col is not None

    @property
    def resizing_col(self) -> int | None:
        """Return the column index currently being resized, or None."""
        return self._resizing_col

    def check_divider_hover(
        self,
        logical_x: float,
        col_offsets: list[int],
        tolerance: float,
    ) -> int | None:
        """Find the column divider within tolerance of logical_x and update hover_divider_col.

        Returns:
            The matched divider index (1 to N; index 0 is never draggable), or None.
        """
        matched_divider: int | None = None
        for c in range(1, len(col_offsets)):
            if abs(logical_x - col_offsets[c]) <= tolerance:
                matched_divider = c
                break

        self._hover_divider_col = matched_divider
        return matched_divider

    def clear_hover(self) -> None:
        """Clear active divider hover state."""
        self._hover_divider_col = None

    def start_resize(self, col: int, mouse_x: int, current_col_width: int) -> int:
        """Start a drag-resize session for ``col`` from ``mouse_x`` and return ``col``."""
        self._resizing_col = col
        self._resize_start_x = mouse_x
        self._resize_start_w = current_col_width
        return self._resizing_col

    def calculate_drag_width(self, mouse_x: int, min_width: int) -> int:
        """Return the dragged column width clamped to at least ``min_width`` (returns ``min_width`` if not resizing)."""
        if self._resizing_col is None:
            return min_width

        delta_x = mouse_x - self._resize_start_x
        return max(min_width, self._resize_start_w + delta_x)

    def end_resize(self) -> None:
        """Complete and reset the column drag-resize operation."""
        self._resizing_col = None

    @staticmethod
    def calculate_autofit_width(
        header_text: str | None,
        sample_values: list[str],
        header_measure: Callable[[str], int],
        body_measure: Callable[[str], int],
        padding: int,
        fallback_width: int,
    ) -> int:
        """Return the widest measured header or non-empty sample cell (at least ``fallback_width``) plus ``padding``."""
        max_text_w = fallback_width
        if header_text:
            max_text_w = max(max_text_w, header_measure(header_text))

        for val in sample_values:
            if val:
                max_text_w = max(max_text_w, body_measure(val))

        return max_text_w + padding
