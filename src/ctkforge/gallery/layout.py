"""Calculates Windows Explorer-style auto-reflowing grid geometry for CTkGallery."""

from dataclasses import dataclass

__all__ = ["GalleryLayout", "GridMetrics"]


@dataclass(slots=True, kw_only=True)
class GridMetrics:
    """Computed layout values for the current canvas width and card dimensions."""

    cols: int
    rows: int
    card_w: int
    card_h: int
    base_gap: int
    col_gap: float
    row_pitch: int
    total_height: int


class GalleryLayout:
    """Computes column counts, stretched horizontal gaps, card rectangles, and hit positions."""

    @staticmethod
    def calculate(
        canvas_w: int,
        card_w: int,
        card_h: int,
        base_gap: int,
        item_count: int,
    ) -> GridMetrics:
        """Calculate grid layout with a fixed left margin and equally stretched gaps/right margin.

        Clamps card_w and card_h to >= 1, base_gap to >= 0, and cols to >= 1.
        Returns rows=0 and total_height=0 when item_count <= 0.
        """
        safe_w = max(1, card_w)
        safe_h = max(1, card_h)
        safe_gap = max(0, base_gap)

        cols = max(1, (canvas_w - safe_gap) // (safe_w + safe_gap))
        min_row_w = cols * safe_w + (cols + 1) * safe_gap
        extra = max(0, canvas_w - min_row_w)
        col_gap = safe_gap + (extra / cols)

        rows = (item_count + cols - 1) // cols if item_count > 0 else 0
        row_pitch = safe_h + safe_gap
        total_height = safe_gap + rows * row_pitch if rows > 0 else 0

        return GridMetrics(
            cols=cols,
            rows=rows,
            card_w=safe_w,
            card_h=safe_h,
            base_gap=safe_gap,
            col_gap=col_gap,
            row_pitch=row_pitch,
            total_height=total_height,
        )

    @staticmethod
    def get_card_rect(
        metrics: GridMetrics,
        index: int,
        scroll_y: float,
    ) -> tuple[float, float, float, float]:
        """Return the (x1, y1, x2, y2) canvas coordinates for the card at index."""
        row, col = divmod(index, metrics.cols)
        x1 = metrics.base_gap + col * (metrics.card_w + metrics.col_gap)
        y1 = metrics.base_gap + row * metrics.row_pitch - scroll_y
        return (x1, y1, x1 + metrics.card_w, y1 + metrics.card_h)

    @staticmethod
    def get_item_at(
        metrics: GridMetrics,
        pixel_x: float,
        pixel_y: float,
        scroll_y: float,
        item_count: int,
    ) -> int | None:
        """Return the display item index under (pixel_x, pixel_y), or None for gaps or margins."""
        if item_count == 0:
            return None

        content_x = pixel_x - metrics.base_gap
        content_y = pixel_y + scroll_y - metrics.base_gap
        if content_x < 0 or content_y < 0:
            return None

        col_pitch = metrics.card_w + metrics.col_gap
        row, offset_y = divmod(content_y, metrics.row_pitch)
        col, offset_x = divmod(content_x, col_pitch)

        row_idx = int(row)
        col_idx = int(col)
        if col_idx >= metrics.cols:
            return None
        if offset_y >= metrics.card_h or offset_x >= metrics.card_w:
            return None

        item_idx = row_idx * metrics.cols + col_idx
        if 0 <= item_idx < item_count:
            return item_idx
        return None

    @staticmethod
    def get_row_ranges(
        metrics: GridMetrics,
        scroll_y: float,
        canvas_h: int,
        overscan_rows: int,
    ) -> tuple[int, int, int, int]:
        """Return (start_row, end_row, visible_start_row, visible_end_row) half-open ranges.

        The first pair includes overscan_rows; the second pair covers only visible rows.
        Returns (0, 0, 0, 0) when metrics.rows == 0 or canvas_h <= 0.
        """
        if metrics.rows == 0 or canvas_h <= 0:
            return (0, 0, 0, 0)

        top_content_y = max(0.0, scroll_y - metrics.base_gap)
        bottom_content_y = max(0.0, scroll_y + canvas_h - metrics.base_gap)
        first_visible = int(top_content_y // metrics.row_pitch)
        last_visible = int(bottom_content_y // metrics.row_pitch)

        visible_start_row = max(0, first_visible)
        visible_end_row = min(metrics.rows, last_visible + 1)
        start_row = max(0, first_visible - overscan_rows)
        end_row = min(metrics.rows, last_visible + overscan_rows + 1)
        return (start_row, end_row, visible_start_row, visible_end_row)

    @staticmethod
    def get_visible_row_range(
        metrics: GridMetrics,
        scroll_y: float,
        canvas_h: int,
        overscan_rows: int,
    ) -> tuple[int, int]:
        """Return the (start_row, end_row) half-open range of rows to render including overscan."""
        start_row, end_row, _, _ = GalleryLayout.get_row_ranges(metrics, scroll_y, canvas_h, overscan_rows)
        return (start_row, end_row)
