"""Tracks vertical scroll position for CTkGallery and keeps mouse wheel and scrollbar in sync."""

import time
import tkinter as tk
from collections.abc import Callable
from contextlib import suppress
from typing import Any, Final

import customtkinter as ctk

from ctkforge.gallery.constants import MOUSEWHEEL_BASE_DELTA, MOUSEWHEEL_ROW_FRACTION
from ctkforge.gallery.layout import GalleryLayout, GridMetrics

__all__ = ["GalleryScrollController"]

_SCROLL_REDRAW_INTERVAL_MS: Final[int] = 16
_SCROLL_REDRAW_INTERVAL_S: Final[float] = _SCROLL_REDRAW_INTERVAL_MS / 1000.0


class GalleryScrollController:
    """Owns the gallery's vertical scroll offset and applies scrollbar, wheel, and scroll-to actions."""

    def __init__(
        self,
        canvas: tk.Canvas,
        v_scrollbar: ctk.CTkScrollbar,
        *,
        get_metrics: Callable[[], GridMetrics],
        get_item_count: Callable[[], int],
        redraw: Callable[[], None],
        on_viewport_resized: Callable[[], None],
    ) -> None:
        """Connect the scroll controller to the gallery canvas, scrollbar, and callbacks."""
        self._canvas = canvas
        self._v_scrollbar = v_scrollbar
        self._get_metrics = get_metrics
        self._get_item_count = get_item_count
        self._redraw = redraw
        self._on_viewport_resized = on_viewport_resized
        self._scroll_y: float = 0.0
        self._redraw_after_id: str | None = None
        self._last_redraw_time: float = 0.0
        self._pending_resize: bool = False

    @property
    def scroll_y(self) -> float:
        """Return how many pixels the gallery is scrolled down."""
        return self._scroll_y

    def bind_events(self) -> None:
        """Attach scrollbar commands, mouse wheel scrolling, and resize clamping."""
        self._v_scrollbar.configure(command=self.on_scrollbar_command)
        self._canvas.bind("<Configure>", self._on_canvas_configure)
        self._canvas.bind("<MouseWheel>", self._on_mousewheel)

    def get_page_row_count(self) -> int:
        """Return how many whole card rows fit in the viewport, at least one."""
        metrics = self._get_metrics()
        return max(1, self._canvas.winfo_height() // max(1, metrics.row_pitch))

    def reset_vertical(self) -> None:
        """Jump back to the top of the gallery without redrawing."""
        self._scroll_y = 0.0

    def clamp_vertical(self) -> None:
        """Pull the view back up if it currently extends past the bottom row."""
        self._scroll_y = max(0.0, min(self._scroll_y, self._get_max_scroll_y()))

    def scroll_to(self, index: int) -> None:
        """Scroll just enough so the card at index is fully visible, then redraw.

        Does nothing when the gallery is empty or the canvas height is <= 1.
        Clamps out-of-range index values into [0, item_count - 1].
        """
        item_count = self._get_item_count()
        canvas_h = self._canvas.winfo_height()
        if item_count == 0 or canvas_h <= 1:
            return

        target_idx = max(0, min(item_count - 1, index))
        metrics = self._get_metrics()
        _, y_top, _, y_bottom = GalleryLayout.get_card_rect(metrics, target_idx, scroll_y=0.0)
        padded_top = max(0.0, y_top - metrics.base_gap)
        padded_bottom = y_bottom + metrics.base_gap

        if padded_top < self._scroll_y:
            self._scroll_y = padded_top
        elif padded_bottom > self._scroll_y + canvas_h:
            self._scroll_y = padded_bottom - canvas_h

        self.clamp_vertical()
        self._redraw()

    def cancel_pending_redraw(self) -> None:
        """Cancel any queued scroll or resize redraw timer."""
        if self._redraw_after_id is not None:
            with suppress(tk.TclError):
                self._canvas.after_cancel(self._redraw_after_id)
            self._redraw_after_id = None
        self._pending_resize = False

    def mark_redrawn(self) -> None:
        """Record that a redraw just ran and cancel any redundant pending timer."""
        self.cancel_pending_redraw()
        self._last_redraw_time = time.monotonic()

    def schedule_redraw(self, *, is_resize: bool = False) -> None:
        """Coalesce rapid scroll or resize bursts into at most one redraw every ~16 ms.

        Runs immediately when >= 16 ms have passed since the last redraw.
        Passing is_resize=True upgrades an already queued scroll redraw to on_viewport_resized.
        """
        if is_resize:
            self._pending_resize = True

        elapsed = time.monotonic() - self._last_redraw_time
        if self._redraw_after_id is None and elapsed >= _SCROLL_REDRAW_INTERVAL_S:
            self._execute_scheduled_redraw()
            return

        if self._redraw_after_id is None:
            delay_ms = max(1, int((_SCROLL_REDRAW_INTERVAL_S - elapsed) * 1000))
            with suppress(tk.TclError):
                self._redraw_after_id = self._canvas.after(delay_ms, self._execute_scheduled_redraw)

    def _execute_scheduled_redraw(self) -> None:
        self._redraw_after_id = None
        is_resize = self._pending_resize
        self._pending_resize = False
        self._last_redraw_time = time.monotonic()
        if is_resize:
            self._on_viewport_resized()
        else:
            self._redraw()

    def on_scrollbar_command(self, action: str, *args: Any) -> None:
        """Move the view when the vertical scrollbar is dragged or clicked.

        Does nothing when metrics.total_height <= 0 or for unrecognized Tk actions/args.
        """
        metrics = self._get_metrics()
        if metrics.total_height <= 0:
            return

        if action == "moveto" and args:
            fraction = float(args[0])
            self._scroll_y = max(0.0, min(self._get_max_scroll_y(), fraction * metrics.total_height))
            self.schedule_redraw()
        elif action == "scroll" and len(args) >= 2:
            step_count = int(args[0])
            unit = args[1]
            step_px = metrics.row_pitch if unit == "units" else self._canvas.winfo_height()
            self._scroll_by(step_count * step_px)

    def _on_canvas_configure(self, _event: Any) -> None:
        self.clamp_vertical()
        self.schedule_redraw(is_resize=True)

    def _on_mousewheel(self, event: Any) -> None:
        if self._get_item_count() == 0:
            return
        metrics = self._get_metrics()
        step_px = max(1, metrics.row_pitch // MOUSEWHEEL_ROW_FRACTION)
        delta = -int((event.delta / MOUSEWHEEL_BASE_DELTA) * step_px)
        self._scroll_by(delta)

    def _get_max_scroll_y(self) -> float:
        metrics = self._get_metrics()
        return max(0.0, float(metrics.total_height - self._canvas.winfo_height()))

    def _scroll_by(self, delta_pixels: float) -> None:
        self._scroll_y = max(0.0, min(self._get_max_scroll_y(), self._scroll_y + delta_pixels))
        self.schedule_redraw()
