"""Renders visible gallery cards, thumbnails, top-strip controls, and labels onto a Tk canvas."""

import tkinter as tk
import tkinter.font as tkfont
from collections.abc import Callable
from typing import Any

import customtkinter as ctk

from ctkforge.data_store import CTkDataStore
from ctkforge.gallery.constants import FOCUS_RING_DASH
from ctkforge.gallery.layout import GalleryLayout, GridMetrics
from ctkforge.gallery.selection_manager import GallerySelectionManager
from ctkforge.image_controls import (
    draw_image_action_icons,
    draw_image_checkbox,
    get_image_action_rects,
    get_image_checkbox_rect,
    truncate_text,
)
from ctkforge.thumbnail_cache import (
    PRIORITY_OVERSCAN,
    PRIORITY_VISIBLE,
    ThumbnailCache,
    parse_image_cell,
)

__all__ = ["GalleryRenderer"]


class GalleryRenderer:
    """Draws only the visible rows (plus overscan) of the virtualized card grid."""

    def render(
        self,
        *,
        canvas: tk.Canvas,
        data_store: CTkDataStore,
        selection_manager: GallerySelectionManager,
        metrics: GridMetrics,
        start_row: int,
        end_row: int,
        scroll_y: float,
        card_bg_hex: str,
        card_border_hex: str,
        card_hover_hex: str | None,
        text_color_hex: str,
        selected_bg_hex: str,
        selected_text_hex: str,
        label_font: Any,
        label_font_obj: tkfont.Font,
        label_alignment: str,
        hovered_index: int | None,
        extract_image_cell: Callable[[Any], Any],
        resolve_label: Callable[[Any], str],
        thumbnail_cache: ThumbnailCache,
        scaled_h_padding: int,
        scaled_v_padding: int,
        scaled_label_gap: int,
        show_checkboxes: bool,
        show_expand: bool,
        show_remove: bool,
        scaled_control_size: int,
        scaled_control_gap: int,
        scaled_action_gap: int,
        visible_start_row: int | None = None,
        visible_end_row: int | None = None,
        placeholder_bg_hex: str = "",
    ) -> None:
        """Render every card in rows [start_row, end_row) onto canvas.

        Always clears the canvas and calls thumbnail_cache.begin_frame()/end_frame(),
        even when empty. Selected state overrides hover styling. Blank-image records
        draw only the card box and focus ring (skipping controls, thumbnail, and label).
        visible_start_row and visible_end_row default to start_row and end_row for
        thumbnail cache priority. An empty placeholder_bg_hex disables placeholders.
        """
        canvas.delete("all")
        thumbnail_cache.begin_frame()
        try:
            item_count = data_store.visible_count
            if item_count == 0 or start_row >= end_row:
                return

            vis_start = start_row if visible_start_row is None else visible_start_row
            vis_end = end_row if visible_end_row is None else visible_end_row
            start_idx = start_row * metrics.cols
            end_idx = min(item_count, end_row * metrics.cols)
            label_h = int(label_font_obj.metrics("linespace"))
            has_top_strip = show_checkboxes or show_expand or show_remove

            for idx in range(start_idx, end_idx):
                x1, y1, x2, y2 = GalleryLayout.get_card_rect(metrics, idx, scroll_y)
                is_selected = idx in selection_manager.selected_items
                is_hovered = not is_selected and card_hover_hex is not None and hovered_index == idx

                if is_selected:
                    tile_bg = selected_bg_hex
                    tile_outline = selected_bg_hex
                    fg_hex = selected_text_hex
                    icon_hex = selected_text_hex
                elif is_hovered and card_hover_hex is not None:
                    tile_bg = card_hover_hex
                    tile_outline = card_border_hex
                    fg_hex = text_color_hex
                    icon_hex = card_border_hex
                else:
                    tile_bg = card_bg_hex
                    tile_outline = card_border_hex
                    fg_hex = text_color_hex
                    icon_hex = card_border_hex

                canvas.create_rectangle(
                    x1,
                    y1,
                    x2,
                    y2,
                    fill=tile_bg,
                    outline=tile_outline,
                    width=1,
                    tags=("gallery_card",),
                )

                if selection_manager.focused_item == idx:
                    canvas.create_rectangle(
                        x1 + 2,
                        y1 + 2,
                        x2 - 2,
                        y2 - 2,
                        outline=selected_text_hex if is_selected else card_border_hex,
                        dash=FOCUS_RING_DASH,
                        tags=("gallery_focus_ring",),
                    )

                raw_record = data_store.get_record_raw(idx)
                raw_image_cell = extract_image_cell(raw_record)
                path, _ = parse_image_cell(raw_image_cell)
                if path is None:
                    continue

                item_id = data_store.get_record_id(idx)
                if show_checkboxes:
                    checkbox_rect = get_image_checkbox_rect(
                        x1,
                        y1,
                        scaled_h_padding,
                        scaled_v_padding,
                        scaled_control_size,
                    )
                    draw_image_checkbox(
                        canvas,
                        checkbox_rect,
                        is_checked=data_store.is_id_checked(item_id),
                        is_selected=is_selected,
                        cell_bg_hex=tile_bg,
                        selected_bg_hex=selected_bg_hex,
                        selected_text_hex=selected_text_hex,
                        divider_color_hex=card_border_hex,
                        checkbox_size=scaled_control_size,
                    )

                if show_expand or show_remove:
                    action_rects = get_image_action_rects(
                        x2,
                        y1,
                        scaled_h_padding,
                        scaled_v_padding,
                        scaled_control_size,
                        scaled_action_gap,
                        has_expand=show_expand,
                        has_remove=show_remove,
                    )
                    draw_image_action_icons(
                        canvas,
                        action_rects,
                        stroke_color=icon_hex,
                        icon_size=scaled_control_size,
                    )

                thumb_top = y1 + scaled_v_padding + (scaled_control_size + scaled_control_gap if has_top_strip else 0)
                thumb_bottom = y2 - scaled_v_padding - label_h - scaled_label_gap
                box_w = max(0, metrics.card_w - (scaled_h_padding * 2))
                box_h = max(0, int(thumb_bottom - thumb_top))

                if box_w > 0 and box_h > 0:
                    row = idx // metrics.cols
                    priority = PRIORITY_VISIBLE if vis_start <= row < vis_end else PRIORITY_OVERSCAN
                    photo = thumbnail_cache.get_thumbnail(path, box_w, box_h, priority=priority)
                    if photo is not None:
                        canvas.create_image(
                            (x1 + x2) / 2,
                            (thumb_top + thumb_bottom) / 2,
                            image=photo,
                            anchor="center",
                            tags=("gallery_thumbnail",),
                        )
                    elif placeholder_bg_hex:
                        canvas.create_rectangle(
                            x1 + scaled_h_padding,
                            thumb_top,
                            x2 - scaled_h_padding,
                            thumb_bottom,
                            fill=placeholder_bg_hex,
                            outline="",
                            tags=("gallery_thumbnail_placeholder",),
                        )

                display_str = resolve_label(raw_record)
                if not display_str:
                    continue

                display_val = truncate_text(display_str, box_w, label_font_obj)
                label_center_y = y2 - scaled_v_padding - (label_h / 2)
                if label_alignment == "center":
                    anchor = "center"
                    x_pos = (x1 + x2) / 2
                elif label_alignment == "right":
                    anchor = "e"
                    x_pos = x2 - scaled_h_padding
                else:
                    anchor = "w"
                    x_pos = x1 + scaled_h_padding

                canvas.create_text(
                    x_pos,
                    label_center_y,
                    text=display_val,
                    anchor=anchor,
                    fill=fg_hex,
                    font=label_font,
                    tags=("gallery_label",),
                )
        finally:
            thumbnail_cache.end_frame()

    @staticmethod
    def sync_scrollbar(
        v_scrollbar: ctk.CTkScrollbar,
        scroll_y: float,
        total_content_height: int,
        canvas_height: int,
    ) -> None:
        """Update vertical scrollbar slider position.

        Sets the full span (0.0, 1.0) when content fits or total_content_height <= 0.
        """
        if total_content_height <= canvas_height or total_content_height <= 0:
            v_scrollbar.set(0.0, 1.0)
        else:
            first = scroll_y / total_content_height
            last = min(1.0, (scroll_y + canvas_height) / total_content_height)
            v_scrollbar.set(first, last)
