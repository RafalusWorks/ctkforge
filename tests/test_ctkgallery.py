"""Automated test suite for CTkGallery."""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import customtkinter as ctk
import pytest
from PIL import Image

import ctkforge.thumbnail_cache as tc
from ctkforge import CTkGallery
from ctkforge.gallery.constants import TK_SHIFT_MASK
from ctkforge.gallery.layout import GalleryLayout
from ctkforge.geometry import scale
from ctkforge.image_controls import (
    IMAGE_ACTION_ICON_GAP,
    IMAGE_CELL_HORIZONTAL_PADDING,
    IMAGE_CELL_VERTICAL_PADDING,
    IMAGE_CHECKBOX_SIZE,
    get_image_action_rects,
    get_image_checkbox_rect,
)


def _wait_for_thumbnails(root: ctk.CTk, gallery: CTkGallery, timeout: float = 5.0) -> None:
    """Pump the Tk event loop until all queued background thumbnails finish."""
    deadline = time.monotonic() + timeout
    while gallery._thumbnail_cache.has_pending:
        root.update()
        if time.monotonic() >= deadline:
            raise AssertionError("Timed out waiting for background thumbnails to load")
        time.sleep(0.005)
    root.update()


@dataclass(slots=True)
class _Event:
    x: float = 0.0
    y: float = 0.0
    state: int = 0
    delta: int = 0


def _make_sample_images(tmp_path: Path, count: int = 4) -> list[Path]:
    """Create small JPEG sample files on disk and return their paths."""
    colors = [(220, 80, 60), (60, 180, 120), (70, 120, 220), (220, 190, 50)]
    paths: list[Path] = []
    for idx in range(count):
        path = tmp_path / f"photo_{idx:02d}.jpg"
        Image.new("RGB", (240, 160), colors[idx % len(colors)]).save(path, format="JPEG")
        paths.append(path)
    return paths


@pytest.fixture(scope="module")
def root() -> Any:
    """Provide a single off-screen CTk root window shared across gallery widget tests."""
    window = ctk.CTk()
    window.geometry("900x600+9999+9999")
    window.deiconify()
    yield window
    window.destroy()


def test_explorer_reflow_layout_math() -> None:
    """Verify fixed left margin, equal stretched gaps/right margin, and column snap-back."""
    card_w, card_h, gap = 180, 170, 14

    # Narrow viewport stays at 1 column without dividing by zero
    narrow = GalleryLayout.calculate(canvas_w=120, card_w=card_w, card_h=card_h, base_gap=gap, item_count=10)
    assert narrow.cols == 1
    assert narrow.rows == 10
    assert narrow.base_gap == gap
    assert GalleryLayout.get_card_rect(narrow, 0, 0.0)[0] == gap

    # Sweep across widths covering 1 -> 2 -> 3 -> 4 -> 5 columns
    seen_cols: set[int] = set()
    for width in range(200, 1050, 10):
        metrics = GalleryLayout.calculate(canvas_w=width, card_w=card_w, card_h=card_h, base_gap=gap, item_count=12)
        seen_cols.add(metrics.cols)

        first = GalleryLayout.get_card_rect(metrics, 0, 0.0)
        assert first[0] == gap, "Column 0 left margin must stay pinned at base_gap"

        if metrics.cols >= 2:
            second = GalleryLayout.get_card_rect(metrics, 1, 0.0)
            inter_gap = second[0] - first[2]
            last = GalleryLayout.get_card_rect(metrics, metrics.cols - 1, 0.0)
            right_margin = width - last[2]
            assert abs(inter_gap - metrics.col_gap) < 1e-6
            assert abs(right_margin - metrics.col_gap) < 1e-6
            assert inter_gap >= gap

    assert {1, 2, 3, 4, 5}.issubset(seen_cols)

    # Exact fit for 3 columns snaps col_gap back to base_gap
    exact_3 = 3 * card_w + 4 * gap
    snap_3 = GalleryLayout.calculate(canvas_w=exact_3, card_w=card_w, card_h=card_h, base_gap=gap, item_count=6)
    assert snap_3.cols == 3
    assert snap_3.col_gap == gap

    # Just below 4 columns stretches gaps, then adding 1 px snaps to 4 columns with base_gap
    exact_4 = 4 * card_w + 5 * gap
    before_4 = GalleryLayout.calculate(canvas_w=exact_4 - 1, card_w=card_w, card_h=card_h, base_gap=gap, item_count=8)
    at_4 = GalleryLayout.calculate(canvas_w=exact_4, card_w=card_w, card_h=card_h, base_gap=gap, item_count=8)
    assert before_4.cols == 3
    assert before_4.col_gap > gap
    assert at_4.cols == 4
    assert at_4.col_gap == gap


def test_hit_testing_excludes_gaps_and_margins(tmp_path: Path) -> None:
    """Clicking inside stretched gaps or empty trailing slots returns None."""
    metrics = GalleryLayout.calculate(canvas_w=640, card_w=180, card_h=170, base_gap=14, item_count=5)
    assert metrics.cols == 3

    first = GalleryLayout.get_card_rect(metrics, 0, 0.0)
    second = GalleryLayout.get_card_rect(metrics, 1, 0.0)

    assert GalleryLayout.get_item_at(metrics, first[0] + 10, first[1] + 10, 0.0, 5) == 0
    assert GalleryLayout.get_item_at(metrics, 5, first[1] + 10, 0.0, 5) is None
    assert GalleryLayout.get_item_at(metrics, first[2] + 2, first[1] + 10, 0.0, 5) is None
    assert GalleryLayout.get_item_at(metrics, second[0] + 10, second[1] + 10, 0.0, 5) == 1
    # Slot (row 1, col 2) is index 5, past item_count=5
    empty_slot = GalleryLayout.get_card_rect(metrics, 5, 0.0)
    assert GalleryLayout.get_item_at(metrics, empty_slot[0] + 10, empty_slot[1] + 10, 0.0, 5) is None


def test_virtualization_renders_only_visible_rows_and_overscan(root: ctk.CTk, tmp_path: Path) -> None:
    """With 120 items, only visible rows plus overscan cards are created on the canvas."""
    photos = _make_sample_images(tmp_path, count=2)
    items = [photos[i % 2] for i in range(120)]
    gallery = CTkGallery(root, width=600, height=380, items=items)
    try:
        gallery.pack(fill="both", expand=True)
        root.update()

        card_items = gallery._canvas.find_withtag("gallery_card")
        assert 0 < len(card_items) < 40

        gallery.scroll_to(119)
        root.update()
        assert gallery._scroll_controller.scroll_y > 0
        assert len(gallery._canvas.find_withtag("gallery_card")) < 40
    finally:
        gallery.destroy()


def test_item_shapes_blank_missing_and_corrupt(root: ctk.CTk, tmp_path: Path) -> None:
    """Supports Path, str, (path, label), (path, ''), missing/corrupt files, and blank None/'' tiles."""
    photos = _make_sample_images(tmp_path, count=2)
    corrupt_path = tmp_path / "corrupt.jpg"
    corrupt_path.write_bytes(b"not a real jpeg")
    missing_path = tmp_path / "missing.jpg"

    items: list[Any] = [
        photos[0],
        str(photos[1]),
        (photos[0], "Custom Caption"),
        (photos[1], ""),
        missing_path,
        corrupt_path,
        None,
        "",
    ]

    gallery = CTkGallery(
        root,
        width=820,
        height=460,
        items=items,
        checkboxes=True,
        expand_button=True,
        remove_button=True,
    )
    try:
        gallery.pack(fill="both", expand=True)
        root.update()
        _wait_for_thumbnails(root, gallery)

        assert gallery.get_displayed_label(0) == photos[0].name
        assert gallery.get_displayed_label(1) == photos[1].name
        assert gallery.get_displayed_label(2) == "Custom Caption"
        assert gallery.get_displayed_label(3) == ""
        assert gallery.get_displayed_label(4) == missing_path.name
        assert gallery.get_displayed_label(6) == ""
        assert gallery.get_displayed_label(7) == ""

        # 6 non-blank cards get controls and thumbnails; 2 blank tiles (None, '') do not
        assert len(gallery._canvas.find_withtag("gallery_card")) == 8
        assert len(gallery._canvas.find_withtag("image_checkbox")) == 6
        assert len(gallery._canvas.find_withtag("gallery_thumbnail")) == 6
        assert len(gallery._canvas.find_withtag("image_action_expand")) == 18
        assert len(gallery._canvas.find_withtag("image_action_remove")) == 12

        # Blank tiles remain selectable
        metrics = gallery._get_metrics()
        blank_rect = GalleryLayout.get_card_rect(metrics, 6, 0.0)
        gallery._on_body_click(_Event((blank_rect[0] + blank_rect[2]) / 2, (blank_rect[1] + blank_rect[3]) / 2))
        assert gallery.get_selected_items() == [6]
    finally:
        gallery.destroy()


def test_top_strip_controls_callbacks_and_cache(root: ctk.CTk, tmp_path: Path) -> None:
    """Controls fire permanent item_ids, ignore selection/double-click, and manage top-strip cache."""
    photos = _make_sample_images(tmp_path, count=3)
    checks: list[tuple[int, bool]] = []
    expands: list[int] = []
    removes: list[int] = []
    selects: list[list[int]] = []
    doubles: list[int] = []

    gallery = CTkGallery(
        root,
        width=700,
        height=400,
        items=photos,
        selection_mode="none",
        checkboxes=False,
        expand_button=False,
        remove_button=False,
        on_check=lambda item_id, state: checks.append((item_id, state)),
        on_expand=lambda item_id: expands.append(item_id),
        on_remove=lambda item_id: removes.append(item_id),
        on_select=lambda sel: selects.append(sel),
        on_double_click=lambda item_id: doubles.append(item_id),
    )
    try:
        gallery.pack(fill="both", expand=True)
        root.update()
        _wait_for_thumbnails(root, gallery)

        loads_no_strip = gallery._thumbnail_cache._load_count
        gallery.configure(expand_button=True)
        root.update()
        _wait_for_thumbnails(root, gallery)
        # Reserving the top strip clears thumbnails and reloads them
        assert gallery._thumbnail_cache._load_count > loads_no_strip

        loads_with_expand = gallery._thumbnail_cache._load_count
        scaled_h_pad = scale(gallery, IMAGE_CELL_HORIZONTAL_PADDING)
        scaled_v_pad = scale(gallery, IMAGE_CELL_VERTICAL_PADDING)
        scaled_size = scale(gallery, IMAGE_CHECKBOX_SIZE)
        scaled_gap = scale(gallery, IMAGE_ACTION_ICON_GAP)

        metrics = gallery._get_metrics()
        card0 = GalleryLayout.get_card_rect(metrics, 0, 0.0)
        only_expand = get_image_action_rects(
            card0[2], card0[1], scaled_h_pad, scaled_v_pad, scaled_size, scaled_gap, has_expand=True, has_remove=False
        )
        assert abs(only_expand["expand"][2] - (card0[2] - scaled_h_pad)) <= 0.1

        # Enabling checkbox and remove when expand was already active keeps cached thumbnails
        gallery.configure(checkboxes=True, remove_button=True)
        root.update()
        assert gallery._thumbnail_cache._load_count == loads_with_expand

        both_rects = get_image_action_rects(
            card0[2], card0[1], scaled_h_pad, scaled_v_pad, scaled_size, scaled_gap, has_expand=True, has_remove=True
        )
        assert both_rects["expand"][2] < both_rects["remove"][0]
        assert abs(both_rects["remove"][2] - (card0[2] - scaled_h_pad)) <= 0.1

        cb_rect = get_image_checkbox_rect(card0[0], card0[1], scaled_h_pad, scaled_v_pad, scaled_size)
        cb_pt = ((cb_rect[0] + cb_rect[2]) / 2, (cb_rect[1] + cb_rect[3]) / 2)
        exp_pt = (
            (both_rects["expand"][0] + both_rects["expand"][2]) / 2,
            (both_rects["expand"][1] + both_rects["expand"][3]) / 2,
        )
        rem_pt = (
            (both_rects["remove"][0] + both_rects["remove"][2]) / 2,
            (both_rects["remove"][1] + both_rects["remove"][3]) / 2,
        )

        id0 = gallery.get_item_id(0)
        gallery._on_body_click(_Event(*cb_pt))
        gallery._on_body_double_click(_Event(*cb_pt))
        gallery._on_body_click(_Event(*exp_pt))
        gallery._on_body_double_click(_Event(*exp_pt))
        gallery._on_body_click(_Event(*rem_pt))
        gallery._on_body_double_click(_Event(*rem_pt))

        assert checks == [(id0, True)]
        assert expands == [id0]
        assert removes == [id0]
        assert selects == []
        assert doubles == []
        # on_remove does not auto-delete
        assert len(gallery.get()) == 3
        assert gallery.get_checked_items() == [0]

        # Double-clicking the card body fires on_double_click with item_id
        body_pt = ((card0[0] + card0[2]) / 2, (card0[1] + card0[3]) / 2)
        gallery._on_body_double_click(_Event(*body_pt))
        assert doubles == [id0]
    finally:
        gallery.destroy()


def test_crud_item_id_stability_and_checked_state(root: ctk.CTk, tmp_path: Path) -> None:
    """Permanent item IDs and checkmarks follow items across insert, update, and delete."""
    photos = _make_sample_images(tmp_path, count=4)
    gallery = CTkGallery(root, width=700, height=400, items=photos[:3], checkboxes=True)
    try:
        gallery.pack(fill="both", expand=True)
        root.update()

        id_of_b = gallery.get_item_id(1)
        gallery.set_item_checked(1, True)
        assert gallery.is_item_checked(1) is True
        assert gallery.get_checked_items() == [1]

        # Insert before index 1 shifts index 1 -> 2 while keeping ID and check state
        inserted_pos = gallery.insert_item(0, photos[3])
        assert inserted_pos == 0
        assert gallery.get_item_index(id_of_b) == 2
        assert gallery.get_item_by_id(id_of_b) == photos[1]
        assert gallery.get_checked_items() == [2]
        assert gallery.get_item_id([0, 2]) == [gallery.get_item_id(0), id_of_b]
        assert gallery.get_item_index([id_of_b]) == [2]

        # Delete index 0 shifts id_of_b back to index 1
        gallery.delete_items(0)
        assert gallery.get_item_index(id_of_b) == 1
        assert gallery.get_checked_items() == [1]

        # Updating an item to a blank slot keeps its ID but clears its check state
        gallery.update_item(1, None)
        assert gallery.get_item_index(id_of_b) == 1
        assert gallery.is_item_checked(1) is False
        assert gallery.get_checked_items() == []

        gallery.set_item_checked(0, True)
        gallery.clear_checked_items()
        assert gallery.get_checked_items() == []
    finally:
        gallery.destroy()


def test_formatter_and_thumbnail_cache_behavior(root: ctk.CTk, tmp_path: Path) -> None:
    """Switching label formatters updates labels without reloading cached thumbnails."""
    photos = _make_sample_images(tmp_path, count=3)
    gallery = CTkGallery(
        root,
        width=700,
        height=400,
        items=photos,
        image_cache_size=10,
        formatter=lambda p: f"Name: {Path(p).stem}",
    )
    try:
        gallery.pack(fill="both", expand=True)
        root.update()
        _wait_for_thumbnails(root, gallery)

        assert gallery.get_displayed_label(0) == "Name: photo_00"
        assert gallery.get_formatter() is not None

        loads_after_render = gallery._thumbnail_cache._load_count
        gallery.set_formatter(lambda p: f"{Path(p).stat().st_size} B")
        root.update()
        assert gallery.get_displayed_label(0).endswith(" B")
        assert gallery._thumbnail_cache._load_count == loads_after_render

        gallery.set_formatter(None)
        root.update()
        assert gallery.get_displayed_label(0) == photos[0].name
        assert gallery._thumbnail_cache._load_count == loads_after_render

        # Reducing image_cache_size evicts oldest thumbnails down to max_size=2
        gallery.configure(image_cache_size=2)
        assert gallery._thumbnail_cache.size == 2
        assert gallery.cget("image_cache_size") == 2

        gallery.clear_image_cache(redraw=False)
        assert gallery._thumbnail_cache.size == 0
    finally:
        gallery.destroy()


def test_selection_and_keyboard_navigation(root: ctk.CTk, tmp_path: Path) -> None:
    """Multiple selection, Shift+Arrows, Home/End, PageUp/PageDown, Ctrl+A, Escape work; Space/Enter do nothing."""
    photos = _make_sample_images(tmp_path, count=2)
    items = [photos[i % 2] for i in range(9)]
    gallery = CTkGallery(
        root,
        width=640,
        height=400,
        items=items,
        selection_mode="multiple",
        on_double_click=lambda _id: pytest.fail("Enter must not fire on_double_click"),
    )
    try:
        gallery.pack(fill="both", expand=True)
        root.update()

        cols = gallery._get_metrics().cols
        assert cols >= 2

        # Ctrl+Click toggles multiple items
        gallery._selection_manager.apply_click(0)
        gallery._selection_manager.apply_click(2, is_ctrl=True)
        assert gallery.get_selected_items() == [0, 2]

        # Shift+Click selects linear range
        gallery._selection_manager.apply_click(1)
        gallery._selection_manager.apply_click(4, is_shift=True)
        assert gallery.get_selected_items() == [1, 2, 3, 4]

        # Keyboard routing
        router = gallery._keyboard_router
        router._on_home(_Event())
        assert gallery.get_selected_items() == [0]

        router._move_by(1, _Event(state=TK_SHIFT_MASK))
        assert gallery.get_selected_items() == [0, 1]

        router._move_by(cols, _Event())
        assert gallery.get_selected_items() == [1 + cols]

        router._on_end(_Event())
        assert gallery.get_selected_items() == [8]

        router._on_select_all(_Event())
        assert gallery.get_selected_items() == list(range(9))

        router._on_escape(_Event())
        assert gallery.get_selected_items() == []

        # Space and Enter have no gallery bindings
        assert not gallery._canvas.bind("<space>")
        assert not gallery._canvas.bind("<Return>")

        gallery.select_item(2)
        gallery.deselect_item(2)
        assert gallery.get_selected_items() == []
    finally:
        gallery.destroy()


def test_hover_cursor_theme_and_resize_cache_invalidation(root: ctk.CTk, tmp_path: Path) -> None:
    """Hover tint is opt-in, corner controls switch to hand2, theme switch keeps cache, card size clears cache."""
    photos = _make_sample_images(tmp_path, count=2)
    gallery = CTkGallery(
        root,
        width=640,
        height=400,
        items=photos,
        checkboxes=True,
        expand_button=True,
    )
    try:
        gallery.pack(fill="both", expand=True)
        root.update()
        _wait_for_thumbnails(root, gallery)

        assert gallery.cget("card_hover_color") is None
        metrics = gallery._get_metrics()
        card0 = GalleryLayout.get_card_rect(metrics, 0, 0.0)
        cb_rect = get_image_checkbox_rect(
            card0[0],
            card0[1],
            scale(gallery, IMAGE_CELL_HORIZONTAL_PADDING),
            scale(gallery, IMAGE_CELL_VERTICAL_PADDING),
            scale(gallery, IMAGE_CHECKBOX_SIZE),
        )

        # Hovering checkbox changes cursor to hand2, leaving resets it
        gallery._on_motion(_Event((cb_rect[0] + cb_rect[2]) / 2, (cb_rect[1] + cb_rect[3]) / 2))
        assert gallery._canvas.cget("cursor") == "hand2"
        gallery._on_leave(_Event())
        assert gallery._canvas.cget("cursor") == ""

        # Opt-in hover color highlights hovered card
        gallery.configure(card_hover_color=("#dddddd", "#333333"))
        gallery._on_motion(_Event((card0[0] + card0[2]) / 2, (card0[1] + card0[3]) / 2))
        assert gallery._hovered_index == 0
        assert gallery._canvas.cget("cursor") == ""

        # Appearance mode switch does not reload cached thumbnails
        loads_before_mode = gallery._thumbnail_cache._load_count
        current_mode = ctk.get_appearance_mode()
        next_mode = "Light" if current_mode == "Dark" else "Dark"
        ctk.set_appearance_mode(next_mode)
        root.update()
        assert gallery._thumbnail_cache._load_count == loads_before_mode
        ctk.set_appearance_mode(current_mode)
        root.update()

        # Changing card dimensions invalidates thumbnail cache
        gallery.configure(card_width=150, card_height=140)
        root.update()
        _wait_for_thumbnails(root, gallery)
        assert gallery._thumbnail_cache._load_count > loads_before_mode
        assert gallery.cget("card_width") == 150
        assert gallery.cget("card_height") == 140
    finally:
        gallery.destroy()


def test_loading_placeholder_replaced_by_thumbnail(
    root: ctk.CTk,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Placeholder rectangles appear right away and swap to real thumbnails after decoding."""
    photos = _make_sample_images(tmp_path, count=3)
    gate = threading.Event()
    real_decode = tc._decode_image_to_pil

    def _gated_decode(file_path: Path, box_w: int, box_h: int) -> Image.Image | None:
        gate.wait(timeout=2.0)
        return real_decode(file_path, box_w, box_h)

    monkeypatch.setattr(tc, "_decode_image_to_pil", _gated_decode)
    gallery = CTkGallery(root, width=700, height=400, items=photos)
    try:
        gallery.pack(fill="both", expand=True)
        root.update()

        assert len(gallery._canvas.find_withtag("gallery_thumbnail_placeholder")) == 3
        assert len(gallery._canvas.find_withtag("gallery_thumbnail")) == 0

        gate.set()
        _wait_for_thumbnails(root, gallery)

        assert len(gallery._canvas.find_withtag("gallery_thumbnail_placeholder")) == 0
        assert len(gallery._canvas.find_withtag("gallery_thumbnail")) == 3
    finally:
        gate.set()
        gallery.destroy()


def test_visible_priority_and_drop_scrolled_past(
    root: ctk.CTk,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Visible cards queue ahead of overscan, and scrolling drops unstarted top-row jobs."""
    items = _make_sample_images(tmp_path, count=45)
    gate = threading.Event()
    real_decode = tc._decode_image_to_pil

    def _gated_decode(file_path: Path, box_w: int, box_h: int) -> Image.Image | None:
        gate.wait(timeout=2.0)
        return real_decode(file_path, box_w, box_h)

    monkeypatch.setattr(tc, "_decode_image_to_pil", _gated_decode)
    pool = tc._get_worker_pool()
    real_submit = pool.submit_batch
    recorded_jobs: list[tc._DecodeJob] = []

    def _spy_submit(jobs: list[tc._DecodeJob], cancel_jobs: list[tc._DecodeJob] | None = None) -> None:
        recorded_jobs.extend(jobs)
        real_submit(jobs, cancel_jobs)

    monkeypatch.setattr(pool, "submit_batch", _spy_submit)
    gallery = CTkGallery(root, width=600, height=220, items=items)
    try:
        gallery.pack(fill="both", expand=True)
        root.update()

        priorities = [job.priority for job in recorded_jobs]
        assert tc.PRIORITY_VISIBLE in priorities
        assert tc.PRIORITY_OVERSCAN in priorities
        # Every visible job submitted in the initial batch comes before the first overscan job.
        first_overscan = priorities.index(tc.PRIORITY_OVERSCAN)
        assert all(p == tc.PRIORITY_VISIBLE for p in priorities[:first_overscan])
        assert all(p == tc.PRIORITY_OVERSCAN for p in priorities[first_overscan:])

        initial_jobs = list(recorded_jobs)
        gallery.scroll_to(44)
        root.update()

        assert any(job.cancelled and not job.started for job in initial_jobs)
    finally:
        gate.set()
        gallery.destroy()


def test_rapid_scroll_burst_coalesced(root: ctk.CTk, tmp_path: Path) -> None:
    """Rapid wheel ticks collapse into far fewer redraws while preserving the final offset."""
    photos = _make_sample_images(tmp_path, count=2)
    items = [photos[i % 2] for i in range(120)]
    gallery = CTkGallery(root, width=600, height=380, items=items)
    try:
        gallery.pack(fill="both", expand=True)
        root.update()
        _wait_for_thumbnails(root, gallery)

        redraw_count = 0
        original_redraw = gallery._redraw

        def _counting_redraw() -> None:
            nonlocal redraw_count
            redraw_count += 1
            original_redraw()

        gallery._redraw = _counting_redraw  # type: ignore[method-assign]
        gallery._scroll_controller._redraw = _counting_redraw
        gallery._scroll_controller._last_redraw_time = 0.0

        for _ in range(25):
            gallery._scroll_controller._on_mousewheel(_Event(delta=-120))

        assert gallery._scroll_controller.scroll_y > 0.0
        deadline = time.monotonic() + 0.06
        while time.monotonic() < deadline:
            root.update()
            time.sleep(0.005)

        assert redraw_count <= 4
    finally:
        gallery.destroy()


def test_stale_inflight_decode_discarded_after_clear(
    root: ctk.CTk,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Clearing the cache discards in-flight results from the older generation."""
    photo = _make_sample_images(tmp_path, count=1)[0]
    started = threading.Event()
    release = threading.Event()
    real_decode = tc._decode_image_to_pil

    def _blocking_decode(file_path: Path, box_w: int, box_h: int) -> Image.Image | None:
        started.set()
        release.wait(timeout=2.0)
        return real_decode(file_path, box_w, box_h)

    monkeypatch.setattr(tc, "_decode_image_to_pil", _blocking_decode)
    gallery = CTkGallery(root, width=600, height=380, items=[photo])
    try:
        gallery.pack(fill="both", expand=True)
        root.update()
        assert started.wait(timeout=2.0)

        gallery.clear_image_cache(redraw=False)
        release.set()
        deadline = time.monotonic() + 0.08
        while time.monotonic() < deadline:
            root.update()
            time.sleep(0.005)

        assert gallery._thumbnail_cache.size == 0
        assert gallery._thumbnail_cache._load_count == 0
    finally:
        release.set()
        gallery.destroy()


def test_destroy_mid_load_is_clean(
    root: ctk.CTk,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Destroying a gallery while thumbnails are decoding produces no TclError or live non-daemon workers."""
    photos = _make_sample_images(tmp_path, count=4)
    started = threading.Event()
    release = threading.Event()
    real_decode = tc._decode_image_to_pil

    def _slow_decode(file_path: Path, box_w: int, box_h: int) -> Image.Image | None:
        started.set()
        release.wait(timeout=2.0)
        return real_decode(file_path, box_w, box_h)

    monkeypatch.setattr(tc, "_decode_image_to_pil", _slow_decode)
    gallery = CTkGallery(root, width=700, height=400, items=photos)
    gallery.pack(fill="both", expand=True)
    root.update()
    assert started.wait(timeout=2.0)

    cache = gallery._thumbnail_cache
    gallery.destroy()
    release.set()

    deadline = time.monotonic() + 0.08
    while time.monotonic() < deadline:
        root.update()
        time.sleep(0.005)

    assert cache._closed is True
    thumb_threads = [t for t in threading.enumerate() if t.name.startswith("ctkforge-thumb-")]
    assert thumb_threads
    assert all(t.daemon for t in thumb_threads)


def test_gallery_1d_sort_filter_and_selection_remap(root: ctk.CTk, tmp_path: Path) -> None:
    """Built-in 1D sorting and filtering preserve ticks, keep blanks last, and remap selection."""
    photos = _make_sample_images(tmp_path, count=3)  # img_0, img_1, img_2
    items = [
        (photos[2], "Charlie"),
        (photos[0], "Alpha"),
        None,
        (photos[1], "Bravo"),
    ]
    selects: list[list[int]] = []
    gallery = CTkGallery(
        root,
        width=700,
        height=400,
        items=items,
        selection_mode="multiple",
        checkboxes=True,
        on_select=selects.append,
    )
    try:
        gallery.pack(fill="both", expand=True)
        root.update()

        gallery.set_item_checked(0, True)  # Charlie (id 0)
        gallery.select_item(0)  # Charlie
        gallery.select_item(1)  # Alpha
        selects.clear()

        gallery.sort_by(ascending=True)
        assert [gallery.get_displayed_label(i) for i in range(4)] == ["Alpha", "Bravo", "Charlie", ""]
        assert gallery.get_checked_items() == [2]
        assert gallery.get_selected_items() == [0, 2]

        # Descending keeps blank at the end too
        gallery.sort_by(ascending=False)
        assert [gallery.get_displayed_label(i) for i in range(4)] == ["Charlie", "Bravo", "Alpha", ""]
        assert gallery.get_checked_items() == [0]

        # Filtering out Charlie drops its selection immediately but keeps its tick
        gallery.set_filter(lambda item: item is not None and item[1] != "Charlie")
        assert gallery.visible_count == 2
        assert gallery.total_count == 4
        assert gallery.get_item_index(0) is None
        assert gallery.get_selected_items() == [1]  # Alpha stayed selected

        # Un-filtering puts Charlie back sorted, keeps tick, does NOT resurrect selection
        gallery.clear_filter()
        assert gallery.get_selected_items() == [2]  # Alpha moved back to index 2 in Z-A order
        assert gallery.get_checked_ids() == [0]

        # Delete Charlie and clear sort -> Charlie is never resurrected
        charlie_idx = gallery.get_item_index(0)
        assert charlie_idx is not None
        gallery.delete_items(charlie_idx)
        gallery.clear_sort()
        assert gallery.total_count == 3
        with pytest.raises(IndexError):
            gallery.get_item_index(0)
    finally:
        gallery.destroy()


def test_gallery_2d_modes_labels_and_default_sort(root: ctk.CTk, tmp_path: Path) -> None:
    """2D gallery defaults image_column to 0, supports all 4 label modes, and sorts cleanly."""
    from ctkforge.data_store import CTkDataStore

    photos = _make_sample_images(tmp_path, count=2)
    rows = [
        [photos[1], "Zebra", 20],
        [photos[0], "Apple", 10],
    ]
    store = CTkDataStore(rows, headers=["Photo", "Title", "Score"])

    # Rule 2: 2D store attached without image_column defaults to column 0
    gallery = CTkGallery(root, width=700, height=400, data=store)
    try:
        gallery.pack(fill="both", expand=True)
        root.update()
        assert gallery._get_effective_image_col() == 0
        # Mode 4 (neither label_column nor formatter): filename
        assert gallery.get_displayed_label(0) == photos[1].name

        # Rule 3: sort_by() with no key sorts by image_column when label_column is unset
        gallery.sort_by()
        assert gallery.get_displayed_label(0) == photos[0].name

        # Mode 3 (label_column only)
        gallery.configure(label_column="Title")
        assert gallery.get_displayed_label(0) == "Apple"
        gallery.sort_by(ascending=False)
        assert gallery.get_displayed_label(0) == "Zebra"

        # Mode 1 (both label_column and formatter -> column value passed to formatter)
        gallery.configure(formatter=lambda val: f"[{val.upper()}]")
        assert gallery.get_displayed_label(0) == "[ZEBRA]"

        # Mode 2 (formatter only -> full 2D row passed to formatter)
        gallery.configure(label_column=None, formatter=lambda row: f"{row[1]}={row[2]}")
        assert gallery.get_displayed_label(0) == "Zebra=20"
    finally:
        gallery.destroy()


def test_shared_store_live_sync_between_table_and_gallery(root: ctk.CTk, tmp_path: Path) -> None:
    """CTkTable and CTkGallery linked via table.cget('data') stay in sync without double-firing check callbacks."""
    from ctkforge import CTkTable

    photos = _make_sample_images(tmp_path, count=3)
    table_checks: list[tuple[int, bool]] = []
    gallery_checks: list[tuple[int, bool]] = []

    table = CTkTable(
        root,
        headers=["Photo", "Category", "Size"],
        values=[
            [photos[0], "Lake", 10],
            [photos[1], "Coast", 30],
            [photos[2], "Forest", 20],
        ],
        sort_key={"Size": "int"},
        column_types={"Photo": "image"},
        image_checkboxes=True,
        on_image_check=lambda rid, checked: table_checks.append((rid, checked)),
    )
    shared = table.cget("data")
    gallery = CTkGallery(
        root,
        data=shared,
        image_column="Photo",
        label_column="Category",
        checkboxes=True,
        on_check=lambda rid, checked: gallery_checks.append((rid, checked)),
    )
    try:
        table.pack(fill="both", expand=True)
        gallery.pack(fill="both", expand=True)
        root.update()

        with pytest.raises(ValueError, match="Cannot pass both"):
            CTkGallery(root, data=shared, items=photos)

        # Tick in table -> gallery sees it immediately, gallery.on_check does NOT fire
        table.set_row_checked(1, True, notify=True)
        assert gallery.is_item_checked(1) is True
        assert len(table_checks) == 1
        assert gallery_checks == []

        # Sort in table -> gallery reorders in lockstep
        table.sort_by("Size", ascending=True)
        assert [gallery.get_displayed_label(i) for i in range(3)] == ["Lake", "Forest", "Coast"]
        assert gallery.get_checked_items() == [2]

        # Checked-only filter hides unchecked rows in both views
        table.set_checked_only(True)
        assert table.visible_count == 1
        assert gallery.visible_count == 1
        assert gallery.get_displayed_label(0) == "Coast"

        # Rule 5: configure(items=...) resets the shared store in place for both widgets
        gallery.configure(items=[[photos[0], "Fresh", 1]])
        assert table.total_count == 1
        assert table.get_cell(0, "Category") == "Fresh"
    finally:
        gallery.destroy()
        table.destroy()

    # Destroying widgets unsubscribed cleanly from the shared data object
    assert shared._listeners == []
    assert shared._image_col_predicates == []
