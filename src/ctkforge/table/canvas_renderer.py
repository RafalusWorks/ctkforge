"""Draws table headers, body rows, selection highlights, thumbnails, and focus rings onto Tkinter canvases.

Also trims overflowing cell text with an ellipsis and keeps both scrollbars in sync.
"""

import tkinter as tk
import tkinter.font as tkfont
from collections.abc import Callable
from typing import Any

import customtkinter as ctk

from ctkforge.data_store import CTkDataStore
from ctkforge.image_controls import (
    draw_image_action_icons,
    draw_image_checkbox,
    get_image_action_rects,
    get_image_checkbox_rect,
    truncate_text,
)
from ctkforge.table.constants import (
    FOCUS_RING_DASH,
    HEADER_ARC_EXTENT,
    HEADER_ARC_START_LEFT,
    HEADER_ARC_START_RIGHT,
    IMAGE_ACTION_ICON_GAP,
    IMAGE_CELL_VERTICAL_PADDING,
    IMAGE_CHECKBOX_GAP,
    IMAGE_CHECKBOX_SIZE,
    IMAGE_LABEL_GAP,
)
from ctkforge.table.selection_manager import SelectionManager
from ctkforge.thumbnail_cache import (
    PRIORITY_OVERSCAN,
    PRIORITY_VISIBLE,
    ThumbnailCache,
    parse_image_cell,
    resolve_image_label,
)


class TableRenderer:
    """Draws the pinned header and scrollable body canvases and updates scrollbar thumbs."""

    def render_header(
        self,
        canvas: tk.Canvas,
        headers: list[str] | None,
        col_widths: list[int],
        col_offsets: list[int],
        start_col: int,
        end_col: int,
        scroll_x: float,
        header_height: int,
        canvas_width: int,
        corner_radius: int,
        bg_hex: str,
        text_color_hex: str,
        divider_color_hex: str,
        header_font: Any,
        sort_col: int | None,
        sort_ascending: bool,
        scaled_padding: int,
        header_alignments: dict[int, str] | None = None,
        header_text_colors: dict[int, str] | None = None,
        header_fonts: dict[int, Any] | None = None,
        header_font_objs: dict[int, tkfont.Font] | None = None,
        hovered_col: int | None = None,
        header_hover_color_hex: str | None = None,
        visible_cols: list[int] | None = None,
        header_font_obj: tkfont.Font | None = None,
    ) -> None:
        """Draw the pinned header bar with column dividers, hover fill, and sort arrows.

        Clears the canvas first and returns early if no columns are visible.
        ``hovered_col`` is a visible column position; ``sort_col`` and the per-column
        alignment, color, and font mappings use logical column indexes.
        """
        canvas.delete("all")
        if len(col_widths) == 0:
            return
        # Use canvas_width from the body canvas so a lagging header <Configure> never clips the bar.
        header_w = canvas_width if canvas_width > 1 else canvas.winfo_width()
        total_content_right = col_offsets[-1] - scroll_x if col_offsets else 0
        content_right = max(0, min(header_w, int(total_content_right)))
        if content_right <= 0:
            return

        resolved_header_font_obj = header_font_obj if header_font_obj is not None else tkfont.Font(font=header_font)
        radius = min(corner_radius, header_height, content_right // 2)

        has_left_arc = radius > 0 and scroll_x == 0
        has_right_arc = radius > 0

        if has_left_arc or has_right_arc:
            left_offset = radius if has_left_arc else 0
            right_offset = radius if has_right_arc else 0

            if has_left_arc:
                canvas.create_arc(
                    0,
                    0,
                    2 * radius,
                    2 * radius,
                    start=HEADER_ARC_START_LEFT,
                    extent=HEADER_ARC_EXTENT,
                    fill=bg_hex,
                    outline="",
                )
            if has_right_arc:
                canvas.create_arc(
                    content_right - 2 * radius,
                    0,
                    content_right,
                    2 * radius,
                    start=HEADER_ARC_START_RIGHT,
                    extent=HEADER_ARC_EXTENT,
                    fill=bg_hex,
                    outline="",
                )
            if content_right > left_offset + right_offset:
                canvas.create_rectangle(
                    left_offset, 0, content_right - right_offset, header_height, fill=bg_hex, outline=""
                )
            canvas.create_rectangle(0, radius, content_right, header_height, fill=bg_hex, outline="")
        else:
            canvas.create_rectangle(0, 0, content_right, header_height, fill=bg_hex, outline="")

        total_cols = len(col_widths)
        if hovered_col is not None and header_hover_color_hex and 0 <= hovered_col < total_cols:
            h_left = col_offsets[hovered_col] - scroll_x
            h_right = col_offsets[hovered_col + 1] - scroll_x
            is_first = hovered_col == 0 and has_left_arc
            is_last = hovered_col == total_cols - 1 and has_right_arc

            if is_first or is_last:
                h_left_offset = radius if is_first else 0
                h_right_offset = radius if is_last else 0
                if is_first:
                    canvas.create_arc(
                        h_left,
                        0,
                        h_left + 2 * radius,
                        2 * radius,
                        start=HEADER_ARC_START_LEFT,
                        extent=HEADER_ARC_EXTENT,
                        fill=header_hover_color_hex,
                        outline="",
                    )
                if is_last:
                    canvas.create_arc(
                        h_right - 2 * radius,
                        0,
                        h_right,
                        2 * radius,
                        start=HEADER_ARC_START_RIGHT,
                        extent=HEADER_ARC_EXTENT,
                        fill=header_hover_color_hex,
                        outline="",
                    )
                if h_right > h_left + h_left_offset + h_right_offset:
                    canvas.create_rectangle(
                        h_left + h_left_offset,
                        0,
                        h_right - h_right_offset,
                        header_height,
                        fill=header_hover_color_hex,
                        outline="",
                    )
                canvas.create_rectangle(h_left, radius, h_right, header_height, fill=header_hover_color_hex, outline="")
            else:
                canvas.create_rectangle(h_left, 0, h_right, header_height, fill=header_hover_color_hex, outline="")

        canvas.create_line(0, header_height - 1, content_right, header_height - 1, fill=divider_color_hex)

        for v_col in range(start_col, end_col):
            x_left = col_offsets[v_col] - scroll_x
            x_right = col_offsets[v_col + 1] - scroll_x
            col_w = col_widths[v_col]
            max_w = col_w - (scaled_padding * 2)

            if v_col > 0:
                canvas.create_line(x_left, 0, x_left, header_height, fill=divider_color_hex)

            c = visible_cols[v_col] if visible_cols is not None else v_col

            col_h_font = header_fonts[c] if (header_fonts and c in header_fonts) else header_font
            col_h_font_obj = (
                header_font_objs[c] if (header_font_objs and c in header_font_objs) else resolved_header_font_obj
            )
            col_h_color = header_text_colors[c] if (header_text_colors and c in header_text_colors) else text_color_hex

            base_title = headers[c] if (headers is not None and c < len(headers)) else ""
            if sort_col == c:
                glyph = "▲" if sort_ascending else "▼"
                header_title = f"{base_title} {glyph}" if base_title else glyph
            else:
                header_title = base_title

            disp_title = truncate_text(header_title, max_w, col_h_font_obj)

            h_align = header_alignments.get(c, "left") if header_alignments else "left"
            if h_align == "center":
                anchor = "center"
                x_pos = (x_left + x_right) / 2
            elif h_align == "right":
                anchor = "e"
                x_pos = x_right - scaled_padding
            else:
                anchor = "w"
                x_pos = x_left + scaled_padding

            canvas.create_text(
                x_pos,
                header_height // 2,
                text=disp_title,
                anchor=anchor,
                fill=col_h_color,
                font=col_h_font,
            )

    def render_body(
        self,
        canvas: tk.Canvas,
        data_store: CTkDataStore,
        selection_manager: SelectionManager,
        col_widths: list[int],
        col_offsets: list[int],
        start_col: int,
        end_col: int,
        start_row: int,
        end_row: int,
        scroll_x: float,
        scroll_y: float,
        scaled_row_height: int,
        canvas_width: int,
        text_color_hex: str,
        selected_bg_hex: str,
        selected_text_hex: str,
        row_even_bg: str,
        row_odd_bg: str,
        divider_color_hex: str,
        body_font: Any,
        scaled_padding: int,
        column_alignments: dict[int, str] | None = None,
        col_text_colors: dict[int, str] | None = None,
        col_fonts: dict[int, Any] | None = None,
        col_font_objs: dict[int, tkfont.Font] | None = None,
        visible_cols: list[int] | None = None,
        resolve_color: Callable[[Any], str] | None = None,
        format_cell: Callable[[int, Any], str] | None = None,
        is_image_column: Callable[[int], bool] | None = None,
        thumbnail_cache: ThumbnailCache | None = None,
        scaled_image_v_padding: int = IMAGE_CELL_VERTICAL_PADDING,
        scaled_image_label_gap: int = IMAGE_LABEL_GAP,
        show_image_checkboxes: bool = False,
        show_image_expand: bool = False,
        show_image_remove: bool = False,
        scaled_checkbox_size: int = IMAGE_CHECKBOX_SIZE,
        scaled_checkbox_gap: int = IMAGE_CHECKBOX_GAP,
        scaled_action_gap: int = IMAGE_ACTION_ICON_GAP,
        body_font_obj: tkfont.Font | None = None,
        visible_start_row: int | None = None,
        visible_end_row: int | None = None,
        visible_start_col: int | None = None,
        visible_end_col: int | None = None,
        placeholder_bg_hex: str = "",
        defer_thumbnail_loads: bool = False,
        get_cell_text_colors: Callable[[int], dict[int, Any] | None] | None = None,
        checkbox_col: int | None = None,
    ) -> None:
        """Draw rows and cells in the requested slice of the body viewport.

        Clears the canvas on entry and wraps drawing in ``thumbnail_cache.begin_frame()``
        and ``end_frame()`` when a cache is provided. Text color priority from highest
        to lowest is: selected text color, per-cell color, per-column color, then
        default text color.

        When ``defer_thumbnail_loads`` is True, cached thumbnails still draw but no
        new background loads are queued. Only ``checkbox_col`` draws a row checkbox
        when ``show_image_checkboxes`` is enabled.
        """
        canvas.delete("all")
        if thumbnail_cache is not None:
            thumbnail_cache.begin_frame()
        try:
            if data_store.visible_count == 0 or len(col_widths) == 0:
                return

            resolved_body_font_obj = body_font_obj if body_font_obj is not None else tkfont.Font(font=body_font)
            is_row_target = selection_manager.target == "row"
            num_visible = len(col_widths)
            vis_row_start = start_row if visible_start_row is None else visible_start_row
            vis_row_end = end_row if visible_end_row is None else visible_end_row
            vis_col_start = start_col if visible_start_col is None else visible_start_col
            vis_col_end = end_col if visible_end_col is None else visible_end_col

            for r in range(start_row, end_row):
                y_top = r * scaled_row_height - scroll_y
                y_bottom = y_top + scaled_row_height
                is_row_selected = is_row_target and r in selection_manager.selected_rows

                row_bg = selected_bg_hex if is_row_selected else (row_even_bg if r % 2 == 0 else row_odd_bg)

                canvas.create_rectangle(0, y_top, canvas_width, y_bottom, fill=row_bg, outline="")
                canvas.create_line(0, y_bottom, canvas_width, y_bottom, fill=divider_color_hex)

                row_data = data_store.get_record_raw(r)
                row_len = len(row_data)
                row_id = data_store.get_record_id(r)
                cell_colors = get_cell_text_colors(row_id) if get_cell_text_colors is not None else None
                is_row_checked = data_store.is_id_checked(row_id)

                for v_col in range(start_col, min(end_col, num_visible)):
                    c = visible_cols[v_col] if visible_cols is not None else v_col
                    if c >= row_len:
                        continue

                    x_left = col_offsets[v_col] - scroll_x
                    x_right = col_offsets[v_col + 1] - scroll_x
                    col_w = col_widths[v_col]
                    max_text_w = col_w - (scaled_padding * 2)

                    is_cell_selected = not is_row_target and (r, c) in selection_manager.selected_cells

                    if is_cell_selected:
                        canvas.create_rectangle(x_left, y_top, x_right, y_bottom, fill=selected_bg_hex, outline="")

                    if v_col > 0:
                        canvas.create_line(x_left, y_top, x_left, y_bottom, fill=divider_color_hex)
                    if v_col == num_visible - 1:
                        canvas.create_line(x_right, y_top, x_right, y_bottom, fill=divider_color_hex)

                    # Prioritize selection color over custom cell and column text color
                    if is_row_selected or is_cell_selected:
                        current_text_color = selected_text_hex
                    elif cell_colors and c in cell_colors:
                        current_text_color = (
                            resolve_color(cell_colors[c]) if resolve_color is not None else str(cell_colors[c])
                        )
                    elif col_text_colors and c in col_text_colors:
                        current_text_color = col_text_colors[c]
                    else:
                        current_text_color = text_color_hex

                    cell_font = col_fonts[c] if (col_fonts and c in col_fonts) else body_font
                    cell_font_obj = col_font_objs[c] if (col_font_objs and c in col_font_objs) else resolved_body_font_obj

                    raw_val = row_data[c]
                    if is_image_column is not None and is_image_column(c):
                        is_selected = is_row_selected or is_cell_selected
                        cell_bg = selected_bg_hex if is_selected else (row_even_bg if r % 2 == 0 else row_odd_bg)
                        is_visible = (vis_row_start <= r < vis_row_end) and (vis_col_start <= v_col < vis_col_end)
                        priority = PRIORITY_VISIBLE if is_visible else PRIORITY_OVERSCAN
                        self._render_image_cell(
                            canvas=canvas,
                            col_index=c,
                            raw_val=raw_val,
                            x_left=x_left,
                            x_right=x_right,
                            y_top=y_top,
                            y_bottom=y_bottom,
                            col_w=col_w,
                            max_text_w=max_text_w,
                            scaled_padding=scaled_padding,
                            scaled_image_v_padding=scaled_image_v_padding,
                            scaled_image_label_gap=scaled_image_label_gap,
                            current_text_color=current_text_color,
                            cell_font=cell_font,
                            cell_font_obj=cell_font_obj,
                            column_alignments=column_alignments,
                            format_cell=format_cell,
                            thumbnail_cache=thumbnail_cache,
                            show_checkbox=bool(show_image_checkboxes and checkbox_col is not None and c == checkbox_col),
                            show_expand=show_image_expand,
                            show_remove=show_image_remove,
                            is_checked=is_row_checked,
                            is_selected=is_selected,
                            cell_bg_hex=cell_bg,
                            icon_color_hex=divider_color_hex,
                            selected_bg_hex=selected_bg_hex,
                            selected_text_hex=selected_text_hex,
                            divider_color_hex=divider_color_hex,
                            scaled_checkbox_size=scaled_checkbox_size,
                            scaled_checkbox_gap=scaled_checkbox_gap,
                            scaled_action_gap=scaled_action_gap,
                            priority=priority,
                            enqueue=not defer_thumbnail_loads,
                            placeholder_bg_hex=placeholder_bg_hex,
                        )
                        continue

                    display_str = format_cell(c, raw_val) if format_cell is not None else str(raw_val)
                    display_val = truncate_text(display_str, max_text_w, cell_font_obj)

                    align = column_alignments.get(c, "left") if column_alignments else "left"
                    if align == "center":
                        anchor = "center"
                        x_pos = (x_left + x_right) / 2
                    elif align == "right":
                        anchor = "e"
                        x_pos = x_right - scaled_padding
                    else:
                        anchor = "w"
                        x_pos = x_left + scaled_padding

                    canvas.create_text(
                        x_pos,
                        y_top + (scaled_row_height // 2),
                        text=display_val,
                        anchor=anchor,
                        fill=current_text_color,
                        font=cell_font,
                    )

                if is_row_target and selection_manager.focused_row == r:
                    canvas.create_rectangle(
                        1,
                        y_top + 1,
                        canvas_width - 2,
                        y_bottom - 1,
                        outline=divider_color_hex,
                        dash=FOCUS_RING_DASH,
                    )
        finally:
            if thumbnail_cache is not None:
                thumbnail_cache.end_frame()

    def _render_image_cell(
        self,
        *,
        canvas: tk.Canvas,
        col_index: int,
        raw_val: Any,
        x_left: float,
        x_right: float,
        y_top: float,
        y_bottom: float,
        col_w: int,
        max_text_w: int,
        scaled_padding: int,
        scaled_image_v_padding: int,
        scaled_image_label_gap: int,
        current_text_color: str,
        cell_font: Any,
        cell_font_obj: tkfont.Font,
        column_alignments: dict[int, str] | None,
        format_cell: Callable[[int, Any], str] | None,
        thumbnail_cache: ThumbnailCache | None,
        show_checkbox: bool = False,
        show_expand: bool = False,
        show_remove: bool = False,
        is_checked: bool = False,
        is_selected: bool = False,
        cell_bg_hex: str = "",
        icon_color_hex: str = "",
        selected_bg_hex: str = "",
        selected_text_hex: str = "",
        divider_color_hex: str = "",
        scaled_checkbox_size: int = IMAGE_CHECKBOX_SIZE,
        scaled_checkbox_gap: int = IMAGE_CHECKBOX_GAP,
        scaled_action_gap: int = IMAGE_ACTION_ICON_GAP,
        priority: int = PRIORITY_VISIBLE,
        enqueue: bool = True,
        placeholder_bg_hex: str = "",
    ) -> None:
        """Draw an image cell (optional top control strip, thumbnail, bottom label); no-op if the path is blank."""
        path, _ = parse_image_cell(raw_val)
        if path is None:
            return

        label_h = int(cell_font_obj.metrics("linespace"))
        label_center_y = y_bottom - scaled_image_v_padding - (label_h / 2)
        thumb_top = y_top + scaled_image_v_padding

        if show_checkbox:
            checkbox_rect = get_image_checkbox_rect(
                x_left,
                y_top,
                scaled_padding,
                scaled_image_v_padding,
                scaled_checkbox_size,
            )
            draw_image_checkbox(
                canvas,
                checkbox_rect,
                is_checked=is_checked,
                is_selected=is_selected,
                cell_bg_hex=cell_bg_hex,
                selected_bg_hex=selected_bg_hex,
                selected_text_hex=selected_text_hex,
                divider_color_hex=divider_color_hex,
                checkbox_size=scaled_checkbox_size,
            )

        if show_expand or show_remove:
            action_rects = get_image_action_rects(
                x_right,
                y_top,
                scaled_padding,
                scaled_image_v_padding,
                scaled_checkbox_size,
                scaled_action_gap,
                has_expand=show_expand,
                has_remove=show_remove,
            )
            stroke_color = selected_text_hex if is_selected else icon_color_hex
            draw_image_action_icons(
                canvas,
                action_rects,
                stroke_color=stroke_color,
                icon_size=scaled_checkbox_size,
            )

        if show_checkbox or show_expand or show_remove:
            thumb_top = y_top + scaled_image_v_padding + scaled_checkbox_size + scaled_checkbox_gap

        thumb_bottom = y_bottom - scaled_image_v_padding - label_h - scaled_image_label_gap
        box_w = max(0, col_w - (scaled_padding * 2))
        box_h = max(0, int(thumb_bottom - thumb_top))

        if thumbnail_cache is not None and box_w > 0 and box_h > 0:
            photo = thumbnail_cache.get_thumbnail(path, box_w, box_h, priority=priority, enqueue=enqueue)
            if photo is not None:
                canvas.create_image(
                    (x_left + x_right) / 2,
                    (thumb_top + thumb_bottom) / 2,
                    image=photo,
                    anchor="center",
                    tags=("table_thumbnail",),
                )
            elif placeholder_bg_hex:
                canvas.create_rectangle(
                    x_left + scaled_padding,
                    thumb_top,
                    x_right - scaled_padding,
                    thumb_bottom,
                    fill=placeholder_bg_hex,
                    outline="",
                    tags=("table_thumbnail_placeholder",),
                )

        display_str = format_cell(col_index, raw_val) if format_cell is not None else resolve_image_label(raw_val, None)
        if not display_str:
            return

        display_val = truncate_text(display_str, max_text_w, cell_font_obj)
        align = column_alignments.get(col_index, "center") if column_alignments else "center"
        if align == "center":
            anchor = "center"
            x_pos = (x_left + x_right) / 2
        elif align == "right":
            anchor = "e"
            x_pos = x_right - scaled_padding
        else:
            anchor = "w"
            x_pos = x_left + scaled_padding

        canvas.create_text(
            x_pos,
            label_center_y,
            text=display_val,
            anchor=anchor,
            fill=current_text_color,
            font=cell_font,
        )

    @staticmethod
    def sync_scrollbars(
        v_scrollbar: ctk.CTkScrollbar,
        h_scrollbar: ctk.CTkScrollbar,
        scroll_x: float,
        scroll_y: float,
        total_content_width: int,
        total_content_height: int,
        canvas_width: int,
        canvas_height: int,
    ) -> None:
        """Update vertical and horizontal scrollbar thumbs, resetting either axis to (0.0, 1.0) when content fits."""
        if total_content_height <= canvas_height or total_content_height <= 0:
            v_scrollbar.set(0.0, 1.0)
        else:
            v_first = scroll_y / total_content_height
            v_last = min(1.0, (scroll_y + canvas_height) / total_content_height)
            v_scrollbar.set(v_first, v_last)

        if total_content_width <= canvas_width or total_content_width <= 0:
            h_scrollbar.set(0.0, 1.0)
        else:
            h_first = scroll_x / total_content_width
            h_last = min(1.0, (scroll_x + canvas_width) / total_content_width)
            h_scrollbar.set(h_first, h_last)
