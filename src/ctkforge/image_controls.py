"""Shared image control geometry, drawing, hit-testing, and text truncation helpers.

Used by both CTkTable image cells and CTkGallery cards so checkboxes, upper-right
action icons (expand and remove), padding, stroke thickness, hit cushions, and
ellipsis truncation stay identical across widgets.
"""

import tkinter as tk
import tkinter.font as tkfont
from typing import Final, Literal

type ImageControlHit = Literal["checkbox", "expand", "remove"]

IMAGE_CELL_HORIZONTAL_PADDING: Final[int] = 8
IMAGE_CELL_VERTICAL_PADDING: Final[int] = 4
IMAGE_LABEL_GAP: Final[int] = 4
IMAGE_CHECKBOX_SIZE: Final[int] = 14
IMAGE_CHECKBOX_GAP: Final[int] = 4
IMAGE_CHECKBOX_HIT_PADDING: Final[int] = 4
IMAGE_ACTION_ICON_GAP: Final[int] = 8
MIN_TEXT_MEASURE_WIDTH: Final[int] = 8
TEXT_ELLIPSIS: Final[str] = "..."

__all__ = [
    "IMAGE_ACTION_ICON_GAP",
    "IMAGE_CELL_HORIZONTAL_PADDING",
    "IMAGE_CELL_VERTICAL_PADDING",
    "IMAGE_CHECKBOX_GAP",
    "IMAGE_CHECKBOX_HIT_PADDING",
    "IMAGE_CHECKBOX_SIZE",
    "IMAGE_LABEL_GAP",
    "MIN_TEXT_MEASURE_WIDTH",
    "TEXT_ELLIPSIS",
    "ImageControlHit",
    "draw_image_action_icons",
    "draw_image_checkbox",
    "get_image_action_rects",
    "get_image_checkbox_rect",
    "hit_test_image_controls",
    "hit_test_rect",
    "truncate_text",
]


def get_image_checkbox_rect(
    x_left: float,
    y_top: float,
    scaled_h_padding: int,
    scaled_v_padding: int,
    scaled_checkbox_size: int,
) -> tuple[float, float, float, float]:
    """Return the (x1, y1, x2, y2) bounds for the upper-left checkbox inside an image tile."""
    box_x1 = x_left + scaled_h_padding
    box_y1 = y_top + scaled_v_padding
    return (box_x1, box_y1, box_x1 + scaled_checkbox_size, box_y1 + scaled_checkbox_size)


def get_image_action_rects(
    x_right: float,
    y_top: float,
    scaled_h_padding: int,
    scaled_v_padding: int,
    scaled_icon_size: int,
    scaled_icon_gap: int,
    *,
    has_expand: bool,
    has_remove: bool,
) -> dict[str, tuple[float, float, float, float]]:
    """Return right-aligned (x1, y1, x2, y2) bounds for active upper-right action icons.

    When remove is hidden, the expand icon slides into the far-right corner.
    """
    rects: dict[str, tuple[float, float, float, float]] = {}
    cursor_right = x_right - scaled_h_padding
    box_y1 = y_top + scaled_v_padding
    box_y2 = box_y1 + scaled_icon_size

    if has_remove:
        rem_x1 = cursor_right - scaled_icon_size
        rects["remove"] = (rem_x1, box_y1, cursor_right, box_y2)
        cursor_right = rem_x1 - scaled_icon_gap

    if has_expand:
        exp_x1 = cursor_right - scaled_icon_size
        rects["expand"] = (exp_x1, box_y1, cursor_right, box_y2)

    return rects


def hit_test_rect(
    pixel_x: float,
    pixel_y: float,
    rect: tuple[float, float, float, float],
    hit_padding: float,
) -> bool:
    """Return whether (pixel_x, pixel_y) falls inside rect expanded by hit_padding."""
    x1, y1, x2, y2 = rect
    return (x1 - hit_padding) <= pixel_x <= (x2 + hit_padding) and (y1 - hit_padding) <= pixel_y <= (y2 + hit_padding)


def hit_test_image_controls(
    pixel_x: float,
    pixel_y: float,
    *,
    x_left: float,
    x_right: float,
    y_top: float,
    scaled_h_padding: int,
    scaled_v_padding: int,
    scaled_control_size: int,
    scaled_action_gap: int,
    hit_padding: int,
    show_checkbox: bool,
    show_expand: bool,
    show_remove: bool,
) -> ImageControlHit | None:
    """Return which top-strip control sits under the pointer, or None if none match.

    Checkboxes take priority over action icons if expanded hit boxes overlap.
    """
    if show_checkbox:
        checkbox_rect = get_image_checkbox_rect(
            x_left,
            y_top,
            scaled_h_padding,
            scaled_v_padding,
            scaled_control_size,
        )
        if hit_test_rect(pixel_x, pixel_y, checkbox_rect, hit_padding):
            return "checkbox"

    if show_expand or show_remove:
        action_rects = get_image_action_rects(
            x_right,
            y_top,
            scaled_h_padding,
            scaled_v_padding,
            scaled_control_size,
            scaled_action_gap,
            has_expand=show_expand,
            has_remove=show_remove,
        )
        for action_name, rect in action_rects.items():
            if hit_test_rect(pixel_x, pixel_y, rect, hit_padding):
                return action_name  # type: ignore[return-value]

    return None


def draw_image_checkbox(
    canvas: tk.Canvas,
    rect: tuple[float, float, float, float],
    *,
    is_checked: bool,
    is_selected: bool,
    cell_bg_hex: str,
    selected_bg_hex: str,
    selected_text_hex: str,
    divider_color_hex: str,
    checkbox_size: int,
) -> None:
    """Draw the upper-left selection checkbox and optional checkmark onto canvas.

    When is_selected is True, it overrides is_checked for both fill and outline colors.
    """
    box_x1, box_y1, box_x2, box_y2 = rect
    if is_selected:
        box_fill = selected_bg_hex
        box_outline = selected_text_hex
    else:
        box_fill = selected_bg_hex if is_checked else cell_bg_hex
        box_outline = selected_bg_hex if is_checked else divider_color_hex

    canvas.create_rectangle(
        box_x1,
        box_y1,
        box_x2,
        box_y2,
        fill=box_fill,
        outline=box_outline,
        width=1,
        tags=("image_checkbox",),
    )
    if is_checked:
        canvas.create_line(
            box_x1 + checkbox_size * 0.22,
            box_y1 + checkbox_size * 0.52,
            box_x1 + checkbox_size * 0.44,
            box_y1 + checkbox_size * 0.74,
            box_x1 + checkbox_size * 0.80,
            box_y1 + checkbox_size * 0.28,
            fill=selected_text_hex,
            width=max(2, checkbox_size // 6),
            capstyle="round",
            joinstyle="round",
            tags=("image_checkbox_mark",),
        )


def draw_image_action_icons(
    canvas: tk.Canvas,
    action_rects: dict[str, tuple[float, float, float, float]],
    *,
    stroke_color: str,
    icon_size: int,
) -> None:
    """Draw the upper-right expand and remove vector icons onto canvas."""
    stroke_w = max(1, icon_size // 14) + 1
    inset = icon_size * 0.16

    expand_rect = action_rects.get("expand")
    if expand_rect is not None:
        ex1, ey1, ex2, ey2 = expand_rect
        left, top, right, bottom = ex1 + inset, ey1 + inset, ex2 - inset, ey2 - inset
        head = max(2.0, (right - left) * 0.38)
        canvas.create_line(
            left,
            bottom,
            right,
            top,
            fill=stroke_color,
            width=stroke_w,
            capstyle="round",
            tags=("image_action_expand",),
        )
        canvas.create_line(
            right - head,
            top,
            right,
            top,
            right,
            top + head,
            fill=stroke_color,
            width=stroke_w,
            capstyle="round",
            joinstyle="round",
            tags=("image_action_expand",),
        )
        canvas.create_line(
            left,
            bottom - head,
            left,
            bottom,
            left + head,
            bottom,
            fill=stroke_color,
            width=stroke_w,
            capstyle="round",
            joinstyle="round",
            tags=("image_action_expand",),
        )

    remove_rect = action_rects.get("remove")
    if remove_rect is not None:
        rx1, ry1, rx2, ry2 = remove_rect
        left, top, right, bottom = rx1 + inset, ry1 + inset, rx2 - inset, ry2 - inset
        canvas.create_line(
            left,
            top,
            right,
            bottom,
            fill=stroke_color,
            width=stroke_w,
            capstyle="round",
            tags=("image_action_remove",),
        )
        canvas.create_line(
            right,
            top,
            left,
            bottom,
            fill=stroke_color,
            width=stroke_w,
            capstyle="round",
            tags=("image_action_remove",),
        )


def truncate_text(text: str, max_width: int, measure_font: tkfont.Font) -> str:
    """Clip and truncate text with an ellipsis when it exceeds max_width."""
    if max_width <= MIN_TEXT_MEASURE_WIDTH or not text:
        return ""
    if measure_font.measure(text) <= max_width:
        return text

    ellipsis_w = measure_font.measure(TEXT_ELLIPSIS)
    target_w = max_width - ellipsis_w
    if target_w <= 0:
        return TEXT_ELLIPSIS

    low = 0
    high = len(text)
    best = 0
    while low <= high:
        mid = (low + high) // 2
        if measure_font.measure(text[:mid]) <= target_w:
            best = mid
            low = mid + 1
        else:
            high = mid - 1

    return text[:best] + TEXT_ELLIPSIS
