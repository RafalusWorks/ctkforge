"""High-performance virtualized image gallery widget for CustomTkinter."""

import tkinter as tk
from collections.abc import Callable, Sequence
from contextlib import suppress
from typing import Any, Final, Literal, overload, override

import customtkinter as ctk

from ctkforge.data_store import CTkDataStore, StoreChangeEvent, default_1d_image_sort_key
from ctkforge.gallery.canvas_renderer import GalleryRenderer
from ctkforge.gallery.constants import (
    DEFAULT_BORDER_SPACING,
    DEFAULT_CARD_GAP,
    DEFAULT_CARD_HEIGHT,
    DEFAULT_CARD_WIDTH,
    DEFAULT_GALLERY_HEIGHT,
    DEFAULT_GALLERY_WIDTH,
    DEFAULT_OVERSCAN_ROWS,
    MIN_CARD_HEIGHT,
    MIN_CARD_WIDTH,
    TK_CONTROL_MASK,
    TK_SHIFT_MASK,
)
from ctkforge.gallery.keyboard_router import GalleryKeyboardRouter
from ctkforge.gallery.layout import GalleryLayout, GridMetrics
from ctkforge.gallery.scroll_controller import GalleryScrollController
from ctkforge.gallery.selection_manager import GallerySelectionManager
from ctkforge.gallery.style_resolver import STYLE_OPTIONS, GalleryStyleResolver
from ctkforge.geometry import scale
from ctkforge.image_controls import (
    IMAGE_ACTION_ICON_GAP,
    IMAGE_CELL_HORIZONTAL_PADDING,
    IMAGE_CELL_VERTICAL_PADDING,
    IMAGE_CHECKBOX_GAP,
    IMAGE_CHECKBOX_HIT_PADDING,
    IMAGE_CHECKBOX_SIZE,
    IMAGE_LABEL_GAP,
    ImageControlHit,
    hit_test_image_controls,
)
from ctkforge.thumbnail_cache import DEFAULT_IMAGE_CACHE_SIZE, ThumbnailCache, parse_image_cell, resolve_image_label

__all__ = ["CTkGallery"]

_REDRAW_OPTIONS: Final[frozenset[str]] = frozenset(
    {
        "data",
        "items",
        "headers",
        "image_column",
        "label_column",
        "filter",
        "checked_only",
        "card_width",
        "card_height",
        "card_gap",
        "border_spacing",
        "selection_mode",
        "checkboxes",
        "expand_button",
        "remove_button",
        "formatter",
    }
)

_LABEL_FORMAT_ERRORS: Final[tuple[type[Exception], ...]] = (
    OSError,
    ValueError,
    TypeError,
    KeyError,
    IndexError,
    AttributeError,
    ZeroDivisionError,
)

_REGRID_OPTIONS: Final[frozenset[str]] = frozenset({"border_spacing"})


class CTkGallery(ctk.CTkFrame):
    """A fast, auto-reflowing virtualized image card-grid widget for CustomTkinter."""

    def __init__(
        self,
        master: Any,
        # Widget Frame & Layout
        width: int = DEFAULT_GALLERY_WIDTH,
        height: int = DEFAULT_GALLERY_HEIGHT,
        corner_radius: int | None = None,
        border_width: int | None = None,
        border_spacing: int = DEFAULT_BORDER_SPACING,
        fg_color: str | tuple[str, str] | None = None,
        border_color: str | tuple[str, str] | None = None,
        # Dataset & Card Layout
        items: Sequence[Any] | None = None,
        data: CTkDataStore | None = None,
        headers: Sequence[str] | None = None,
        image_column: int | str | None = None,
        label_column: int | str | None = None,
        filter: Callable[[Any], bool] | None = None,
        checked_only: bool = False,
        card_width: int = DEFAULT_CARD_WIDTH,
        card_height: int = DEFAULT_CARD_HEIGHT,
        card_gap: int = DEFAULT_CARD_GAP,
        card_color: str | tuple[str, str] | None = None,
        card_border_color: str | tuple[str, str] | None = None,
        card_hover_color: str | tuple[str, str] | None = None,
        text_color: str | tuple[str, str] | None = None,
        font: tuple[str, int] | ctk.CTkFont | str | None = None,
        label_alignment: Literal["left", "center", "right"] = "center",
        # Selection & Interaction
        selection_mode: Literal["single", "multiple", "none"] = "single",
        selected_color: str | tuple[str, str] | None = None,
        selected_text_color: str | tuple[str, str] | None = None,
        on_select: Callable[[list[int]], None] | None = None,
        on_double_click: Callable[[int], None] | None = None,
        # Top-Strip Controls, Formatting & Cache
        checkboxes: bool = False,
        expand_button: bool = False,
        remove_button: bool = False,
        on_check: Callable[[int, bool], None] | None = None,
        on_expand: Callable[[int], None] | None = None,
        on_remove: Callable[[int], None] | None = None,
        formatter: Callable[[Any], Any] | None = None,
        image_cache_size: int = DEFAULT_IMAGE_CACHE_SIZE,
        **kwargs: Any,
    ) -> None:
        """Create an auto-reflowing virtualized gallery widget with thumbnails and top-strip controls.

        See docs/gallery.md for the full constructor parameter reference.

        Passing headers, filter, or checked_only=True alongside an existing data store
        mutates that shared store in place. card_width and card_height clamp to >= 60,
        card_gap and border_spacing clamp to >= 0, and a non-callable formatter is
        treated as None. Passing image_column or headers puts items into 2D tabular mode.

        Raises:
            ValueError: If both data and items are passed, or if selection_mode or
                label_alignment is invalid.
        """
        if data is not None and items is not None:
            raise ValueError("Cannot pass both 'data' and 'items' to CTkGallery")

        theme = ctk.ThemeManager.theme
        resolved_corner_radius = theme["CTkFrame"]["corner_radius"] if corner_radius is None else corner_radius
        resolved_border_width = theme["CTkFrame"]["border_width"] if border_width is None else border_width
        resolved_fg_color = theme["CTkFrame"]["fg_color"] if fg_color is None else fg_color
        resolved_border_color = theme["CTkFrame"]["border_color"] if border_color is None else border_color

        self._border_spacing: int = max(0, int(border_spacing))
        self._card_width: int = max(MIN_CARD_WIDTH, int(card_width))
        self._card_height: int = max(MIN_CARD_HEIGHT, int(card_height))
        self._card_gap: int = max(0, int(card_gap))
        self._overscan_rows: int = DEFAULT_OVERSCAN_ROWS

        self._checkboxes: bool = bool(checkboxes)
        self._expand_button: bool = bool(expand_button)
        self._remove_button: bool = bool(remove_button)
        self.on_check: Callable[[int, bool], None] | None = on_check
        self.on_expand: Callable[[int], None] | None = on_expand
        self.on_remove: Callable[[int], None] | None = on_remove
        self.on_select: Callable[[list[int]], None] | None = on_select
        self.on_double_click: Callable[[int], None] | None = on_double_click
        self._formatter: Callable[[Any], Any] | None = formatter if callable(formatter) else None
        self._hovered_index: int | None = None
        self._active_cursor: str = ""
        self._destroyed: bool = False
        self._in_configure: bool = False
        self._configure_needs_redraw: bool = False
        self._image_column: int | str | None = image_column
        self._label_column: int | str | None = label_column
        self._headers: list[str] | None = [str(h) for h in headers] if headers is not None else None

        super().__init__(
            master,
            width=width,
            height=height,
            corner_radius=resolved_corner_radius,
            border_width=resolved_border_width,
            fg_color=resolved_fg_color,
            border_color=resolved_border_color,
            **kwargs,
        )

        if data is not None:
            self._data_store: CTkDataStore = data
            if headers is not None:
                self._data_store.set_headers(self._headers, source=self)
            elif data.headers is not None:
                self._headers = data.headers
            if filter is not None:
                self._data_store.set_filter(filter, source=self)
            if checked_only:
                self._data_store.set_checked_only(True, source=self)
        else:
            is_tabular = image_column is not None or headers is not None
            self._data_store = CTkDataStore(
                records=items,
                headers=self._headers,
                filter=filter,
                checked_only=checked_only,
                is_tabular=is_tabular,
            )
        self._attach_store_hooks(self._data_store)
        self._selection_manager = GallerySelectionManager(mode=selection_mode)
        self._renderer = GalleryRenderer()
        self._style = GalleryStyleResolver(
            options={
                "card_color": card_color,
                "card_border_color": card_border_color,
                "card_hover_color": card_hover_color,
                "text_color": text_color,
                "selected_color": selected_color,
                "selected_text_color": selected_text_color,
                "font": font,
                "label_alignment": label_alignment,
            },
            default_border_color=resolved_border_color,
            get_frame_color=lambda: self._fg_color,
            apply_font_scaling=self._apply_font_scaling,
        )

        self._create_widgets()
        self._thumbnail_cache = ThumbnailCache(
            master=self._canvas,
            max_size=image_cache_size,
            on_ready=self._on_thumbnails_ready,
        )
        self._scroll_controller = GalleryScrollController(
            self._canvas,
            self._v_scrollbar,
            get_metrics=self._get_metrics,
            get_item_count=lambda: self._data_store.visible_count,
            redraw=self._redraw,
            on_viewport_resized=self._redraw,
        )
        self._keyboard_router = GalleryKeyboardRouter(
            self._selection_manager,
            get_item_count=lambda: self._data_store.visible_count,
            get_metrics=self._get_metrics,
            get_page_row_count=self._scroll_controller.get_page_row_count,
            scroll_to=self._scroll_controller.scroll_to,
            select_all=self.select_all,
            clear_selection=self.clear_selection,
            notify_selection_changed=self._notify_command,
            redraw=self._redraw,
        )

        self._option_setters = self._create_option_setters()
        self._option_getters = self._create_option_getters()

        self._re_grid_components()
        self._setup_event_bindings()
        self._update_colors()

    # -------------------------------------------------------------------------
    # Component Construction & Event Setup
    # -------------------------------------------------------------------------

    def _create_widgets(self) -> None:
        self.grid_propagate(False)
        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(0, weight=1)
        self.grid_columnconfigure(1, weight=0)

        self._canvas = tk.Canvas(self, highlightthickness=0, bd=0, takefocus=1)
        self._v_scrollbar = ctk.CTkScrollbar(self, orientation="vertical")

    def _setup_event_bindings(self) -> None:
        self._scroll_controller.bind_events()
        self._canvas.bind("<Button-1>", self._on_body_click)
        self._canvas.bind("<Double-Button-1>", self._on_body_double_click)
        self._canvas.bind("<Motion>", self._on_motion)
        self._canvas.bind("<Leave>", self._on_leave)
        self._keyboard_router.bind_to(self._canvas)

    def _get_border_spacing(self) -> int:
        """Return DPI-scaled padding combining border_spacing and frame border_width."""
        border = int(self._border_width) if self._border_width else 0
        return scale(self, self._border_spacing + border)

    def _re_grid_components(self) -> None:
        spacing = self._get_border_spacing()
        self._canvas.grid(row=0, column=0, sticky="nsew", padx=(spacing, 0), pady=(spacing, spacing))
        self._v_scrollbar.grid(row=0, column=1, sticky="ns", padx=(0, spacing), pady=(spacing, spacing))

    def _update_colors(self) -> None:
        self._style.update_colors()
        self._canvas.configure(bg=self._style.get_canvas_background())

    @override
    def _set_appearance_mode(self, mode_string: str) -> None:
        super()._set_appearance_mode(mode_string)
        self._update_colors()
        self._redraw()

    @override
    def _set_scaling(self, *args: Any, **kwargs: Any) -> None:
        """Clear cached thumbnails, rescale fonts and spacing, and repaint on DPI change."""
        super()._set_scaling(*args, **kwargs)
        self._thumbnail_cache.clear()
        self._style.update_fonts()
        self._re_grid_components()
        self._redraw()

    # -------------------------------------------------------------------------
    # Data Store Sync & 1D / 2D Record Mapping
    # -------------------------------------------------------------------------

    def _attach_store_hooks(self, store: CTkDataStore) -> None:
        store.register_image_column_predicate(self._is_gallery_image_column)
        store.subscribe(self._on_store_change)

    def _detach_store_hooks(self, store: CTkDataStore) -> None:
        store.unsubscribe(self._on_store_change)
        store.unregister_image_column_predicate(self._is_gallery_image_column)

    def _is_tabular_mode(self) -> bool:
        return self._image_column is not None or self._data_store.is_tabular

    def _resolve_col_index(self, col: int | str | None) -> int | None:
        """Translate a column index or header title, rejecting bools.

        Prefers local gallery headers over store headers, parses numeric strings,
        and returns None for negative or unknown values.
        """
        if col is None:
            return None
        if isinstance(col, int) and not isinstance(col, bool):
            return col if col >= 0 else None
        if isinstance(col, str):
            active_headers = self._headers if self._headers is not None else self._data_store.headers
            if active_headers is not None and col in active_headers:
                return active_headers.index(col)
            try:
                idx = int(col)
            except ValueError:
                return None
            return idx if idx >= 0 else None
        return None

    def _get_effective_image_col(self) -> int | None:
        """Return the column index supplying card photos in 2D mode (defaults to 0)."""
        if not self._is_tabular_mode():
            return None
        if self._image_column is None:
            return 0
        return self._resolve_col_index(self._image_column)

    def _is_gallery_image_column(self, col: int) -> bool:
        return self._is_tabular_mode() and col == self._get_effective_image_col()

    def _extract_image_cell(self, record: Any) -> Any:
        """Extract the raw image cell value from either a 1D item or a 2D row record."""
        if not self._is_tabular_mode():
            return record
        img_col = self._get_effective_image_col()
        if img_col is None or not isinstance(record, (list, tuple)) or img_col >= len(record):
            return None
        return record[img_col]

    def _resolve_card_label(self, record: Any) -> str:
        """Resolve the label shown under a card for both 1D items and 2D records.

        In 2D mode, chooses the first matching rule:
        1. label_column + formatter: pass that column's value into formatter.
        2. formatter only: pass the whole 2D record into formatter.
        3. label_column only: show that column's text directly.
        4. neither: derive from the image cell's explicit label or filename.

        If formatter raises an error in _LABEL_FORMAT_ERRORS, falls back to the
        raw value (case 1) or the image cell label/filename (case 2).
        """
        img_cell = self._extract_image_cell(record)
        if parse_image_cell(img_cell)[0] is None:
            return ""

        if not self._is_tabular_mode():
            return resolve_image_label(record, self._formatter)

        label_col = self._resolve_col_index(self._label_column) if self._label_column is not None else None
        if self._label_column is not None and label_col is None:
            return ""

        if label_col is not None and self._formatter is not None:
            val = record[label_col] if isinstance(record, (list, tuple)) and label_col < len(record) else None
            try:
                res = self._formatter(val)
                return "" if res is None else str(res)
            except _LABEL_FORMAT_ERRORS:
                return "" if val is None else str(val)

        if self._formatter is not None:
            try:
                res = self._formatter(record)
                return "" if res is None else str(res)
            except _LABEL_FORMAT_ERRORS:
                return resolve_image_label(img_cell, None)

        if label_col is not None:
            val = record[label_col] if isinstance(record, (list, tuple)) and label_col < len(record) else None
            if label_col == self._get_effective_image_col():
                return resolve_image_label(val, None)
            return "" if val is None else str(val)

        return resolve_image_label(img_cell, None)

    def _on_store_change(self, event: StoreChangeEvent) -> None:
        """Sync gallery state with store changes.

        Defers redraws while _in_configure is True, ignores self-emitted 'headers'
        events, and skips redraw on 'commit_sort'.
        """
        if self._destroyed or not self.winfo_exists():
            return

        kind = event.kind
        should_notify = False
        should_redraw = True

        if kind == "reset":
            had_selection = bool(self._selection_manager.selected_items)
            self._selection_manager.clear()
            self._hovered_index = None
            self._scroll_controller.reset_vertical()
            should_notify = had_selection
        elif kind == "headers":
            if event.source is self:
                return
            self._headers = self._data_store.headers
        elif kind in ("filter", "sort"):
            should_notify = self._selection_manager.remap_items(
                event.old_view_ids,
                event.new_view_ids,
                snap_removed_focus=False,
            )
            self._hovered_index = None
            self._scroll_controller.reset_vertical()
        elif kind == "commit_sort":
            should_redraw = False
        elif kind in ("insert", "update"):
            should_notify = self._selection_manager.remap_items(
                event.old_view_ids,
                event.new_view_ids,
                snap_removed_focus=False,
            )
            if self._hovered_index is not None and self._hovered_index >= self._data_store.visible_count:
                self._hovered_index = None
            self._scroll_controller.clamp_vertical()
        elif kind == "delete":
            selection_changed = self._selection_manager.remap_items(
                event.old_view_ids,
                event.new_view_ids,
                snap_removed_focus=True,
            )
            if self._hovered_index is not None and self._hovered_index >= self._data_store.visible_count:
                self._hovered_index = None
            self._scroll_controller.clamp_vertical()
            should_notify = selection_changed or (event.source is self)
        elif kind == "check":
            if event.old_view_ids or event.new_view_ids:
                should_notify = self._selection_manager.remap_items(
                    event.old_view_ids,
                    event.new_view_ids,
                    snap_removed_focus=False,
                )
                if self._hovered_index is not None and self._hovered_index >= self._data_store.visible_count:
                    self._hovered_index = None
                self._scroll_controller.clamp_vertical()

        if self._in_configure:
            if should_redraw:
                self._configure_needs_redraw = True
        elif should_redraw:
            self._redraw()

        if should_notify:
            self._notify_command()

    # -------------------------------------------------------------------------
    # Layout Geometry & Hit Testing
    # -------------------------------------------------------------------------

    def _get_metrics(self) -> GridMetrics:
        canvas_w = max(1, self._canvas.winfo_width())
        return GalleryLayout.calculate(
            canvas_w=canvas_w,
            card_w=scale(self, self._card_width),
            card_h=scale(self, self._card_height),
            base_gap=scale(self, self._card_gap),
            item_count=self._data_store.visible_count,
        )

    def _has_top_strip(self) -> bool:
        return self._checkboxes or self._expand_button or self._remove_button

    def _hit_test_card_control(self, pixel_x: float, pixel_y: float) -> tuple[ImageControlHit, int] | None:
        """Return (control_name, display_index) when the pointer hits an active card control."""
        if not self._has_top_strip():
            return None

        metrics = self._get_metrics()
        index = GalleryLayout.get_item_at(
            metrics,
            pixel_x,
            pixel_y,
            self._scroll_controller.scroll_y,
            self._data_store.visible_count,
        )
        if index is None:
            return None

        raw_img_cell = self._extract_image_cell(self._data_store.get_record_raw(index))
        if parse_image_cell(raw_img_cell)[0] is None:
            return None

        x1, y1, x2, _ = GalleryLayout.get_card_rect(metrics, index, self._scroll_controller.scroll_y)
        control_hit = hit_test_image_controls(
            pixel_x,
            pixel_y,
            x_left=x1,
            x_right=x2,
            y_top=y1,
            scaled_h_padding=scale(self, IMAGE_CELL_HORIZONTAL_PADDING),
            scaled_v_padding=scale(self, IMAGE_CELL_VERTICAL_PADDING),
            scaled_control_size=scale(self, IMAGE_CHECKBOX_SIZE),
            scaled_action_gap=scale(self, IMAGE_ACTION_ICON_GAP),
            hit_padding=scale(self, IMAGE_CHECKBOX_HIT_PADDING),
            show_checkbox=self._checkboxes,
            show_expand=self._expand_button,
            show_remove=self._remove_button,
        )
        if control_hit is None:
            return None
        return (control_hit, index)

    def _set_cursor(self, cursor: str) -> None:
        """Update the canvas cursor only when it actually changes."""
        if cursor == self._active_cursor:
            return
        self._active_cursor = cursor
        with suppress(tk.TclError):
            self._canvas.configure(cursor=cursor)

    # -------------------------------------------------------------------------
    # Mouse Event Handlers
    # -------------------------------------------------------------------------

    def _on_body_click(self, event: Any) -> None:
        """Route top-strip control clicks first (active even in 'none' mode), then card selection."""
        with suppress(tk.TclError):
            self._canvas.focus_set()

        control_hit = self._hit_test_card_control(event.x, event.y)
        if control_hit is not None:
            control_name, index = control_hit
            if control_name == "checkbox":
                new_state, item_id = self._data_store.toggle_checked(index, source=self)
                if self.on_check is not None:
                    self.on_check(item_id, new_state)
            elif control_name == "expand":
                item_id = self._data_store.get_record_id(index)
                if self.on_expand is not None:
                    self.on_expand(item_id)
            elif control_name == "remove":
                item_id = self._data_store.get_record_id(index)
                if self.on_remove is not None:
                    self.on_remove(item_id)
            return

        if self._selection_manager.mode == "none":
            return

        metrics = self._get_metrics()
        index = GalleryLayout.get_item_at(
            metrics,
            event.x,
            event.y,
            self._scroll_controller.scroll_y,
            self._data_store.visible_count,
        )
        if index is None:
            return

        is_ctrl = bool(event.state & TK_CONTROL_MASK)
        is_shift = bool(event.state & TK_SHIFT_MASK)
        self._selection_manager.apply_click(index, is_ctrl=is_ctrl, is_shift=is_shift)
        self._notify_command()
        self._redraw()

    def _on_body_double_click(self, event: Any) -> None:
        """Fire on_double_click(item_id) when double-clicking a card outside its top-strip controls."""
        if self._hit_test_card_control(event.x, event.y) is not None:
            return
        if self.on_double_click is None:
            return

        metrics = self._get_metrics()
        index = GalleryLayout.get_item_at(
            metrics,
            event.x,
            event.y,
            self._scroll_controller.scroll_y,
            self._data_store.visible_count,
        )
        if index is None:
            return

        self.on_double_click(self._data_store.get_record_id(index))

    def _on_motion(self, event: Any) -> None:
        """Show a hand cursor over corner controls and track optional card hover highlight."""
        control_hit = self._hit_test_card_control(event.x, event.y)
        self._set_cursor("hand2" if control_hit is not None else "")

        if not self._style.has_card_hover_color:
            return

        metrics = self._get_metrics()
        new_hover = GalleryLayout.get_item_at(
            metrics,
            event.x,
            event.y,
            self._scroll_controller.scroll_y,
            self._data_store.visible_count,
        )
        if new_hover != self._hovered_index:
            self._hovered_index = new_hover
            self._redraw()

    def _on_leave(self, _event: Any) -> None:
        self._set_cursor("")
        if self._hovered_index is not None:
            self._hovered_index = None
            if self._style.has_card_hover_color:
                self._redraw()

    def _notify_command(self) -> None:
        if self.on_select is not None:
            self.on_select(self.get_selected_items())

    # -------------------------------------------------------------------------
    # Rendering Orchestrator
    # -------------------------------------------------------------------------

    def _on_thumbnails_ready(self) -> None:
        if not self._destroyed:
            self._redraw()

    def _redraw(self) -> None:
        """Repaint visible rows and sync scrollbar, skipping if destroyed or <= 1 px, and cancel pending scroll timers."""
        if self._destroyed or not self.winfo_exists():
            return

        canvas_w = self._canvas.winfo_width()
        canvas_h = self._canvas.winfo_height()
        if canvas_w <= 1 or canvas_h <= 1:
            return

        self._scroll_controller.mark_redrawn()
        metrics = self._get_metrics()
        scroll_y = self._scroll_controller.scroll_y
        start_row, end_row, visible_start_row, visible_end_row = GalleryLayout.get_row_ranges(
            metrics,
            scroll_y,
            canvas_h,
            self._overscan_rows,
        )

        self._renderer.render(
            canvas=self._canvas,
            data_store=self._data_store,
            selection_manager=self._selection_manager,
            metrics=metrics,
            start_row=start_row,
            end_row=end_row,
            scroll_y=scroll_y,
            card_bg_hex=self._style.colors["card_bg"],
            card_border_hex=self._style.colors["card_border"],
            card_hover_hex=self._style.colors.get("card_hover"),
            text_color_hex=self._style.colors["text"],
            selected_bg_hex=self._style.colors["selected_bg"],
            selected_text_hex=self._style.colors["selected_text"],
            label_font=self._style.scaled_font,
            label_font_obj=self._style.font_obj,
            label_alignment=self._style.label_alignment,
            hovered_index=self._hovered_index,
            extract_image_cell=self._extract_image_cell,
            resolve_label=self._resolve_card_label,
            thumbnail_cache=self._thumbnail_cache,
            scaled_h_padding=scale(self, IMAGE_CELL_HORIZONTAL_PADDING),
            scaled_v_padding=scale(self, IMAGE_CELL_VERTICAL_PADDING),
            scaled_label_gap=scale(self, IMAGE_LABEL_GAP),
            show_checkboxes=self._checkboxes,
            show_expand=self._expand_button,
            show_remove=self._remove_button,
            scaled_control_size=scale(self, IMAGE_CHECKBOX_SIZE),
            scaled_control_gap=scale(self, IMAGE_CHECKBOX_GAP),
            scaled_action_gap=scale(self, IMAGE_ACTION_ICON_GAP),
            visible_start_row=visible_start_row,
            visible_end_row=visible_end_row,
            placeholder_bg_hex=self._style.colors["placeholder_bg"],
        )
        self._renderer.sync_scrollbar(
            v_scrollbar=self._v_scrollbar,
            scroll_y=scroll_y,
            total_content_height=metrics.total_height,
            canvas_height=canvas_h,
        )

    @override
    def destroy(self) -> None:
        """Cancel pending timers and stop queued background thumbnail work before destroying."""
        self._destroyed = True
        if hasattr(self, "_data_store"):
            self._detach_store_hooks(self._data_store)
        if hasattr(self, "_scroll_controller"):
            self._scroll_controller.cancel_pending_redraw()
        if hasattr(self, "_thumbnail_cache"):
            self._thumbnail_cache.close()
        if hasattr(self, "_style"):
            self._style.close()
        super().destroy()

    # -------------------------------------------------------------------------
    # Public Selection & Navigation API
    # -------------------------------------------------------------------------

    def get_selected_items(self) -> list[int]:
        """Return sorted display positions of currently selected cards."""
        return sorted(self._selection_manager.selected_items)

    def select_item(self, index: int, notify: bool = True) -> None:
        """Select the card at display position index.

        Validates index even in 'none' mode. In 'none' mode selection does not change
        (though notify=True still invokes on_select). Replaces selection in 'single'
        mode and adds to it in 'multiple' mode.

        Raises:
            IndexError: If index is outside [0, visible_count).
        """
        self._selection_manager.select_item(index, self._data_store.visible_count)
        if notify:
            self._notify_command()
        self._redraw()

    def deselect_item(self, index: int, notify: bool = True) -> None:
        """Deselect the card at display position index.

        Does nothing if index is unselected or out of range (never raises IndexError).
        Leaves keyboard focus and range anchor unchanged.
        """
        self._selection_manager.deselect_item(index)
        if notify:
            self._notify_command()
        self._redraw()

    def select_all(self, notify: bool = True) -> None:
        """Select every card in 'multiple' mode; leaves selection unchanged in other modes."""
        self._selection_manager.select_all(self._data_store.visible_count)
        if notify:
            self._notify_command()
        self._redraw()

    def clear_selection(self, notify: bool = True) -> None:
        """Clear all active selections and focus outlines."""
        self._selection_manager.clear()
        if notify:
            self._notify_command()
        self._redraw()

    def scroll_to(self, index: int) -> None:
        """Scroll vertically so the card at index is fully visible.

        Clamps out-of-range index values into [0, visible_count - 1]. Does nothing
        when the gallery is empty or unmapped.
        """
        self._scroll_controller.scroll_to(index)

    # -------------------------------------------------------------------------
    # Public Checkboxes, Formatter & Cache API
    # -------------------------------------------------------------------------

    def get_checked_items(self) -> list[int]:
        """Return checked visible display positions in current visual order."""
        return self._data_store.get_checked_indexes()

    def get_checked_ids(self, visible_only: bool = False) -> list[int]:
        """Return checked permanent item IDs (all stored by default, or only visible ones)."""
        return self._data_store.get_checked_ids(visible_only=visible_only)

    def is_item_checked(self, index: int) -> bool:
        """Return whether the visible card at display position index is checked.

        Raises:
            IndexError: If index is outside [0, visible_count).
        """
        return self._data_store.is_checked(index)

    def set_item_checked(
        self,
        index: int,
        checked: bool,
        notify: bool = False,
        redraw: bool = True,
    ) -> None:
        """Set whether the visible card at display position index is checked.

        Behavior is asymmetric: checked=True silently does nothing for out-of-range
        indexes or blank-image cards, while checked=False raises IndexError on
        out-of-range indexes. notify defaults to False; redraw=False skips repainting
        for batch updates.

        Raises:
            IndexError: If checked is False and index is outside [0, visible_count).
        """
        want_checked = bool(checked)
        if want_checked:
            try:
                raw_img = self._extract_image_cell(self._data_store.get_record_raw(index))
            except IndexError:
                return
            if parse_image_cell(raw_img)[0] is None:
                return
        prev_configure = self._in_configure
        if not redraw:
            self._in_configure = True
        try:
            item_id = self._data_store.set_checked(index, want_checked, source=self)
        finally:
            if not redraw:
                self._in_configure = prev_configure
                self._configure_needs_redraw = False
        if notify and self.on_check is not None:
            self.on_check(item_id, want_checked)

    def clear_checked_items(self, visible_only: bool = False, redraw: bool = True) -> None:
        """Uncheck cards across all stored records by default, or only visible ones when visible_only=True."""
        prev_configure = self._in_configure
        if not redraw:
            self._in_configure = True
        try:
            self._data_store.clear_checked(visible_only=visible_only, source=self)
        finally:
            if not redraw:
                self._in_configure = prev_configure
                self._configure_needs_redraw = False

    def get_formatter(self) -> Callable[[Any], Any] | None:
        """Return the active label formatter function, or None."""
        return self._formatter

    def set_formatter(self, formatter: Callable[[Any], Any] | None, redraw: bool = True) -> None:
        """Assign or clear the label formatter without reloading cached thumbnails."""
        self._formatter = formatter if callable(formatter) else None
        if redraw:
            self._redraw()

    def clear_image_cache(self, redraw: bool = True) -> None:
        """Clear cached thumbnails so images reload from disk on the next redraw."""
        self._thumbnail_cache.clear()
        if redraw:
            self._redraw()

    # -------------------------------------------------------------------------
    # Public Filtering & Sorting API
    # -------------------------------------------------------------------------

    def set_filter(self, predicate: Callable[[Any], bool] | None) -> None:
        """Set or clear the live item filter while preserving ticks, sort, and hidden items."""
        self._data_store.set_filter(predicate, source=self)

    def clear_filter(self) -> None:
        """Clear both the custom filter function and checked-only filter."""
        self._data_store.clear_filter(source=self)

    def get_filter(self) -> Callable[[Any], bool] | None:
        """Return the active item filter function, or None."""
        return self._data_store.get_filter()

    def set_checked_only(self, enabled: bool) -> None:
        """Show only checked items (combining with any active custom filter)."""
        self._data_store.set_checked_only(enabled, source=self)

    def get_checked_only(self) -> bool:
        """Return whether only checked items are currently shown."""
        return self._data_store.get_checked_only()

    def sort_by(
        self,
        key: int | str | Callable[[Any], Any] | None = None,
        ascending: bool = True,
    ) -> None:
        """Sort cards without replacing items or losing checkmarks.

        With key=None:
          - In 1D mode: sorts by displayed label or filename, keeping blank cards at the end.
          - In 2D mode: sorts by label_column if set, otherwise image_column (defaulting to 0).

        Silently does nothing for a negative integer, a bool, or an unresolved 2D
        label_column/image_column when key=None.

        Raises:
            IndexError: If key is a string that does not match any column header.
        """
        if key is None:
            if self._is_tabular_mode():
                target_col = (
                    self._resolve_col_index(self._label_column)
                    if self._label_column is not None
                    else self._get_effective_image_col()
                )
                if target_col is None:
                    return
                self._data_store.sort_by(target_col, ascending=ascending, source=self)
                return
            self._data_store.sort_by(default_1d_image_sort_key, ascending=ascending, source=self)
            return

        if callable(key):
            self._data_store.sort_by(key, ascending=ascending, source=self)
            return

        resolved_col = self._resolve_col_index(key)
        if resolved_col is None:
            if isinstance(key, str):
                raise IndexError(f"Column '{key}' not found")
            return
        self._data_store.sort_by(resolved_col, ascending=ascending, source=self)

    def clear_sort(self) -> None:
        """Restore original unsorted order while keeping any active filter."""
        self._data_store.clear_sort(source=self)

    def commit_sort(self) -> None:
        """Commit active sort order into storage for all items (including hidden ones) and reset sort state."""
        self._data_store.commit_sort(source=self)

    def get_sort_state(self) -> tuple[int | Callable[[Any], Any] | None, bool]:
        """Return (sort_target, is_ascending)."""
        return self._data_store.get_sort_state()

    # -------------------------------------------------------------------------
    # Public Data & Identity API
    # -------------------------------------------------------------------------

    @property
    def visible_count(self) -> int:
        """Return the number of items currently visible after filtering."""
        return self._data_store.visible_count

    @property
    def total_count(self) -> int:
        """Return the total number of stored items, including hidden ones."""
        return self._data_store.total_count

    def get(self, index: int | None = None) -> Any:
        """Return a single visible item at index, or a copy of all visible items when index is None.

        Raises:
            IndexError: If index is provided and outside [0, visible_count).
        """
        if index is not None:
            return self.get_item(index)
        return self._data_store.get_visible()

    def get_all(self) -> list[Any]:
        """Return all stored items (including hidden ones) in baseline storage order."""
        return self._data_store.get_all()

    def get_item(self, index: int) -> Any:
        """Return the record value at visible display position index.

        In 2D mode, returns a shallow list copy of the row.

        Raises:
            IndexError: If index is outside [0, visible_count).
        """
        return self._data_store.get_record(index)

    def get_displayed_label(self, index: int) -> str:
        """Return the resolved label text displayed beneath the card at index.

        Returns an empty string for blank-image cards or an unresolved label_column.

        Raises:
            IndexError: If index is outside [0, visible_count).
        """
        return self._resolve_card_label(self._data_store.get_record_raw(index))

    @overload
    def get_item_id(self, display_item: int) -> int:
        """Translate a single display position into its permanent item ID."""
        ...

    @overload
    def get_item_id(self, display_item: Sequence[int]) -> list[int]:
        """Translate multiple display positions into permanent item IDs."""
        ...

    def get_item_id(self, display_item: int | Sequence[int]) -> int | list[int]:
        """Translate one or more display positions into permanent item IDs.

        Raises:
            IndexError: If any display position is outside [0, visible_count).
        """
        if isinstance(display_item, (list, tuple, set)):
            return [self._data_store.get_record_id(idx) for idx in display_item]
        return self._data_store.get_record_id(display_item)

    @overload
    def get_item_index(self, item_id: int) -> int | None:
        """Translate a single permanent item ID to its visible display position, or None if hidden."""
        ...

    @overload
    def get_item_index(self, item_id: Sequence[int]) -> list[int | None]:
        """Translate multiple permanent item IDs to visible display positions (None for hidden items)."""
        ...

    def get_item_index(self, item_id: int | Sequence[int]) -> int | None | list[int | None]:
        """Translate permanent item ID(s) to visible display position(s).

        Returns None only for existing item IDs that are currently hidden by a filter.

        Raises:
            IndexError: If any item_id does not exist in storage.
        """
        if isinstance(item_id, (list, tuple, set)):
            return [self._data_store.get_display_index(i) for i in item_id]
        return self._data_store.get_display_index(item_id)

    def get_item_by_id(self, item_id: int) -> Any:
        """Return the item value matching the permanent item ID (even when hidden by a filter).

        Raises:
            IndexError: If item_id does not exist in storage.
        """
        return self._data_store.get_record_by_id(item_id)

    def insert_item(self, index: int | None = None, item: Any = None) -> int | None:
        """Insert an item at display position index (or append if None).

        Passing an explicit index while sorted commits the active sort into storage
        first. Out-of-range index values clamp to the start or end instead of raising.

        Returns:
            The new visible display position, or None if the active filter hides it immediately.
        """
        insert_pos, _ = self._data_store.insert(index, item, source=self)
        return insert_pos

    def update_item(self, index: int, item: Any) -> None:
        """Replace the item at display position index while preserving its permanent item ID.

        Replacing with a blank-image item automatically unchecks it.

        Raises:
            IndexError: If index is outside [0, visible_count).
        """
        _, item_id = self._data_store.update_record(index, item, source=self)
        if parse_image_cell(self._extract_image_cell(item))[0] is None:
            self._data_store.set_id_checked(item_id, False, source=self)

    def delete_items(self, item_indexes: list[int] | set[int] | int) -> None:
        """Delete one or more visible items permanently and pull following cards forward.

        Out-of-range indexes are silently ignored (never raises IndexError).
        """
        self._data_store.delete_by_display_indexes(item_indexes, source=self)

    # -------------------------------------------------------------------------
    # Configuration & Event Binding
    # -------------------------------------------------------------------------

    @override
    def cget(self, attribute_name: str) -> Any:
        """Retrieve gallery widget configuration options.

        Raises:
            ValueError: If attribute_name is not a recognized option.
        """
        if hasattr(self, "_option_getters"):
            getter = self._option_getters.get(attribute_name)
            if getter is not None:
                return getter()
        if hasattr(self, "_style") and attribute_name in STYLE_OPTIONS:
            return self._style.get_option(attribute_name)
        return super().cget(attribute_name)

    @override
    def configure(self, require_redraw: bool = False, **kwargs: Any) -> None:
        """Update gallery options and repaint in a single batched pass.

        Changing font, card_width, or card_height, or toggling top-strip visibility,
        clears cached thumbnails. Passing items resets the shared backing store in place.

        Raises:
            ValueError: If both data and items are passed, if selection_mode or
                label_alignment is invalid, or if an unknown option is given.
        """
        if "data" in kwargs and "items" in kwargs:
            raise ValueError("Cannot pass both 'data' and 'items' to CTkGallery")

        needs_redraw = require_redraw
        re_grid = False
        self._in_configure = True
        self._configure_needs_redraw = False
        try:
            for name, setter in self._option_setters.items():
                if name not in kwargs:
                    continue
                setter(kwargs.pop(name))
                needs_redraw = needs_redraw or name in _REDRAW_OPTIONS
                re_grid = re_grid or name in _REGRID_OPTIONS

            style_options = {name: kwargs.pop(name) for name in STYLE_OPTIONS if name in kwargs}
            if style_options:
                font_changed = self._style.configure_options(style_options)
                if font_changed:
                    self._thumbnail_cache.clear()
                needs_redraw = True

            if kwargs:
                if "corner_radius" in kwargs or "border_width" in kwargs:
                    re_grid = True
                super().configure(**kwargs)
                self._update_colors()
                needs_redraw = True

            needs_redraw = needs_redraw or self._configure_needs_redraw
        finally:
            self._in_configure = False
            self._configure_needs_redraw = False

        if re_grid:
            self._re_grid_components()

        if needs_redraw:
            self._redraw()

    @override
    def bind(
        self,
        sequence: str | None = None,
        command: Callable[[Any], Any] | None = None,
        add: Literal["", "+"] | bool | None = True,
    ) -> None:
        """Bind an event sequence to both the outer frame and the internal canvas."""
        super().bind(sequence, command, add=add)
        if sequence and hasattr(self, "_canvas"):
            self._canvas.bind(sequence, command, add=add)

    # -------------------------------------------------------------------------
    # Option Dispatch Tables
    # -------------------------------------------------------------------------

    def _create_option_getters(self) -> dict[str, Callable[[], Any]]:
        return {
            "data": lambda: self._data_store,
            "items": lambda: self._data_store.records,
            "headers": lambda: self._headers,
            "image_column": lambda: self._image_column,
            "label_column": lambda: self._label_column,
            "filter": lambda: self._data_store.get_filter(),
            "checked_only": lambda: self._data_store.get_checked_only(),
            "card_width": lambda: self._card_width,
            "card_height": lambda: self._card_height,
            "card_gap": lambda: self._card_gap,
            "border_spacing": lambda: self._border_spacing,
            "selection_mode": lambda: self._selection_manager.mode,
            "checkboxes": lambda: self._checkboxes,
            "expand_button": lambda: self._expand_button,
            "remove_button": lambda: self._remove_button,
            "on_check": lambda: self.on_check,
            "on_expand": lambda: self.on_expand,
            "on_remove": lambda: self.on_remove,
            "on_select": lambda: self.on_select,
            "on_double_click": lambda: self.on_double_click,
            "formatter": lambda: self._formatter,
            "image_cache_size": lambda: self._thumbnail_cache.max_size,
        }

    def _create_option_setters(self) -> dict[str, Callable[[Any], None]]:
        return {
            "data": self._configure_data,
            "items": self._configure_items,
            "headers": self._configure_headers,
            "image_column": self._configure_image_column,
            "label_column": self._configure_label_column,
            "filter": self._configure_filter,
            "checked_only": self._configure_checked_only,
            "card_width": self._configure_card_width,
            "card_height": self._configure_card_height,
            "card_gap": self._configure_card_gap,
            "border_spacing": self._configure_border_spacing,
            "selection_mode": self._selection_manager.set_mode,
            "checkboxes": self._configure_checkboxes,
            "expand_button": self._configure_expand_button,
            "remove_button": self._configure_remove_button,
            "on_check": self._configure_on_check,
            "on_expand": self._configure_on_expand,
            "on_remove": self._configure_on_remove,
            "on_select": self._configure_on_select,
            "on_double_click": self._configure_on_double_click,
            "formatter": self._configure_formatter,
            "image_cache_size": self._configure_image_cache_size,
        }

    def _configure_data(self, new_store: CTkDataStore) -> None:
        """Switch to a different CTkDataStore (no-op if unchanged).

        Moves store hooks, adopts the new store's headers if set, clears selection
        and hover state, and resets scroll position to the top.
        """
        if new_store is self._data_store:
            return
        self._detach_store_hooks(self._data_store)
        self._data_store = new_store
        if new_store.headers is not None:
            self._headers = new_store.headers
        self._selection_manager.clear()
        self._hovered_index = None
        self._scroll_controller.reset_vertical()
        self._attach_store_hooks(new_store)

    def _configure_items(self, new_items: Sequence[Any] | None) -> None:
        """Reset the backing store in place so any views sharing it update together."""
        self._data_store.reset(new_items, source=self)

    def _configure_headers(self, new_headers: Sequence[str] | None) -> None:
        self._headers = [str(h) for h in new_headers] if new_headers is not None else None
        self._data_store.set_headers(self._headers, source=self)

    def _configure_image_column(self, column: int | str | None) -> None:
        self._image_column = column

    def _configure_label_column(self, column: int | str | None) -> None:
        self._label_column = column

    def _configure_filter(self, predicate: Callable[[Any], bool] | None) -> None:
        self._data_store.set_filter(predicate, source=self)

    def _configure_checked_only(self, enabled: bool) -> None:
        self._data_store.set_checked_only(bool(enabled), source=self)

    def _configure_card_width(self, card_width: int) -> None:
        """Update card width and clear cached thumbnails when the width changes."""
        new_width = max(MIN_CARD_WIDTH, int(card_width))
        if new_width != self._card_width:
            self._card_width = new_width
            self._thumbnail_cache.clear()
            self._scroll_controller.clamp_vertical()

    def _configure_card_height(self, card_height: int) -> None:
        """Update card height and clear cached thumbnails when the height changes."""
        new_height = max(MIN_CARD_HEIGHT, int(card_height))
        if new_height != self._card_height:
            self._card_height = new_height
            self._thumbnail_cache.clear()
            self._scroll_controller.clamp_vertical()

    def _configure_card_gap(self, card_gap: int) -> None:
        self._card_gap = max(0, int(card_gap))
        self._scroll_controller.clamp_vertical()

    def _configure_border_spacing(self, border_spacing: int) -> None:
        self._border_spacing = max(0, int(border_spacing))

    def _configure_checkboxes(self, enabled: bool) -> None:
        """Toggle checkboxes and clear thumbnails only when top-strip reservation flips."""
        had_strip = self._has_top_strip()
        self._checkboxes = bool(enabled)
        if self._has_top_strip() != had_strip:
            self._thumbnail_cache.clear()

    def _configure_expand_button(self, enabled: bool) -> None:
        """Toggle expand button and clear thumbnails only when top-strip reservation flips."""
        had_strip = self._has_top_strip()
        self._expand_button = bool(enabled)
        if self._has_top_strip() != had_strip:
            self._thumbnail_cache.clear()

    def _configure_remove_button(self, enabled: bool) -> None:
        """Toggle remove button and clear thumbnails only when top-strip reservation flips."""
        had_strip = self._has_top_strip()
        self._remove_button = bool(enabled)
        if self._has_top_strip() != had_strip:
            self._thumbnail_cache.clear()

    def _configure_on_check(self, callback: Callable[[int, bool], None] | None) -> None:
        self.on_check = callback

    def _configure_on_expand(self, callback: Callable[[int], None] | None) -> None:
        self.on_expand = callback

    def _configure_on_remove(self, callback: Callable[[int], None] | None) -> None:
        self.on_remove = callback

    def _configure_on_select(self, callback: Callable[[list[int]], None] | None) -> None:
        self.on_select = callback

    def _configure_on_double_click(self, callback: Callable[[int], None] | None) -> None:
        self.on_double_click = callback

    def _configure_formatter(self, formatter: Callable[[Any], Any] | None) -> None:
        """Update the label formatter without invalidating cached thumbnails."""
        self._formatter = formatter if callable(formatter) else None

    def _configure_image_cache_size(self, cache_size: int) -> None:
        self._thumbnail_cache.set_max_size(cache_size)
