"""Virtualized data table widget for CustomTkinter.

Provides CTkTable with pinned headers, scrolling, sorting, filtering,
selection, in-place cell editing, and image-column support.
"""

import tkinter as tk
from bisect import bisect_left, bisect_right
from collections.abc import Callable, Sequence
from contextlib import suppress
from typing import Any, Final, Literal, overload, override

import customtkinter as ctk

from ctkforge.data_store import CTkDataStore, StoreChangeEvent
from ctkforge.geometry import scale
from ctkforge.image_controls import get_image_action_rects, get_image_checkbox_rect, hit_test_rect
from ctkforge.table.canvas_renderer import TableRenderer
from ctkforge.table.cell_editor import CellEditor
from ctkforge.table.column_layout import ColumnLayoutManager
from ctkforge.table.constants import (
    CELL_HORIZONTAL_PADDING,
    DEFAULT_BORDER_SPACING,
    DEFAULT_HEADER_HEIGHT,
    DEFAULT_IMAGE_CACHE_SIZE,
    DEFAULT_OVERSCAN_COLS,
    DEFAULT_OVERSCAN_ROWS,
    DEFAULT_ROW_HEIGHT,
    DEFAULT_TABLE_HEIGHT,
    DEFAULT_TABLE_WIDTH,
    IMAGE_ACTION_ICON_GAP,
    IMAGE_CELL_VERTICAL_PADDING,
    IMAGE_CHECKBOX_GAP,
    IMAGE_CHECKBOX_HIT_PADDING,
    IMAGE_CHECKBOX_SIZE,
    IMAGE_LABEL_GAP,
    MIN_HEADER_HEIGHT,
    MIN_ROW_HEIGHT,
    TK_CONTROL_MASK,
    TK_SHIFT_MASK,
)
from ctkforge.table.header_controller import HeaderController
from ctkforge.table.keyboard_router import KeyboardRouter
from ctkforge.table.scroll_controller import ScrollController
from ctkforge.table.selection_manager import SelectionManager
from ctkforge.table.style_resolver import STYLE_OPTIONS, StyleResolver
from ctkforge.thumbnail_cache import ThumbnailCache, parse_image_cell, resolve_image_label

__all__ = ["CTkTable"]

type ColumnType = Literal["text", "image"]
_VALID_COLUMN_TYPES: Final[frozenset[str]] = frozenset({"text", "image"})

_REDRAW_OPTIONS: Final[frozenset[str]] = frozenset(
    {
        "data",
        "values",
        "headers",
        "show_headers",
        "show_columns",
        "column_widths",
        "selection_target",
        "selection_mode",
        "row_height",
        "header_height",
        "border_spacing",
        "sort_key",
        "filter",
        "checked_only",
        "formatters",
        "column_types",
        "image_checkboxes",
        "image_expand_button",
        "image_remove_button",
    }
)

_REGRID_OPTIONS: Final[frozenset[str]] = frozenset(
    {
        "headers",
        "show_headers",
        "border_spacing",
    }
)
_RESIZE_SETTLE_DELAY_MS: Final[int] = 100


class CTkTable(ctk.CTkFrame):
    """Scrollable data table widget for CustomTkinter with sorting, filtering, selection, cell editing, and image columns."""

    def __init__(
        self,
        master: Any,
        # Widget Frame & Layout
        width: int = DEFAULT_TABLE_WIDTH,
        height: int = DEFAULT_TABLE_HEIGHT,
        corner_radius: int | None = None,
        border_width: int | None = None,
        border_spacing: int = DEFAULT_BORDER_SPACING,
        fg_color: str | tuple[str, str] | None = None,
        border_color: str | tuple[str, str] | None = None,
        # Column Headers
        headers: list[str] | dict[int | str, str] | None = None,
        show_headers: bool | None = None,
        header_height: int = DEFAULT_HEADER_HEIGHT,
        header_fg_color: str | tuple[str, str] | None = None,
        header_text_color: str | tuple[str, str] | dict[int | str, str | tuple[str, str]] | None = None,
        header_font: tuple[str, int] | ctk.CTkFont | str | dict[int | str, Any] | None = None,
        header_sortable: bool | dict[int | str, bool] = True,
        header_hover_color: str | tuple[str, str] | None = None,
        header_alignment: Literal["left", "center", "right"]
        | dict[int | str, Literal["left", "center", "right"]] = "left",
        # Dataset, Rows & Columns
        values: list[list[Any]] | None = None,
        data: CTkDataStore | None = None,
        filter: Callable[[list[Any]], bool] | None = None,
        checked_only: bool = False,
        show_columns: bool | dict[int | str, bool] = True,
        column_widths: int | Literal["fill"] | dict[int | str, int | Literal["fill"]] | None = None,
        sort_key: Literal["str", "int", "float", "iso_date"]
        | Callable[[Any], Any]
        | dict[int | str, Literal["str", "int", "float", "iso_date"] | Callable[[Any], Any]]
        | None = None,
        cell_alignment: Literal["left", "center", "right"]
        | dict[int | str, Literal["left", "center", "right"]]
        | None = None,
        text_color: str | tuple[str, str] | dict[int | str, str | tuple[str, str]] | None = None,
        font: tuple[str, int] | ctk.CTkFont | str | dict[int | str, Any] | None = None,
        row_height: int = DEFAULT_ROW_HEIGHT,
        row_color: str | tuple[str, str] | None = None,
        alternate_row_color: str | tuple[str, str] | None = None,
        # Selection & Interaction
        selection_target: Literal["row", "cell"] = "row",
        selection_mode: Literal["single", "multiple", "none"] = "single",
        selected_color: str | tuple[str, str] | None = None,
        selected_text_color: str | tuple[str, str] | None = None,
        on_select: Callable[[Any], None] | None = None,
        copyable: bool = False,
        # In-Place Cell Editing
        editable: bool | dict[int | str, bool] = False,
        on_cell_edit: Callable[[int, int, Any, Any], None] | None = None,
        # Cell Presentation & Formatting
        formatters: Callable[[Any], Any] | dict[int | str, Callable[[Any], Any]] | None = None,
        # Column Types & Double-Click Hook
        column_types: ColumnType | dict[int | str, ColumnType] = "text",
        image_cache_size: int = DEFAULT_IMAGE_CACHE_SIZE,
        image_checkboxes: bool = False,
        on_image_check: Callable[[int, bool], None] | None = None,
        image_expand_button: bool = False,
        image_remove_button: bool = False,
        on_image_expand: Callable[[int, int], None] | None = None,
        on_image_remove: Callable[[int, int], None] | None = None,
        on_cell_double_click: Callable[[int, int], None] | None = None,
        **kwargs: Any,
    ) -> None:
        """Create a scrollable data table widget with headers, sorting, filtering, selection, and cell editing.

        See ``docs/table.md`` for the full parameter reference.

        ``data`` and ``values`` are mutually exclusive. Passing ``headers``,
        ``sort_key``, ``filter``, or ``checked_only=True`` alongside an existing
        ``data`` store updates that shared store in place. ``show_headers`` defaults
        to True whenever headers exist and False otherwise. ``row_height``,
        ``header_height``, and ``border_spacing`` are clamped to their minimums.

        Raises:
            ValueError: If both ``data`` and ``values`` are passed, if ``data`` is
                not tabular (2D) row data, or if ``selection_target``,
                ``selection_mode``, or ``column_types`` has an invalid value.
        """
        if data is not None and values is not None:
            raise ValueError("Cannot pass both 'data' and 'values' to CTkTable")

        theme = ctk.ThemeManager.theme
        resolved_corner_radius = theme["CTkFrame"]["corner_radius"] if corner_radius is None else corner_radius
        resolved_border_width = theme["CTkFrame"]["border_width"] if border_width is None else border_width
        resolved_fg_color = theme["CTkFrame"]["fg_color"] if fg_color is None else fg_color
        resolved_border_color = theme["CTkFrame"]["border_color"] if border_color is None else border_color

        self._border_spacing: int = max(0, border_spacing)
        self._overscan_rows: int = DEFAULT_OVERSCAN_ROWS
        self._overscan_cols: int = DEFAULT_OVERSCAN_COLS
        self._destroyed: bool = False
        self._in_configure: bool = False
        self._configure_needs_redraw: bool = False
        self._configure_regrid: bool = False
        self._resize_defer_active: bool = False
        self._resize_settle_after_id: str | None = None
        self._settled_image_widths: dict[int, int] | None = None
        self._cell_text_colors: dict[int, dict[int, Any]] = {}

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

        self._selection_manager = SelectionManager(
            target=selection_target,
            mode=selection_mode,
        )
        self._renderer = TableRenderer()

        self._headers: list[str] | None = None
        if headers is not None:
            initial_cols = len(values[0]) if (values and len(values) > 0 and values[0]) else 0
            self._apply_headers(headers, initial_cols=initial_cols)
        elif data is not None and data.headers is not None:
            self._headers = data.headers
        self._show_headers: bool = (self._headers is not None) if show_headers is None else bool(show_headers)

        self._style = StyleResolver(
            options={
                "font": font,
                "header_font": header_font,
                "text_color": text_color,
                "header_text_color": header_text_color,
                "selected_color": selected_color,
                "selected_text_color": selected_text_color,
                "header_fg_color": header_fg_color,
                "row_color": row_color,
                "alternate_row_color": alternate_row_color,
                "header_hover_color": header_hover_color,
                "cell_alignment": cell_alignment,
                "header_alignment": header_alignment,
            },
            divider_color=resolved_border_color,
            get_headers=lambda: self._headers,
            get_total_cols=self._get_total_cols,
            get_frame_color=lambda: self._fg_color,
            apply_font_scaling=self._apply_font_scaling,
        )

        # Column type rules must be ready before the data store and layout manager query _is_image_column
        self._column_types_default: ColumnType = "text"
        self._column_types_cols: dict[int, ColumnType] = {}
        self._raw_column_types: ColumnType | dict[int | str, ColumnType] = column_types
        self._set_column_types_rules(column_types)
        self._image_checkboxes: bool = bool(image_checkboxes)
        self.on_image_check: Callable[[int, bool], None] | None = on_image_check
        self._image_expand_button: bool = bool(image_expand_button)
        self._image_remove_button: bool = bool(image_remove_button)
        self.on_image_expand: Callable[[int, int], None] | None = on_image_expand
        self.on_image_remove: Callable[[int, int], None] | None = on_image_remove
        self.on_cell_double_click: Callable[[int, int], None] | None = on_cell_double_click

        self._raw_sort_key = sort_key
        normalized_sort_key = self._normalize_sort_key_for_model(sort_key)
        if data is not None:
            self._data_store: CTkDataStore = data
            if headers is not None:
                self._data_store.set_headers(self._headers, source=self)
            if not self._data_store.is_tabular:
                raise ValueError(
                    "CTkTable requires multi-column (2D) row data. "
                    "Create the gallery with headers=[...] and row lists "
                    "(for example [[path, name], ...]) before linking a CTkTable."
                )
            if sort_key is not None:
                self._data_store.set_sort_key_rules(normalized_sort_key)
            if filter is not None:
                self._data_store.set_filter(filter, source=self)
            if checked_only:
                self._data_store.set_checked_only(True, source=self)
        else:
            self._data_store = CTkDataStore(
                records=values,
                headers=self._headers,
                sort_key=normalized_sort_key,
                filter=filter,
                checked_only=checked_only,
                is_tabular=True,
            )
        self._attach_store_hooks(self._data_store)

        self._raw_formatters = dict(formatters) if isinstance(formatters, dict) else formatters
        self._formatter_default: Callable[[Any], Any] | None = None
        self._formatter_cols: dict[int, Callable[[Any], Any]] = {}
        self._set_formatter_rules(formatters)

        self._layout_mgr = ColumnLayoutManager(
            self,
            self._data_store,
            show_columns=show_columns,
            column_widths=column_widths,
            get_total_cols=self._get_total_cols,
            get_headers=lambda: self._headers,
            get_canvas_width=lambda: self._table_canvas.winfo_width(),
            normalize_scoped_dict=self._style.normalize_scoped_dict,
            resolve_col_index=self._style.resolve_col_index,
            create_text_measure_lookup=self._style.create_text_measure_lookup,
            on_layout_changed=self._redraw,
            is_column_sortable=lambda c: self.is_column_sortable(c),
            format_cell=self._format_cell,
            is_image_column=self._is_image_column,
        )

        self._editable_default: bool = False
        self._editable_cols: dict[int, bool] = {}
        self._raw_editable = editable
        self._set_editable_rules(editable)
        self.on_cell_edit: Callable[[int, int, Any, Any], None] | None = on_cell_edit

        self._row_height: int = max(MIN_ROW_HEIGHT, row_height)
        self._header_height: int = max(MIN_HEADER_HEIGHT, header_height)
        self.on_select: Callable[[Any], None] | None = on_select
        self._copyable: bool = copyable

        self._create_widgets()

        self._thumbnail_cache = ThumbnailCache(
            master=self._table_canvas,
            max_size=image_cache_size,
            on_ready=self._on_thumbnails_ready,
        )

        self._scroll_controller = self._create_scroll_controller()

        self._editor = CellEditor(
            canvas=self._table_canvas,
            on_commit=self._commit_edit,
            on_cancel=self._cancel_edit,
        )

        self._keyboard_router = self._create_keyboard_router()

        self._header_controller = self._create_header_controller(header_sortable)

        self._option_setters = self._create_option_setters()
        self._option_getters = self._create_option_getters()

        self._re_grid_components()
        self._setup_event_bindings()
        self._update_colors()

    # -------------------------------------------------------------------------
    # Component Construction
    # -------------------------------------------------------------------------

    def _create_widgets(self) -> None:
        self.grid_propagate(False)
        self.grid_rowconfigure(0, weight=0)
        self.grid_rowconfigure(1, weight=1)
        self.grid_rowconfigure(2, weight=0)
        self.grid_columnconfigure(0, weight=1)
        self.grid_columnconfigure(1, weight=0)

        self._header_canvas = tk.Canvas(
            self,
            highlightthickness=0,
            bd=0,
            height=scale(self, self._header_height),
        )
        self._header_corner = tk.Frame(self, highlightthickness=0, bd=0)
        self._table_canvas = tk.Canvas(self, highlightthickness=0, bd=0, takefocus=1)

        self._v_scrollbar = ctk.CTkScrollbar(self, orientation="vertical")
        self._h_scrollbar = ctk.CTkScrollbar(self, orientation="horizontal")
        self._bottom_corner = tk.Frame(self, highlightthickness=0, bd=0)

    def _create_scroll_controller(self) -> ScrollController:
        return ScrollController(
            self,
            self._table_canvas,
            self._header_canvas,
            self._v_scrollbar,
            self._h_scrollbar,
            self._data_store,
            self._layout_mgr,
            get_row_height=self._get_scaled_row_height,
            commit_edit=self._commit_edit,
            redraw=self._redraw,
            on_viewport_resized=self._on_viewport_resized,
        )

    def _create_keyboard_router(self) -> KeyboardRouter:
        return KeyboardRouter(
            self._data_store,
            self._selection_manager,
            self._layout_mgr,
            get_page_row_count=self._scroll_controller.get_page_row_count,
            is_editing=lambda: self._editor.is_editing,
            is_copyable=lambda: self._copyable,
            scroll_to=self._scroll_controller.scroll_to,
            start_editing=self._start_editing,
            cancel_edit=self._cancel_edit,
            select_all=self.select_all,
            clear_selection=self.clear_selection,
            copy_selection=self.copy_selection,
            notify_selection_changed=self._notify_command,
            redraw=self._redraw,
        )

    def _create_header_controller(self, header_sortable: bool | dict[int | str, bool]) -> HeaderController:
        return HeaderController(
            self,
            self._header_canvas,
            self._data_store,
            self._layout_mgr,
            header_sortable=header_sortable,
            normalize_scoped_dict=self._style.normalize_scoped_dict,
            is_header_visible=lambda: self._show_headers,
            has_hover_color=lambda: self._style.has_header_hover_color,
            get_canvas_width=lambda: self._table_canvas.winfo_width(),
            get_scroll_x=lambda: self._scroll_controller.scroll_x,
            sort_by=lambda col, ascending: self.sort_by(col, ascending=ascending),
            clear_sort=self.clear_sort,
            redraw_header=self._redraw_header,
            redraw=self._redraw,
            is_image_column=self._is_image_column,
            on_drag_redraw=self._scroll_controller.schedule_redraw,
            on_resize_end=self._on_column_resize_end,
        )

    # -------------------------------------------------------------------------
    # Event Bindings Setup
    # -------------------------------------------------------------------------

    def _setup_event_bindings(self) -> None:
        self._scroll_controller.bind_events()

        self._table_canvas.bind("<Button-1>", self._on_body_click)
        self._table_canvas.bind("<Double-Button-1>", self._on_body_double_click)

        self._keyboard_router.bind_to(self._table_canvas)

        self._header_controller.bind_events()

    # -------------------------------------------------------------------------
    # Scoped Attribute Normalization
    # -------------------------------------------------------------------------

    def _normalize_sort_key_for_model(self, sort_key: Any) -> Any:
        """Translate header title keys in sort_key dictionary to logical column indexes."""
        if isinstance(sort_key, dict):
            default_val, resolved = self._style.normalize_scoped_dict(sort_key)
            result: dict[int | str, Any] = dict(resolved)
            if default_val is not None:
                result["default"] = default_val
            return result
        return sort_key

    def _re_normalize_scoped_attributes(self) -> None:
        """Re-normalize active scoped attribute dictionaries whenever headers change."""
        self._layout_mgr.reapply_show_columns_rules()
        self._set_column_types_rules(self._raw_column_types)
        self._set_formatter_rules(self._raw_formatters)
        self._set_editable_rules(self._raw_editable)
        self._header_controller.reapply_sortable_rules()
        self._style.update_colors()
        self._style.update_fonts()
        self._data_store.set_sort_key_rules(self._normalize_sort_key_for_model(self._raw_sort_key))

    def _attach_store_hooks(self, store: CTkDataStore) -> None:
        store.register_image_column_predicate(self._is_image_column)
        store.subscribe(self._on_store_change)

    def _detach_store_hooks(self, store: CTkDataStore) -> None:
        store.unsubscribe(self._on_store_change)
        store.unregister_image_column_predicate(self._is_image_column)

    def _on_store_change(self, event: StoreChangeEvent) -> None:
        """Sync table state, selection, colors, scroll, and display when the backing store changes."""
        if self._destroyed or not self.winfo_exists():
            return

        kind = event.kind
        should_notify = False
        should_redraw = True

        if kind == "reset":
            self._cancel_edit()
            had_selection = bool(self._selection_manager.selected_rows or self._selection_manager.selected_cells)
            self._cell_text_colors.clear()
            self._selection_manager.clear()
            self._scroll_controller.reset_vertical()
            should_notify = had_selection
        elif kind == "headers":
            if event.source is self:
                return
            self._headers = self._data_store.headers
            self._show_headers = self._headers is not None
            self._re_normalize_scoped_attributes()
            if self._in_configure:
                self._configure_regrid = True
            else:
                self._re_grid_components()
        elif kind in ("filter", "sort"):
            self._cancel_edit()
            should_notify = self._selection_manager.remap_rows(
                event.old_view_ids,
                event.new_view_ids,
                snap_removed_focus=False,
            )
            self._scroll_controller.reset_vertical()
        elif kind == "commit_sort":
            pass
        elif kind in ("insert", "update"):
            if event.source is not self:
                self._cancel_edit()
            should_notify = self._selection_manager.remap_rows(
                event.old_view_ids,
                event.new_view_ids,
                snap_removed_focus=False,
            )
            self._scroll_controller.clamp_vertical()
        elif kind == "delete":
            self._cancel_edit()
            for deleted_id in event.deleted_ids:
                self._cell_text_colors.pop(deleted_id, None)
            selection_changed = self._selection_manager.remap_rows(
                event.old_view_ids,
                event.new_view_ids,
                snap_removed_focus=True,
            )
            self._scroll_controller.clamp_vertical()
            should_notify = selection_changed or (event.source is self)
        elif kind == "check":
            if event.old_view_ids or event.new_view_ids:
                should_notify = self._selection_manager.remap_rows(
                    event.old_view_ids,
                    event.new_view_ids,
                    snap_removed_focus=False,
                )
                self._scroll_controller.clamp_vertical()

        if self._in_configure:
            if should_redraw:
                self._configure_needs_redraw = True
        elif should_redraw:
            self._redraw()

        if should_notify:
            self._notify_command()

    def _update_colors(self) -> None:
        """Refresh the ready-to-draw colors and repaint the canvas backgrounds to match the frame."""
        self._style.update_colors()
        canvas_bg = self._style.get_canvas_background()
        for surface in (self._table_canvas, self._header_canvas, self._header_corner, self._bottom_corner):
            surface.configure(bg=canvas_bg)

    @override
    def _set_appearance_mode(self, mode_string: str) -> None:
        super()._set_appearance_mode(mode_string)
        self._update_colors()
        self._redraw()

    @override
    def _set_scaling(self, *args: Any, **kwargs: Any) -> None:
        """Clear cached thumbnails (sized for the old DPI), rebuild fonts, re-grid, and repaint on scale changes."""
        super()._set_scaling(*args, **kwargs)
        self._thumbnail_cache.clear()
        self._style.update_fonts()
        self._re_grid_components()
        self._redraw()

    def _apply_headers(self, headers: list[str] | dict[int | str, str] | None, initial_cols: int = 0) -> None:
        """Replace headers from a list/None, or patch existing headers from a dict ('default' fills all slots)."""
        if headers is None:
            self._headers = None
            return

        if isinstance(headers, (list, tuple)):
            self._headers = [str(h) for h in headers]
            return

        if isinstance(headers, dict):
            if self._headers is not None:
                new_headers = list(self._headers)
                if "default" in headers:
                    new_headers = [str(headers["default"])] * len(new_headers)
            else:
                total_cols = max(initial_cols, self._get_total_cols())
                max_key = -1
                for k in headers:
                    if str(k).lower() != "default":
                        try:
                            max_key = max(max_key, int(k))
                        except (ValueError, TypeError):
                            pass
                needed = max(total_cols, max_key + 1)
                default_title = str(headers.get("default", ""))
                new_headers = [default_title] * needed

            for k, v in headers.items():
                if str(k).lower() == "default":
                    continue
                try:
                    idx = int(k)
                    if idx >= len(new_headers):
                        new_headers.extend([""] * (idx + 1 - len(new_headers)))
                    if 0 <= idx < len(new_headers):
                        new_headers[idx] = str(v)
                except (ValueError, TypeError):
                    pass

            self._headers = new_headers

    def _get_border_spacing(self) -> int:
        """Add ``_border_width`` to ``_border_spacing`` and return the scaled outer gap in pixels."""
        border = int(self._border_width) if self._border_width else 0
        raw_spacing = self._border_spacing + border
        return scale(self, raw_spacing)

    def _re_grid_components(self) -> None:
        spacing = self._get_border_spacing()

        if self._show_headers:
            self._header_canvas.grid(row=0, column=0, sticky="nsew", padx=(spacing, 0), pady=(spacing, 0))
            self._header_corner.grid(row=0, column=1, sticky="nsew", padx=(0, spacing), pady=(spacing, 0))
            body_pady = (0, 0)
        else:
            self._header_canvas.grid_remove()
            self._header_corner.grid_remove()
            body_pady = (spacing, 0)

        self._table_canvas.grid(row=1, column=0, sticky="nsew", padx=(spacing, 0), pady=body_pady)
        self._v_scrollbar.grid(row=1, column=1, sticky="ns", padx=(0, spacing), pady=body_pady)
        self._h_scrollbar.grid(row=2, column=0, sticky="ew", padx=(spacing, 0), pady=(0, spacing))
        self._bottom_corner.grid(row=2, column=1, sticky="nsew", padx=(0, spacing), pady=(0, spacing))

    def _get_scaled_row_height(self) -> int:
        return scale(self, self._row_height)

    def _get_scaled_header_height(self) -> int:
        return scale(self, self._header_height)

    def _get_total_cols(self) -> int:
        """Return the total number of columns defined by headers or dataset values."""
        if self._headers is not None:
            return len(self._headers)
        if hasattr(self, "_data_store") and self._data_store.total_count > 0:
            first_row = self._data_store.records[0]
            if isinstance(first_row, (list, tuple)):
                return len(first_row)
        return 0

    # -------------------------------------------------------------------------
    # Scrolling & Viewport Positioning
    # -------------------------------------------------------------------------

    def _get_current_image_column_widths(self, visible_cols: list[int], col_widths: list[int]) -> dict[int, int]:
        return {col: col_widths[idx] for idx, col in enumerate(visible_cols) if self._is_image_column(col)}

    def _cancel_resize_settle_timer(self) -> None:
        if self._resize_settle_after_id is not None:
            with suppress(tk.TclError):
                self.after_cancel(self._resize_settle_after_id)
            self._resize_settle_after_id = None

    def _on_resize_settled(self) -> None:
        """Resume thumbnail queuing after viewport resize stops changing image column widths."""
        self._resize_settle_after_id = None
        self._resize_defer_active = False
        if not self._destroyed and self.winfo_exists():
            self._redraw()

    def _on_column_resize_end(self) -> None:
        """Resume thumbnail queuing as soon as a column divider drag ends."""
        if not self._destroyed and self.winfo_exists():
            self._redraw()

    def _on_thumbnails_ready(self) -> None:
        if not self._destroyed:
            self._redraw()

    def _on_viewport_resized(self) -> None:
        """Sync header height, defer thumbnail loads while image column widths change, and repaint."""
        if self._destroyed or not self.winfo_exists():
            return
        self._header_canvas.configure(height=self._get_scaled_header_height())

        if self._settled_image_widths is not None:
            canvas_w = self._table_canvas.winfo_width()
            if canvas_w > 1:
                visible_cols = self._layout_mgr.get_visible_columns()
                col_widths, _ = self._layout_mgr.calculate_geometry(canvas_w)
                current_widths = self._get_current_image_column_widths(visible_cols, col_widths)
                if current_widths != self._settled_image_widths:
                    self._resize_defer_active = True
                    self._cancel_resize_settle_timer()
                    with suppress(tk.TclError):
                        self._resize_settle_after_id = self.after(_RESIZE_SETTLE_DELAY_MS, self._on_resize_settled)

        self._redraw()

    def scroll_to(self, row: int | None = None, col: int | str | None = None) -> None:
        """Scroll just far enough to show ``row`` and ``col``.

        No-op before the canvas is laid out (width or height <= 1), or when
        ``row`` is None and ``col`` is hidden or does not resolve. Out-of-range
        rows are clamped to the visible range.
        """
        resolved_col = self._style.resolve_col_index(col) if col is not None else None
        if row is None and col is not None and resolved_col is None:
            return
        self._scroll_controller.scroll_to(row, resolved_col)

    # -------------------------------------------------------------------------
    # In-Place Editing Lifecycle
    # -------------------------------------------------------------------------

    def _set_formatter_rules(
        self,
        formatters: Callable[[Any], Any] | dict[int | str, Callable[[Any], Any]] | None,
    ) -> None:
        self._raw_formatters = dict(formatters) if isinstance(formatters, dict) else formatters
        if callable(formatters):
            self._formatter_default = formatters
            self._formatter_cols.clear()
        elif isinstance(formatters, dict):
            default_val, resolved = self._style.normalize_scoped_dict(formatters)
            self._formatter_default = default_val if callable(default_val) else None
            self._formatter_cols = {k: v for k, v in resolved.items() if callable(v)}
        else:
            self._formatter_default = None
            self._formatter_cols.clear()

    def _has_formatter(self, col: int) -> bool:
        return col in self._formatter_cols or self._formatter_default is not None

    @staticmethod
    def _normalize_column_type(value: Any) -> ColumnType:
        if isinstance(value, str):
            normalized = value.lower().strip()
            if normalized in _VALID_COLUMN_TYPES:
                return normalized  # type: ignore[return-value]
        expected = ", ".join(sorted(_VALID_COLUMN_TYPES))
        raise ValueError(f"Invalid column type {value!r}; expected one of: {expected}")

    def _set_column_types_rules(self, column_types: ColumnType | dict[int | str, ColumnType]) -> None:
        self._raw_column_types = column_types
        self._column_types_default = "text"
        self._column_types_cols.clear()
        if isinstance(column_types, dict):
            default_val, resolved = self._style.normalize_scoped_dict(column_types)
            if default_val is not None:
                self._column_types_default = self._normalize_column_type(default_val)
            for col_idx, col_type in resolved.items():
                self._column_types_cols[col_idx] = self._normalize_column_type(col_type)
        else:
            self._column_types_default = self._normalize_column_type(column_types)

    def _is_image_column(self, col: int) -> bool:
        return self._column_types_cols.get(col, self._column_types_default) == "image"

    def _get_first_visible_image_column(self) -> int | None:
        """Return the first visible image column index, which owns the row checkbox."""
        for col in self._layout_mgr.get_visible_columns():
            if self._is_image_column(col):
                return col
        return None

    def _format_cell(self, col: int, value: Any) -> str:
        """Format a cell value for display (uses image labels for image columns, maps None to '', and falls back to str() on formatter errors)."""
        formatter = self._formatter_cols.get(col, self._formatter_default)
        if self._is_image_column(col):
            return resolve_image_label(value, formatter)
        if formatter is not None:
            try:
                res = formatter(value)
                return "" if res is None else str(res)
            except Exception:
                return str(value)
        return str(value)

    def _set_editable_rules(self, editable: bool | dict[int | str, bool]) -> None:
        self._raw_editable = editable
        self._editable_default = False
        self._editable_cols.clear()
        if isinstance(editable, dict):
            default_val, resolved = self._style.normalize_scoped_dict(editable)
            if default_val is not None:
                self._editable_default = bool(default_val)
            for k, v in resolved.items():
                self._editable_cols[k] = bool(v)
        else:
            self._editable_default = bool(editable)

    def _has_editable_cells(self) -> bool:
        total_cols = self._get_total_cols()
        if total_cols == 0:
            return self._editable_default
        return any(self._is_column_editable(c) for c in range(total_cols))

    def _is_column_editable(self, col: int) -> bool:
        """Check whether a column is editable (image columns always False > explicit per-column rule > formatted columns default False > default)."""
        if self._is_image_column(col):
            return False
        if col in self._editable_cols:
            return self._editable_cols[col]
        if self._has_formatter(col):
            return False
        return self._editable_default

    def _start_editing(self, visual_row: int, col: int) -> None:
        """Commit any open edit, scroll the cell into view, and open the floating editor (no-op if hidden, non-editable, or out of range)."""
        if not self._is_column_editable(col):
            return
        if not (0 <= visual_row < self._data_store.visible_count and 0 <= col < self._get_total_cols()):
            return

        self._commit_edit()
        self.scroll_to(row=visual_row, col=col)

        canvas_width = self._table_canvas.winfo_width()
        visible_cols = self._layout_mgr.get_visible_columns()
        if col not in visible_cols:
            return
        col_widths, col_offsets = self._layout_mgr.calculate_geometry(canvas_width)
        v_idx = visible_cols.index(col)
        scaled_row = self._get_scaled_row_height()

        x_left = col_offsets[v_idx] - self._scroll_controller.scroll_x
        col_w = col_widths[v_idx]
        y_top = visual_row * scaled_row - self._scroll_controller.scroll_y

        try:
            current_val = str(self._data_store.get_cell(visual_row, col))
        except IndexError:
            current_val = ""

        border_color_hex = self._style.colors["selected_bg"]
        cell_font = self._style.get_column_font(col)
        cell_align = self._style.get_column_alignments().get(col, "left")

        self._editor.start_editing(
            display_row=visual_row,
            col_index=col,
            initial_value=current_val,
            x_left=x_left,
            y_top=y_top,
            width=col_w,
            height=scaled_row,
            font=cell_font,
            border_color=border_color_hex,
            justify=cell_align,  # type: ignore[arg-type]
        )

    def _commit_edit(self) -> None:
        """Save edited text, bake sort if editing active sort column, and destroy editor."""
        if not self._editor.is_editing:
            return

        active_cell = self._editor.editing_cell
        if active_cell is None:
            return

        visual_r, c = active_cell
        new_val = self._editor.get_text()

        try:
            old_val = self._data_store.get_cell(visual_r, c)
        except IndexError:
            old_val = ""

        # Close the editor widget before updating the store so re-entrant store events see editing=False
        self._editor.destroy_editor()

        if new_val != str(old_val):
            old_val, row_id = self._data_store.update_cell(
                visual_r,
                c,
                new_val,
                commit_sort_on_sorted_col=True,
                source=self,
            )
            if self.on_cell_edit is not None:
                self.on_cell_edit(row_id, c, old_val, new_val)

        with suppress(tk.TclError):
            self._table_canvas.focus_set()
        self._redraw()

    def _cancel_edit(self) -> None:
        self._editor.destroy_editor()
        with suppress(tk.TclError):
            self._table_canvas.focus_set()
        self._redraw()

    # -------------------------------------------------------------------------
    # Mouse & Keyboard Event Handlers
    # -------------------------------------------------------------------------

    def _get_cell_at(self, pixel_x: float, pixel_y: float) -> tuple[int, int] | None:
        if self._data_store.visible_count == 0:
            return None

        canvas_width = self._table_canvas.winfo_width()
        visible_cols = self._layout_mgr.get_visible_columns()
        _, col_offsets = self._layout_mgr.calculate_geometry(canvas_width)
        scaled_row = self._get_scaled_row_height()

        row = int((pixel_y + self._scroll_controller.scroll_y) // scaled_row)
        v_idx = bisect_right(col_offsets, pixel_x + self._scroll_controller.scroll_x) - 1

        if 0 <= row < self._data_store.visible_count and 0 <= v_idx < len(visible_cols):
            return (row, visible_cols[v_idx])
        return None

    def _hit_test_image_checkbox(self, pixel_x: float, pixel_y: float) -> int | None:
        """Return display_row when a pointer position hits the row checkbox in the first visible image column."""
        if not self._image_checkboxes:
            return None

        first_image_col = self._get_first_visible_image_column()
        if first_image_col is None:
            return None

        cell = self._get_cell_at(pixel_x, pixel_y)
        if cell is None:
            return None

        display_row, col = cell
        if col != first_image_col:
            return None

        try:
            raw_val = self._data_store.get_cell(display_row, col)
        except IndexError:
            return None
        if parse_image_cell(raw_val)[0] is None:
            return None

        visible_cols = self._layout_mgr.get_visible_columns()
        if col not in visible_cols:
            return None
        _, col_offsets = self._layout_mgr.calculate_geometry(self._table_canvas.winfo_width())
        v_idx = visible_cols.index(col)
        x_left = col_offsets[v_idx] - self._scroll_controller.scroll_x
        y_top = display_row * self._get_scaled_row_height() - self._scroll_controller.scroll_y

        checkbox_rect = get_image_checkbox_rect(
            x_left,
            y_top,
            scale(self, CELL_HORIZONTAL_PADDING),
            scale(self, IMAGE_CELL_VERTICAL_PADDING),
            scale(self, IMAGE_CHECKBOX_SIZE),
        )
        if hit_test_rect(pixel_x, pixel_y, checkbox_rect, scale(self, IMAGE_CHECKBOX_HIT_PADDING)):
            return display_row
        return None

    def _has_image_top_strip(self) -> bool:
        """Return whether image cells currently reserve the top strip for controls."""
        return self._image_checkboxes or self._image_expand_button or self._image_remove_button

    def _hit_test_image_action(self, pixel_x: float, pixel_y: float) -> tuple[str, int, int] | None:
        if not (self._image_expand_button or self._image_remove_button):
            return None

        cell = self._get_cell_at(pixel_x, pixel_y)
        if cell is None:
            return None

        display_row, col = cell
        if not self._is_image_column(col):
            return None

        try:
            raw_val = self._data_store.get_cell(display_row, col)
        except IndexError:
            return None
        if parse_image_cell(raw_val)[0] is None:
            return None

        visible_cols = self._layout_mgr.get_visible_columns()
        if col not in visible_cols:
            return None
        _, col_offsets = self._layout_mgr.calculate_geometry(self._table_canvas.winfo_width())
        v_idx = visible_cols.index(col)
        x_right = col_offsets[v_idx + 1] - self._scroll_controller.scroll_x
        y_top = display_row * self._get_scaled_row_height() - self._scroll_controller.scroll_y

        action_rects = get_image_action_rects(
            x_right,
            y_top,
            scale(self, CELL_HORIZONTAL_PADDING),
            scale(self, IMAGE_CELL_VERTICAL_PADDING),
            scale(self, IMAGE_CHECKBOX_SIZE),
            scale(self, IMAGE_ACTION_ICON_GAP),
            has_expand=self._image_expand_button,
            has_remove=self._image_remove_button,
        )
        pad = scale(self, IMAGE_CHECKBOX_HIT_PADDING)
        for action_name, rect in action_rects.items():
            if hit_test_rect(pixel_x, pixel_y, rect, pad):
                return (action_name, display_row, col)
        return None

    def _on_body_click(self, event: Any) -> None:
        """Handle image checkbox/action clicks, or select the clicked row or cell."""
        self._commit_edit()
        with suppress(tk.TclError):
            self._table_canvas.focus_set()

        checkbox_hit_row = self._hit_test_image_checkbox(event.x, event.y)
        if checkbox_hit_row is not None:
            new_state, row_id = self._data_store.toggle_checked(checkbox_hit_row, source=self)
            if self.on_image_check is not None:
                self.on_image_check(row_id, new_state)
            return

        action_hit = self._hit_test_image_action(event.x, event.y)
        if action_hit is not None:
            action_name, hit_row, hit_col = action_hit
            row_id = self._data_store.get_record_id(hit_row)
            if action_name == "expand" and self.on_image_expand is not None:
                self.on_image_expand(row_id, hit_col)
            elif action_name == "remove" and self.on_image_remove is not None:
                self.on_image_remove(row_id, hit_col)
            return

        if self._selection_manager.mode == "none":
            return

        cell = self._get_cell_at(event.x, event.y)
        if cell is None:
            return

        clicked_r, clicked_c = cell
        is_ctrl = bool(event.state & TK_CONTROL_MASK)
        is_shift = bool(event.state & TK_SHIFT_MASK)

        self._selection_manager.apply_click(clicked_r, clicked_c, is_ctrl=is_ctrl, is_shift=is_shift)
        self._notify_command()
        self._redraw()

    def _on_body_double_click(self, event: Any) -> None:
        """Open the cell editor for editable cells or fire on_cell_double_click for read-only cells."""
        self._commit_edit()
        if (
            self._hit_test_image_checkbox(event.x, event.y) is not None
            or self._hit_test_image_action(event.x, event.y) is not None
        ):
            return

        cell = self._get_cell_at(event.x, event.y)
        if cell is None:
            return

        display_row, col = cell
        if self._is_column_editable(col):
            self._start_editing(display_row, col)
        elif self.on_cell_double_click is not None:
            row_id = self._data_store.get_record_id(display_row)
            self.on_cell_double_click(row_id, col)

    def _notify_command(self) -> None:
        if self.on_select:
            selected = (
                self.get_selected_rows() if self._selection_manager.target == "row" else self.get_selected_cells()
            )
            self.on_select(selected)

    # -------------------------------------------------------------------------
    # Column Auto-Fit
    # -------------------------------------------------------------------------

    def auto_fit_columns(self, columns: list[int | str] | None = None) -> None:
        """Snap the given columns (or all visible non-image columns when None) to fit their content.

        Silently skips image columns and unknown keys. Samples at most
        AUTOFIT_SAMPLE_ROWS visible rows and freezes any flexing 'fill' columns
        to explicit pixel widths first.
        """
        self._layout_mgr.auto_fit_columns(columns)

    def auto_fit_column(self, col_index: int | str) -> None:
        """Snap one column to fit its header and sampled text (freezes 'fill' columns; no-op for image or unknown columns)."""
        self._layout_mgr.auto_fit_column(col_index)

    # -------------------------------------------------------------------------
    # Viewport Redraw Orchestrator
    # -------------------------------------------------------------------------

    def _redraw_header(self) -> None:
        if self._destroyed or not self.winfo_exists() or not self._show_headers:
            return

        canvas_w = self._table_canvas.winfo_width()
        if canvas_w <= 1:
            return

        visible_cols = self._layout_mgr.get_visible_columns()
        col_widths, col_offsets = self._layout_mgr.calculate_geometry(canvas_w)
        total_cols = len(col_widths)
        if total_cols == 0:
            self._header_canvas.delete("all")
            return

        start_col = max(0, bisect_right(col_offsets, self._scroll_controller.scroll_x) - 1 - self._overscan_cols)
        end_col = min(
            total_cols,
            bisect_left(col_offsets, self._scroll_controller.scroll_x + canvas_w) + 1 + self._overscan_cols,
        )

        scaled_padding = scale(self, CELL_HORIZONTAL_PADDING)
        divider_hex = self._style.colors["divider"]
        header_h = self._get_scaled_header_height()
        radius_val = int(self._corner_radius) if self._corner_radius else 0
        scaled_radius = scale(self, radius_val)

        self._renderer.render_header(
            canvas=self._header_canvas,
            headers=self._headers,
            col_widths=col_widths,
            col_offsets=col_offsets,
            start_col=start_col,
            end_col=end_col,
            scroll_x=self._scroll_controller.scroll_x,
            header_height=header_h,
            canvas_width=canvas_w,
            corner_radius=scaled_radius,
            bg_hex=self._style.colors["header_fg"],
            text_color_hex=self._style.colors["header_text"],
            divider_color_hex=divider_hex,
            header_font=self._style.get_scaled_header_font(),
            sort_col=self._data_store.sort_column,
            sort_ascending=self._data_store.sort_ascending,
            scaled_padding=scaled_padding,
            header_alignments=self._style.get_header_alignments(),
            header_text_colors=self._style.header_text_colors,
            header_fonts=self._style.header_fonts,
            header_font_objs=self._style.header_font_objs,
            hovered_col=self._header_controller.hovered_col,
            header_hover_color_hex=self._style.colors.get("header_hover"),
            visible_cols=visible_cols,
            header_font_obj=self._style.header_font_obj,
        )

    def _redraw(self) -> None:
        if self._destroyed or not self.winfo_exists():
            return

        canvas_w = self._table_canvas.winfo_width()
        canvas_h = self._table_canvas.winfo_height()
        if canvas_w <= 1 or canvas_h <= 1:
            return

        self._scroll_controller.mark_redrawn()
        visible_cols = self._layout_mgr.get_visible_columns()
        col_widths, col_offsets = self._layout_mgr.calculate_geometry(canvas_w)
        total_cols = len(col_widths)
        total_rows = self._data_store.visible_count
        total_content_width = col_offsets[-1]
        scroll_x = self._scroll_controller.scroll_x
        scroll_y = self._scroll_controller.scroll_y

        if total_cols > 0:
            vis_start_col = max(0, bisect_right(col_offsets, scroll_x) - 1)
            vis_end_col = min(total_cols, bisect_left(col_offsets, scroll_x + canvas_w) + 1)
            start_col = max(0, vis_start_col - self._overscan_cols)
            end_col = min(total_cols, vis_end_col + self._overscan_cols)
        else:
            vis_start_col, vis_end_col = 0, 0
            start_col, end_col = 0, 0

        scaled_padding = scale(self, CELL_HORIZONTAL_PADDING)
        divider_hex = self._style.colors["divider"]

        if self._show_headers:
            self._redraw_header()

        scaled_row = self._get_scaled_row_height()
        total_content_height = total_rows * scaled_row

        vis_start_row = max(0, int(scroll_y // scaled_row))
        vis_end_row = min(total_rows, int((scroll_y + canvas_h) // scaled_row) + 1)
        start_row = max(0, vis_start_row - self._overscan_rows)
        end_row = min(total_rows, vis_end_row + self._overscan_rows)

        defer_loads = self._header_controller.column_resizer.is_resizing or self._resize_defer_active
        if not defer_loads:
            self._settled_image_widths = self._get_current_image_column_widths(visible_cols, col_widths)

        self._renderer.render_body(
            canvas=self._table_canvas,
            data_store=self._data_store,
            selection_manager=self._selection_manager,
            col_widths=col_widths,
            col_offsets=col_offsets,
            start_col=start_col,
            end_col=end_col,
            start_row=start_row,
            end_row=end_row,
            scroll_x=scroll_x,
            scroll_y=scroll_y,
            scaled_row_height=scaled_row,
            canvas_width=canvas_w,
            text_color_hex=self._style.colors["text"],
            selected_bg_hex=self._style.colors["selected_bg"],
            selected_text_hex=self._style.colors["selected_text"],
            row_even_bg=self._style.colors["row_even"],
            row_odd_bg=self._style.colors["row_odd"],
            divider_color_hex=divider_hex,
            body_font=self._style.get_scaled_body_font(),
            scaled_padding=scaled_padding,
            column_alignments=self._style.get_column_alignments(),
            col_text_colors=self._style.column_text_colors,
            col_fonts=self._style.column_fonts,
            col_font_objs=self._style.column_font_objs,
            visible_cols=visible_cols,
            resolve_color=self._style.resolve_color,
            format_cell=self._format_cell,
            is_image_column=self._is_image_column,
            thumbnail_cache=self._thumbnail_cache,
            scaled_image_v_padding=scale(self, IMAGE_CELL_VERTICAL_PADDING),
            scaled_image_label_gap=scale(self, IMAGE_LABEL_GAP),
            show_image_checkboxes=self._image_checkboxes,
            show_image_expand=self._image_expand_button,
            show_image_remove=self._image_remove_button,
            scaled_checkbox_size=scale(self, IMAGE_CHECKBOX_SIZE),
            scaled_checkbox_gap=scale(self, IMAGE_CHECKBOX_GAP),
            scaled_action_gap=scale(self, IMAGE_ACTION_ICON_GAP),
            body_font_obj=self._style.body_font_obj,
            visible_start_row=vis_start_row,
            visible_end_row=vis_end_row,
            visible_start_col=vis_start_col,
            visible_end_col=vis_end_col,
            placeholder_bg_hex=self._style.colors["placeholder_bg"],
            defer_thumbnail_loads=defer_loads,
            get_cell_text_colors=self._cell_text_colors.get,
            checkbox_col=self._get_first_visible_image_column(),
        )

        self._renderer.sync_scrollbars(
            v_scrollbar=self._v_scrollbar,
            h_scrollbar=self._h_scrollbar,
            scroll_x=scroll_x,
            scroll_y=scroll_y,
            total_content_width=total_content_width,
            total_content_height=total_content_height,
            canvas_width=canvas_w,
            canvas_height=canvas_h,
        )

    @override
    def destroy(self) -> None:
        """Cancel pending timers and stop queued background thumbnail work before destroying."""
        self._destroyed = True
        if hasattr(self, "_data_store"):
            self._detach_store_hooks(self._data_store)
        self._cancel_resize_settle_timer()
        if hasattr(self, "_scroll_controller"):
            self._scroll_controller.cancel_pending_redraw()
        if hasattr(self, "_thumbnail_cache"):
            self._thumbnail_cache.close()
        if hasattr(self, "_style"):
            self._style.close()
        super().destroy()

    # -------------------------------------------------------------------------
    # Public Selection API
    # -------------------------------------------------------------------------

    def get_selected_rows(self) -> list[int]:
        """Return sorted display row indexes for selected rows or rows containing selected cells."""
        return self._selection_manager.get_selected_rows()

    def get_selected_cells(self) -> list[tuple[int, int]]:
        """Return sorted (row, column) coordinates for selected cells or visible cells of selected rows."""
        return self._selection_manager.get_selected_cells(self._layout_mgr.get_visible_columns())

    def select_row(self, row_index: int, notify: bool = True) -> None:
        """Select a single row by display index (no-op when selection_target != 'row' or selection_mode == 'none').

        Raises:
            IndexError: If ``row_index`` is out of range.
        """
        if not self._selection_manager.select_row(row_index, self._data_store.visible_count):
            return
        if notify:
            self._notify_command()
        self._redraw()

    def deselect_row(self, row_index: int, notify: bool = True) -> None:
        """Deselect a row by display index (no-op outside 'row' target mode)."""
        if not self._selection_manager.deselect_row(row_index):
            return
        if notify:
            self._notify_command()
        self._redraw()

    def select_cell(self, row_index: int, col_index: int, notify: bool = True) -> None:
        """Select a single cell by display coordinates (no-op when selection_target != 'cell' or selection_mode == 'none').

        Raises:
            IndexError: If ``row_index`` or ``col_index`` is out of range.
        """
        total_cols = self._get_total_cols()
        if not self._selection_manager.select_cell(row_index, col_index, self._data_store.visible_count, total_cols):
            return
        if notify:
            self._notify_command()
        self._redraw()

    def deselect_cell(self, row_index: int, col_index: int, notify: bool = True) -> None:
        """Deselect a cell by display coordinates (no-op outside 'cell' target mode)."""
        if not self._selection_manager.deselect_cell(row_index, col_index):
            return
        if notify:
            self._notify_command()
        self._redraw()

    def select_all(self, notify: bool = True) -> None:
        """Select all rows or visible cells (selection is a no-op unless selection_mode == 'multiple', though ``on_select`` still fires when ``notify`` is True)."""
        self._selection_manager.select_all(self._data_store.visible_count, self._layout_mgr.get_visible_columns())
        if notify:
            self._notify_command()
        self._redraw()

    def clear_selection(self, notify: bool = True) -> None:
        """Clear all active selections and focus rings."""
        self._selection_manager.clear()
        if notify:
            self._notify_command()
        self._redraw()

    def edit_focused_cell(self) -> None:
        """Start editing the focused cell (no-op if nothing is focused or the column is hidden or read-only)."""
        f_row = self._selection_manager.focused_row
        f_col = self._selection_manager.focused_col
        if f_row is not None and f_col is not None:
            self._start_editing(f_row, f_col)

    def start_editing(self, row: int, col: int) -> None:
        """Open the in-place editor at ``(row, col)``, committing any open edit first.

        No-op if the coordinates are out of range, the column is hidden, or the
        column is read-only (including image columns and formatted columns
        without an explicit per-column ``editable=True`` override).
        """
        self._start_editing(row, col)

    # -------------------------------------------------------------------------
    # Public Clipboard & Data Manipulation API
    # -------------------------------------------------------------------------

    def clear_image_cache(self, redraw: bool = True) -> None:
        """Clear all cached thumbnails so images reload from disk on the next redraw."""
        self._thumbnail_cache.clear()
        if redraw:
            self._redraw()

    def get_checked_rows(self) -> list[int]:
        """Return checked visible display row indexes in current visual order."""
        return self._data_store.get_checked_indexes()

    def get_checked_ids(self, visible_only: bool = False) -> list[int]:
        """Return checked permanent row IDs (all stored by default, or only visible ones)."""
        return self._data_store.get_checked_ids(visible_only=visible_only)

    def is_row_checked(self, row_index: int) -> bool:
        """Return whether the visible row at ``row_index`` is checked.

        Raises:
            IndexError: If ``row_index`` is out of range.
        """
        return self._data_store.is_checked(row_index)

    def set_row_checked(
        self,
        row_index: int,
        checked: bool,
        notify: bool = False,
        redraw: bool = True,
    ) -> None:
        """Set whether the visible row at row_index is checked (ignored when ticking a blank first image cell).

        Raises:
            IndexError: If ``row_index`` is out of range.
        """
        want_checked = bool(checked)
        if want_checked:
            first_img_col = self._get_first_visible_image_column()
            if first_img_col is not None:
                raw_val = self._data_store.get_cell(row_index, first_img_col)
                if parse_image_cell(raw_val)[0] is None:
                    return
        prev_redraw = self._in_configure
        if not redraw:
            self._in_configure = True
        try:
            row_id = self._data_store.set_checked(row_index, want_checked, source=self)
        finally:
            if not redraw:
                self._in_configure = prev_redraw
                self._configure_needs_redraw = False
        if notify and self.on_image_check is not None:
            self.on_image_check(row_id, want_checked)

    def clear_checked_rows(self, visible_only: bool = False, redraw: bool = True) -> None:
        """Uncheck rows across all stored records by default, or only visible ones when visible_only=True."""
        prev_redraw = self._in_configure
        if not redraw:
            self._in_configure = True
        try:
            self._data_store.clear_checked(visible_only=visible_only, source=self)
        finally:
            if not redraw:
                self._in_configure = prev_redraw
                self._configure_needs_redraw = False

    def copy_selection(self) -> str:
        """Copy visible selected rows or cells to the clipboard as TSV and return the copied text.

        Falls back to the single focused cell when nothing is selected. Returns
        '' without touching the clipboard when nothing is selected or focused.
        """
        tsv_data = self._selection_manager.export_tsv(
            self._data_store,
            visible_cols=self._layout_mgr.get_visible_columns(),
            format_cell=self._format_cell,
        )
        if tsv_data:
            with suppress(tk.TclError):
                root = self.winfo_toplevel()
                root.clipboard_clear()
                root.clipboard_append(tsv_data)
        return tsv_data

    def get(self, row: int | None = None, column: int | str | None = None) -> Any:
        """Return visible table data in current display order.

        Returns a single cell when both ``row`` and ``column`` are given, a row
        list for ``row`` only, a column list for ``column`` only, or all visible
        rows when both are omitted.

        Raises:
            IndexError: If ``row`` or ``column`` is out of range or ``column`` is not found.
        """
        if row is not None:
            if column is not None:
                return self.get_cell(row, column)
            return self.get_row(row)

        if column is not None:
            c = self._style.resolve_col_index(column)
            if c is None:
                raise IndexError(f"Column '{column}' not found")
            total_cols = self._get_total_cols()
            if not (0 <= c < total_cols):
                raise IndexError(f"Column index {column} out of range [0, {total_cols})")
            return [self._data_store.get_cell(r, c) for r in range(self._data_store.visible_count)]

        return self._data_store.get_visible()

    def get_all(self) -> list[list[Any]]:
        """Return all stored rows (including hidden ones) in baseline storage order."""
        return self._data_store.get_all()

    def get_row(self, row_index: int) -> list[Any]:
        """Return the record values at visible display index ``row_index``.

        Raises:
            IndexError: If ``row_index`` is out of range.
        """
        return self._data_store.get_record(row_index)

    @overload
    def get_row_id(self, display_row: int) -> int:
        """Translate a single visual display row index to its permanent row ID."""
        ...

    @overload
    def get_row_id(self, display_row: Sequence[int]) -> list[int]:
        """Translate multiple visual display row indexes to permanent row IDs."""
        ...

    def get_row_id(self, display_row: int | Sequence[int]) -> int | list[int]:
        """Translate one or multiple visual display row indexes to permanent row IDs.

        Raises:
            IndexError: If any display row index is out of range.
        """
        if isinstance(display_row, (list, tuple, set)):
            return [self._data_store.get_record_id(r) for r in display_row]
        return self._data_store.get_record_id(display_row)

    @overload
    def get_display_row(self, row_id: int) -> int | None:
        """Translate a single permanent row ID to its visible display index, or None if hidden."""
        ...

    @overload
    def get_display_row(self, row_id: Sequence[int]) -> list[int | None]:
        """Translate multiple permanent row IDs to visible display indexes (None for hidden rows)."""
        ...

    def get_display_row(self, row_id: int | Sequence[int]) -> int | None | list[int | None]:
        """Translate permanent row ID(s) to visible display index(es).

        Returns None for rows hidden by an active filter.

        Raises:
            IndexError: If any ``row_id`` does not exist in the store.
        """
        if isinstance(row_id, (list, tuple, set)):
            return [self._data_store.get_display_index(r) for r in row_id]
        return self._data_store.get_display_index(row_id)

    def get_row_by_id(self, row_id: int) -> list[Any]:
        """Return the record values matching a permanent row ID (even when hidden by a filter).

        Raises:
            IndexError: If ``row_id`` is not found in the store.
        """
        return self._data_store.get_record_by_id(row_id)

    def get_cell(self, row_index: int, col_index: int | str) -> Any:
        """Return the cell value at display row and column.

        Raises:
            IndexError: If ``row_index`` or ``col_index`` is out of range or ``col_index`` is not found.
        """
        c = self._style.resolve_col_index(col_index)
        if c is None:
            raise IndexError(f"Column '{col_index}' not found")
        return self._data_store.get_cell(row_index, c)

    def get_cell_text_color(self, row_index: int, col_index: int | str) -> str | tuple[str, str] | None:
        """Return the custom text color assigned to a cell, or None if unset.

        Raises:
            IndexError: If ``row_index`` is out of range or ``col_index`` is not found.
        """
        c = self._style.resolve_col_index(col_index)
        if c is None:
            raise IndexError(f"Column '{col_index}' not found")
        row_id = self._data_store.get_record_id(row_index)
        return self._cell_text_colors.get(row_id, {}).get(c)

    def set_cell_text_color(
        self,
        row_index: int,
        col_index: int | str,
        color: str | tuple[str, str] | None,
        redraw: bool = True,
    ) -> None:
        """Assign or remove (when ``color`` is None) a custom text color for a cell.

        Selected text color still takes priority while the cell or row is selected.

        Raises:
            IndexError: If ``row_index`` is out of range or ``col_index`` is not found.
        """
        c = self._style.resolve_col_index(col_index)
        if c is None:
            raise IndexError(f"Column '{col_index}' not found")
        row_id = self._data_store.get_record_id(row_index)
        if color is None:
            if row_id in self._cell_text_colors:
                self._cell_text_colors[row_id].pop(c, None)
                if not self._cell_text_colors[row_id]:
                    del self._cell_text_colors[row_id]
        else:
            self._cell_text_colors.setdefault(row_id, {})[c] = color
        if redraw:
            self._redraw()

    def clear_cell_text_colors(self, redraw: bool = True) -> None:
        """Remove all custom cell text colors."""
        self._cell_text_colors.clear()
        if redraw:
            self._redraw()

    def get_displayed_cell(self, row_index: int, col_index: int | str) -> str:
        """Return the displayed text of a cell at display row and column.

        Raises:
            IndexError: If ``row_index`` or ``col_index`` is out of range or ``col_index`` is not found.
        """
        c = self._style.resolve_col_index(col_index)
        if c is None:
            raise IndexError(f"Column '{col_index}' not found")
        val = self._data_store.get_cell(row_index, c)
        return self._format_cell(c, val)

    def get_column_formatter(self, column: int | str) -> Callable[[Any], Any] | None:
        """Return the formatter for ``column``, falling back to the default formatter (or None if neither is set).

        Raises:
            IndexError: If ``column`` is not found.
        """
        c = self._style.resolve_col_index(column)
        if c is None:
            raise IndexError(f"Column '{column}' not found")
        return self._formatter_cols.get(c, self._formatter_default)

    def set_column_formatter(
        self,
        column: int | str,
        formatter: Callable[[Any], Any] | None,
        redraw: bool = True,
    ) -> None:
        """Assign or remove a custom display formatter for a specific column.

        Passing ``formatter=None`` removes only the column override, so any
        default formatter still applies. Cancels an active edit if adding the
        formatter makes the column read-only.

        Raises:
            IndexError: If ``column`` is not found.
        """
        c = self._style.resolve_col_index(column)
        if c is None:
            raise IndexError(f"Column '{column}' not found")
        if formatter is None:
            self._formatter_cols.pop(c, None)
        else:
            self._formatter_cols[c] = formatter
        self._sync_raw_formatter_override(column, c, formatter)
        if not self._is_column_editable(c) and self.is_editing:
            self._cancel_edit()
        if redraw:
            self._redraw()

    def _sync_raw_formatter_override(
        self,
        column_key: int | str,
        resolved_col: int,
        formatter: Callable[[Any], Any] | None,
    ) -> None:
        """Keep _raw_formatters aligned with runtime set_column_formatter() calls across header changes."""
        if isinstance(self._raw_formatters, dict):
            updated: dict[int | str, Any] = {}
            for key, value in self._raw_formatters.items():
                if key == "default" or self._style.resolve_col_index(key) != resolved_col:
                    updated[key] = value
        elif callable(self._raw_formatters):
            updated = {"default": self._raw_formatters}
        else:
            updated = {}

        if formatter is not None:
            updated[column_key] = formatter

        self._raw_formatters = updated or None

    def clear_column_formatters(self, redraw: bool = True) -> None:
        """Remove all custom column formatters."""
        self._raw_formatters = None
        self._formatter_default = None
        self._formatter_cols.clear()
        if redraw:
            self._redraw()

    def _clear_tick_if_first_image_blank(self, row_id: int, col: int, new_value: Any) -> None:
        first_img_col = self._get_first_visible_image_column()
        if first_img_col is not None and col == first_img_col and parse_image_cell(new_value)[0] is None:
            self._data_store.set_id_checked(row_id, False, source=self)

    def update_cell(self, row_index: int, col_index: int | str, value: Any, notify: bool = True) -> None:
        """Update a cell in place, re-applying live filter and sort rules.

        Clears the row's checkmark if ``col_index`` is the first visible image
        column and ``value`` leaves it blank.

        Raises:
            IndexError: If ``row_index`` is out of range or ``col_index`` is not found.
        """
        c = self._style.resolve_col_index(col_index)
        if c is None:
            raise IndexError(f"Column '{col_index}' not found")
        old_val, row_id = self._data_store.update_cell(row_index, c, value, source=self)
        self._clear_tick_if_first_image_blank(row_id, c, value)

        if notify and self.on_cell_edit is not None:
            self.on_cell_edit(row_id, c, old_val, value)

    def update_row(self, display_row: int, values: list[Any], notify: bool = True) -> None:
        """Update an entire row in place, re-applying live filter and sort rules.

        Cancels an active edit on that row, pads short ``values`` lists with '',
        clears the row checkmark if the first visible image cell becomes blank,
        and calls ``on_cell_edit`` once per changed cell when ``notify`` is True.

        Raises:
            IndexError: If ``display_row`` is out of range.
        """
        if self._editor.is_editing and self._selection_manager.focused_row == display_row:
            self._cancel_edit()

        total_cols = self._get_total_cols()
        old_row, row_id = self._data_store.update_record(display_row, values, min_cols=total_cols, source=self)
        first_img_col = self._get_first_visible_image_column()
        if first_img_col is not None:
            new_img_val = values[first_img_col] if first_img_col < len(values) else ""
            if parse_image_cell(new_img_val)[0] is None:
                self._data_store.set_id_checked(row_id, False, source=self)

        if notify and self.on_cell_edit is not None:
            max_check = min(len(old_row), len(values))
            for c in range(max_check):
                if old_row[c] != values[c]:
                    self.on_cell_edit(row_id, c, old_row[c], values[c])

    def get_header(self, col_index: int) -> str:
        """Return the header title for ``col_index``, or '' if headers are unset or out of range."""
        if self._headers is not None and 0 <= col_index < len(self._headers):
            return self._headers[col_index]
        return ""

    def set_header(self, col_index: int, title: str) -> None:
        """Set or update the title for a specific column header."""
        self.configure(headers={col_index: title})

    def _get_displayed_header(self, col_index: int | str) -> str:
        """Return the full header title currently displayed on screen, including any active sort arrow."""
        c = self._style.resolve_col_index(col_index)
        if c is None:
            return ""
        base_title = self.get_header(c)
        if not base_title:
            return ""
        sort_col, is_asc = self.get_sort_state()
        if sort_col == c:
            glyph = "▲" if is_asc else "▼"
            return f"{base_title} {glyph}"
        return base_title

    def is_column_sortable(self, col_index: int | str) -> bool:
        """Return whether clicking the column header sorts the table (True if ``col_index`` does not resolve)."""
        c = self._style.resolve_col_index(col_index)
        if c is None or not hasattr(self, "_header_controller"):
            return True
        return self._header_controller.is_column_sortable(c)

    def insert_row(self, index: int | None = None, values: list[Any] | None = None) -> int | None:
        """Insert a row at display position ``index`` (or append if None).

        Fills the row with empty strings when ``values`` is None. Inserting at an
        explicit ``index`` while sorted bakes the current sort order into storage
        first. Returns the new visible display index, or None if the active
        filter hides it immediately.
        """
        self._cancel_edit()
        total_cols = self._get_total_cols()
        row_data = ["" for _ in range(total_cols)] if values is None else values
        visual_insert_pos, _ = self._data_store.insert(index, row_data, min_cols=total_cols, source=self)
        return visual_insert_pos

    def delete_rows(self, row_indexes: list[int] | set[int] | int) -> None:
        """Permanently delete visible display rows (clearing sort/filter never restores them; out-of-range indexes are ignored)."""
        self._cancel_edit()
        self._data_store.delete_by_display_indexes(row_indexes, source=self)

    # -------------------------------------------------------------------------
    # Public Filtering & Sorting API
    # -------------------------------------------------------------------------

    def set_filter(self, predicate: Callable[[list[Any]], bool] | None) -> None:
        """Set or clear the live row filter while preserving ticks, sort, and hidden rows."""
        self._cancel_edit()
        self._data_store.set_filter(predicate, source=self)

    def clear_filter(self) -> None:
        """Clear both the custom filter function and checked-only filter."""
        self._cancel_edit()
        self._data_store.clear_filter(source=self)

    def get_filter(self) -> Callable[[list[Any]], bool] | None:
        """Return the active row filter function, or None."""
        return self._data_store.get_filter()

    def set_checked_only(self, enabled: bool) -> None:
        """Show only checked rows, combining with any active custom filter (no-op if unchanged)."""
        self._cancel_edit()
        self._data_store.set_checked_only(enabled, source=self)

    def get_checked_only(self) -> bool:
        """Return whether only checked rows are currently shown."""
        return self._data_store.get_checked_only()

    def sort_by(self, column_or_key: int | str | Callable[[list[Any]], Any], ascending: bool = True) -> None:
        """Sort rows by column index, header name, or key function without mutating storage.

        Silently does nothing when an integer column index is out of range.

        Raises:
            IndexError: If a string column name is not found.
        """
        self._commit_edit()
        if callable(column_or_key):
            self._data_store.sort_by(column_or_key, ascending=ascending, source=self)
            return

        resolved_col = self._style.resolve_col_index(column_or_key)
        if resolved_col is None:
            if isinstance(column_or_key, str):
                raise IndexError(f"Column '{column_or_key}' not found")
            return
        total_cols = self._get_total_cols()
        if not (0 <= resolved_col < total_cols):
            return

        self._data_store.sort_by(resolved_col, ascending=ascending, source=self)

    def clear_sort(self) -> None:
        """Restore original unsorted order while keeping any active filter."""
        self._commit_edit()
        self._data_store.clear_sort(source=self)

    def commit_sort(self) -> None:
        """Commit active sort order into storage for all rows (including hidden ones) and reset sort state (no-op if unsorted)."""
        self._commit_edit()
        self._data_store.commit_sort(source=self)

    def get_sort_state(self) -> tuple[int | Callable[[Any], Any] | None, bool]:
        """Return (sorted_column_or_key, is_ascending)."""
        return self._data_store.get_sort_state()

    # -------------------------------------------------------------------------
    # Public Read-Only Properties (Inspection)
    # -------------------------------------------------------------------------

    @property
    def visible_count(self) -> int:
        """Return the number of rows currently visible after filtering."""
        return self._data_store.visible_count

    @property
    def total_count(self) -> int:
        """Return the total number of stored rows, including hidden ones."""
        return self._data_store.total_count

    @property
    def is_editing(self) -> bool:
        """Return whether an in-place cell editor is currently active."""
        return self._editor.is_editing

    @override
    def cget(self, attribute_name: str) -> Any:
        """Retrieve a table widget configuration option.

        Raises:
            ValueError: If ``attribute_name`` is not a recognized option.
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
        """Update widget options in a single batched pass.

        When ``headers`` and ``show_headers`` are passed together, ``show_headers``
        is applied after ``headers`` and takes precedence.

        Raises:
            ValueError: If both ``data`` and ``values`` are passed, if ``data`` is
                not tabular (2D) row data, if ``selection_target``,
                ``selection_mode``, or ``column_types`` has an invalid value, or
                if an option name is unknown.
        """
        if "data" in kwargs and "values" in kwargs:
            raise ValueError("Cannot pass both 'data' and 'values' to CTkTable")

        needs_redraw = require_redraw
        re_grid = False
        self._in_configure = True
        self._configure_needs_redraw = False
        self._configure_regrid = False
        try:
            for name, setter in self._option_setters.items():
                if name not in kwargs:
                    continue
                setter(kwargs.pop(name))
                needs_redraw = needs_redraw or name in _REDRAW_OPTIONS
                re_grid = re_grid or name in _REGRID_OPTIONS

            style_options = {name: kwargs.pop(name) for name in STYLE_OPTIONS if name in kwargs}
            if style_options:
                self._style.configure_options(style_options)
                needs_redraw = True

            if kwargs:
                if "corner_radius" in kwargs or "border_width" in kwargs:
                    re_grid = True
                super().configure(**kwargs)
                self._update_colors()
                needs_redraw = True

            needs_redraw = needs_redraw or self._configure_needs_redraw
            re_grid = re_grid or self._configure_regrid
        finally:
            self._in_configure = False
            self._configure_needs_redraw = False
            self._configure_regrid = False

        if re_grid:
            self._re_grid_components()

        if needs_redraw:
            self._redraw()

    # -------------------------------------------------------------------------
    # Option Dispatch Tables
    # -------------------------------------------------------------------------

    def _create_option_getters(self) -> dict[str, Callable[[], Any]]:
        return {
            "data": lambda: self._data_store,
            "values": lambda: self._data_store.records,
            "filter": lambda: self._data_store.get_filter(),
            "checked_only": lambda: self._data_store.get_checked_only(),
            "headers": lambda: self._headers,
            "show_headers": lambda: self._show_headers,
            "show_columns": lambda: self._layout_mgr.show_columns_setting,
            "column_widths": lambda: self._layout_mgr.column_widths,
            "sort_key": lambda: self._data_store.sort_key,
            "header_sortable": lambda: self._header_controller.sortable_setting,
            "editable": self._get_editable_setting,
            "selection_target": lambda: self._selection_manager.target,
            "selection_mode": lambda: self._selection_manager.mode,
            "copyable": lambda: self._copyable,
            "row_height": lambda: self._row_height,
            "header_height": lambda: self._header_height,
            "border_spacing": lambda: self._border_spacing,
            "formatters": self._get_formatters_setting,
            "column_types": self._get_column_types_setting,
            "image_cache_size": lambda: self._thumbnail_cache.max_size,
            "image_checkboxes": lambda: self._image_checkboxes,
            "on_image_check": lambda: self.on_image_check,
            "image_expand_button": lambda: self._image_expand_button,
            "image_remove_button": lambda: self._image_remove_button,
            "on_image_expand": lambda: self.on_image_expand,
            "on_image_remove": lambda: self.on_image_remove,
            "on_cell_edit": lambda: self.on_cell_edit,
            "on_cell_double_click": lambda: self.on_cell_double_click,
            "on_select": lambda: self.on_select,
        }

    def _create_option_setters(self) -> dict[str, Callable[[Any], None]]:
        """Map each table-specific option name to the function that applies a new value.

        The order matters: headers must be applied before the settings that
        refer to columns by header title, and data/values before filter/checked_only.
        """
        return {
            "data": self._configure_data,
            "values": self._configure_values,
            "filter": self._configure_filter,
            "checked_only": self._configure_checked_only,
            "headers": self._configure_headers,
            "show_headers": self._configure_show_headers,
            "show_columns": self._configure_show_columns,
            "column_widths": self._configure_column_widths,
            "column_types": self._configure_column_types,
            "image_cache_size": self._configure_image_cache_size,
            "image_checkboxes": self._configure_image_checkboxes,
            "on_image_check": self._configure_on_image_check,
            "image_expand_button": self._configure_image_expand_button,
            "image_remove_button": self._configure_image_remove_button,
            "on_image_expand": self._configure_on_image_expand,
            "on_image_remove": self._configure_on_image_remove,
            "editable": self._configure_editable,
            "formatters": self._configure_formatters,
            "header_sortable": self._configure_header_sortable,
            "selection_target": self._selection_manager.set_target,
            "selection_mode": self._selection_manager.set_mode,
            "copyable": self._configure_copyable,
            "row_height": self._configure_row_height,
            "header_height": self._configure_header_height,
            "border_spacing": self._configure_border_spacing,
            "sort_key": self._configure_sort_key,
            "on_cell_edit": self._configure_on_cell_edit,
            "on_cell_double_click": self._configure_on_cell_double_click,
            "on_select": self._configure_on_select,
        }

    def _get_formatters_setting(
        self,
    ) -> Callable[[Any], Any] | dict[int | str, Callable[[Any], Any]] | None:
        if not self._formatter_cols:
            return self._formatter_default
        rules: dict[int | str, Callable[[Any], Any]] = dict(self._formatter_cols)
        if self._formatter_default is not None:
            rules["default"] = self._formatter_default
        return rules

    def _configure_formatters(
        self,
        formatters: Callable[[Any], Any] | dict[int | str, Callable[[Any], Any]] | None,
    ) -> None:
        """Update column formatters and cancel any open edit if no editable columns remain."""
        self._set_formatter_rules(formatters)
        if not self._has_editable_cells():
            self._cancel_edit()

    def _get_editable_setting(self) -> bool | dict[int | str, bool]:
        if not self._editable_cols:
            return self._editable_default
        rules: dict[int | str, bool] = dict(self._editable_cols)
        rules["default"] = self._editable_default
        return rules

    def _configure_data(self, new_store: CTkDataStore) -> None:
        """Attach this table to a different CTkDataStore and update all collaborators."""
        if new_store is self._data_store:
            return
        if not new_store.is_tabular:
            raise ValueError(
                "CTkTable requires multi-column (2D) row data. "
                "Create the gallery with headers=[...] and row lists "
                "(for example [[path, name], ...]) before linking a CTkTable."
            )
        self._cancel_edit()
        self._detach_store_hooks(self._data_store)
        self._data_store = new_store
        self._layout_mgr.set_data_store(new_store)
        self._scroll_controller.set_data_store(new_store)
        self._keyboard_router.set_data_store(new_store)
        self._header_controller.set_data_store(new_store)
        if new_store.headers is not None:
            self._headers = new_store.headers
            self._show_headers = True
            self._re_normalize_scoped_attributes()
            self._configure_regrid = True
        self._cell_text_colors.clear()
        self._selection_manager.clear()
        self._scroll_controller.reset_vertical()
        self._attach_store_hooks(new_store)

    def _configure_values(self, new_values: list[list[Any]] | None) -> None:
        """Reset the backing store in place so any views sharing it update together."""
        self._commit_edit()
        self._data_store.reset(new_values, is_tabular=True, source=self)

    def _configure_filter(self, predicate: Callable[[list[Any]], bool] | None) -> None:
        self._cancel_edit()
        self._data_store.set_filter(predicate, source=self)

    def _configure_checked_only(self, enabled: bool) -> None:
        self._cancel_edit()
        self._data_store.set_checked_only(bool(enabled), source=self)

    def _configure_headers(self, new_headers: list[str] | dict[int | str, str] | None) -> None:
        """Apply new header titles and rebuild every setting that refers to columns by title.

        Headers are shown whenever titles exist. An explicit show_headers in the same
        configure call is applied afterwards and wins.
        """
        self._apply_headers(new_headers)
        self._show_headers = self._headers is not None
        self._data_store.set_headers(self._headers, source=self)
        self._re_normalize_scoped_attributes()

    def _configure_show_headers(self, show: bool) -> None:
        self._show_headers = bool(show)

    def _configure_show_columns(self, show_columns: bool | dict[int | str, bool]) -> None:
        """Change which columns are visible and scroll back to the left edge."""
        self._layout_mgr.set_show_columns_rules(show_columns)
        self._scroll_controller.reset_horizontal()

    def _configure_column_widths(self, column_widths: int | str | dict[int | str, int | str] | None) -> None:
        """Change column widths and scroll back to the left edge."""
        self._layout_mgr.column_widths = column_widths
        self._scroll_controller.reset_horizontal()

    def _configure_editable(self, editable: bool | dict[int | str, bool]) -> None:
        """Change which columns can be edited and close any open editor if none remain."""
        self._set_editable_rules(editable)
        if not self._has_editable_cells():
            self._cancel_edit()

    def _configure_header_sortable(self, header_sortable: bool | dict[int | str, bool]) -> None:
        self._header_controller.set_sortable_rules(header_sortable)

    def _configure_copyable(self, copyable: bool) -> None:
        self._copyable = bool(copyable)

    def _get_column_types_setting(self) -> ColumnType | dict[int | str, ColumnType]:
        if not self._column_types_cols:
            return self._column_types_default
        rules: dict[int | str, ColumnType] = dict(self._column_types_cols)
        rules["default"] = self._column_types_default
        return rules

    def _configure_column_types(self, column_types: ColumnType | dict[int | str, ColumnType]) -> None:
        """Update column types and close any editor opened in a column that became an image column."""
        self._set_column_types_rules(column_types)
        active_cell = self._editor.editing_cell
        if active_cell is not None and self._is_image_column(active_cell[1]):
            self._cancel_edit()

    def _configure_image_cache_size(self, cache_size: int) -> None:
        self._thumbnail_cache.set_max_size(cache_size)

    def _configure_image_checkboxes(self, enabled: bool) -> None:
        """Toggle image checkboxes and clear cached thumbnails if top-strip reservation changes."""
        had_strip = self._has_image_top_strip()
        self._image_checkboxes = bool(enabled)
        if self._has_image_top_strip() != had_strip:
            self._thumbnail_cache.clear()

    def _configure_on_image_check(self, callback: Callable[[int, bool], None] | None) -> None:
        self.on_image_check = callback

    def _configure_image_expand_button(self, enabled: bool) -> None:
        """Toggle the upper-right expand icon and clear thumbnails if strip height changes."""
        had_strip = self._has_image_top_strip()
        self._image_expand_button = bool(enabled)
        if self._has_image_top_strip() != had_strip:
            self._thumbnail_cache.clear()

    def _configure_image_remove_button(self, enabled: bool) -> None:
        """Toggle the upper-right remove icon and clear thumbnails if strip height changes."""
        had_strip = self._has_image_top_strip()
        self._image_remove_button = bool(enabled)
        if self._has_image_top_strip() != had_strip:
            self._thumbnail_cache.clear()

    def _configure_on_image_expand(self, callback: Callable[[int, int], None] | None) -> None:
        self.on_image_expand = callback

    def _configure_on_image_remove(self, callback: Callable[[int, int], None] | None) -> None:
        self.on_image_remove = callback

    def _configure_on_cell_double_click(self, callback: Callable[[int, int], None] | None) -> None:
        self.on_cell_double_click = callback

    def _configure_row_height(self, row_height: int) -> None:
        """Set the body row height, never below the minimum, clear cached thumbnails, and keep the view in bounds."""
        new_height = max(MIN_ROW_HEIGHT, int(row_height))
        if new_height != self._row_height:
            self._row_height = new_height
            self._thumbnail_cache.clear()
            self._scroll_controller.clamp_vertical()

    def _configure_header_height(self, header_height: int) -> None:
        """Set the header bar height, never below the minimum."""
        self._header_height = max(MIN_HEADER_HEIGHT, int(header_height))

    def _configure_border_spacing(self, border_spacing: int) -> None:
        """Set the gap between the frame border and the table contents, never below zero."""
        self._border_spacing = max(0, int(border_spacing))

    def _configure_sort_key(self, sort_key: Any) -> None:
        self._raw_sort_key = sort_key
        self._data_store.set_sort_key_rules(self._normalize_sort_key_for_model(sort_key))

    def _configure_on_cell_edit(self, callback: Callable[[int, int, Any, Any], None] | None) -> None:
        self.on_cell_edit = callback

    def _configure_on_select(self, callback: Callable[[Any], None] | None) -> None:
        self.on_select = callback

    @override
    def bind(
        self,
        sequence: str | None = None,
        command: Callable[[Any], Any] | None = None,
        add: Literal["", "+"] | bool | None = True,
    ) -> None:
        """Bind an event to both the container frame and the internal viewport canvas."""
        super().bind(sequence, command, add=add)
        if sequence and hasattr(self, "_table_canvas"):
            self._table_canvas.bind(sequence, command, add=add)
