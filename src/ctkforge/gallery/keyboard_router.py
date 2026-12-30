"""Turns basic navigation key presses on the gallery canvas into focus and selection updates."""

import tkinter as tk
from collections.abc import Callable
from typing import Any

from ctkforge.gallery.constants import TK_SHIFT_MASK
from ctkforge.gallery.layout import GridMetrics
from ctkforge.gallery.selection_manager import GallerySelectionManager

__all__ = ["GalleryKeyboardRouter"]


class GalleryKeyboardRouter:
    """Binds arrow, paging, Home/End, Ctrl+A, and Escape navigation keys to the gallery canvas."""

    def __init__(
        self,
        selection_manager: GallerySelectionManager,
        *,
        get_item_count: Callable[[], int],
        get_metrics: Callable[[], GridMetrics],
        get_page_row_count: Callable[[], int],
        scroll_to: Callable[[int], None],
        select_all: Callable[[], None],
        clear_selection: Callable[[], None],
        notify_selection_changed: Callable[[], None],
        redraw: Callable[[], None],
    ) -> None:
        """Connect the keyboard router to gallery state and action callbacks."""
        self._selection_manager = selection_manager
        self._get_item_count = get_item_count
        self._get_metrics = get_metrics
        self._get_page_row_count = get_page_row_count
        self._scroll_to = scroll_to
        self._select_all = select_all
        self._clear_selection = clear_selection
        self._notify_selection_changed = notify_selection_changed
        self._redraw = redraw

    def bind_to(self, canvas: tk.Canvas) -> None:
        """Attach supported keyboard shortcuts to canvas."""
        canvas.bind("<Left>", lambda e: self._move_by(-1, e))
        canvas.bind("<Right>", lambda e: self._move_by(1, e))
        canvas.bind("<Up>", lambda e: self._move_by(-self._get_metrics().cols, e))
        canvas.bind("<Down>", lambda e: self._move_by(self._get_metrics().cols, e))
        canvas.bind("<Prior>", lambda e: self._move_by(-(self._get_page_row_count() * self._get_metrics().cols), e))
        canvas.bind("<Next>", lambda e: self._move_by(self._get_page_row_count() * self._get_metrics().cols, e))
        canvas.bind("<Home>", self._on_home)
        canvas.bind("<End>", self._on_end)
        canvas.bind("<Control-a>", self._on_select_all)
        canvas.bind("<Escape>", self._on_escape)

    def _move_by(self, delta: int, event: Any) -> str:
        """Move focus by delta items, extending selection linearly when Shift is held."""
        total_items = self._get_item_count()
        if total_items == 0:
            return "break"

        focused = self._selection_manager.focused_item
        target = 0 if focused is None else max(0, min(total_items - 1, focused + delta))
        self._apply_navigation(target, event)
        return "break"

    def _on_home(self, event: Any) -> str:
        """Jump focus to the first card."""
        if self._get_item_count() == 0:
            return "break"
        self._apply_navigation(0, event)
        return "break"

    def _on_end(self, event: Any) -> str:
        """Jump focus to the last card."""
        total_items = self._get_item_count()
        if total_items == 0:
            return "break"
        self._apply_navigation(total_items - 1, event)
        return "break"

    def _apply_navigation(self, target_index: int, event: Any) -> None:
        """Update selection, scroll target card into view, notify callback, and redraw."""
        is_shift = bool(event.state & TK_SHIFT_MASK) and self._selection_manager.mode == "multiple"
        self._selection_manager.apply_click(target_index, is_ctrl=False, is_shift=is_shift)
        self._scroll_to(target_index)
        self._notify_selection_changed()
        self._redraw()

    def _on_select_all(self, _event: Any) -> str:
        """Select every card when multiple selection mode is active."""
        self._select_all()
        return "break"

    def _on_escape(self, _event: Any) -> str:
        """Clear the active selection and focus outline."""
        self._clear_selection()
        return "break"
