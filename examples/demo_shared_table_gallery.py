"""Demo showing CTkTable and CTkGallery sharing the same live data.

Demonstrates:
  - Connecting CTkGallery to CTkTable in one line via data=table.cget("data").
  - Switching between Table, Gallery, and Split view while keeping checkmarks, filter, and sort.
  - Combining Hide Broken (custom filter) with Checked Only (built-in toggle).
  - Live sorting by Category A-Z or Size High-Low, plus inline editing and row/card removal.
  - Clean Light/Dark theme switching and graceful window shutdown.

Author: Rafalus
Repository: https://github.com/RafalusWorks/ctkforge
"""

from pathlib import Path
from typing import Any

import customtkinter as ctk

from ctkforge import CTkGallery, CTkTable, unscale
from ctkforge.thumbnail_cache import parse_image_cell

IMAGES_DIR = Path(__file__).resolve().parent / "images"
PHOTO_FILES = sorted(IMAGES_DIR.glob("scenery_*.jpg"))

CATEGORIES = ("Mountains", "Coast", "Forest", "Valley", "Horizon", "Lake")
STATUSES = ("Active", "Active", "Review", "Active", "Archived", "Active")
CAMERAS = ("Sony A7 IV", "Canon EOS R5", "Fujifilm X100VI", "Nikon Z8", "Ricoh GR IIIx", "Leica Q3")

ctk.set_appearance_mode("Dark")
ctk.set_default_color_theme("blue")


def _file_size_kb(path: Path | None) -> float:
    """Return file size in kilobytes, or 0.0 when missing."""
    if path is None or not path.is_file():
        return 0.0
    return round(path.stat().st_size / 1024.0, 1)


def _is_valid_photo_row(row: list[Any]) -> bool:
    """Return True when the row's Photo cell points to an existing image file."""
    path, _ = parse_image_cell(row[0])
    return path is not None and Path(path).is_file()


def _format_card_label(row: list[Any]) -> str:
    """Build a compact two-line-free label from row data without hitting disk."""
    path, _ = parse_image_cell(row[0])
    if path is None:
        return ""
    return f"{Path(path).stem} · {row[1]} ({row[3]:.0f} KB)"


def _build_rows() -> list[list[Any]]:
    """Build 20 sample records: 6 scenery photos repeated 3 times, 1 missing file, and 1 blank row."""
    rows: list[list[Any]] = []
    for batch in range(1, 4):
        for idx, photo_path in enumerate(PHOTO_FILES):
            rows.append(
                [
                    photo_path,
                    CATEGORIES[idx % len(CATEGORIES)],
                    STATUSES[idx % len(STATUSES)],
                    _file_size_kb(photo_path) + batch,
                    CAMERAS[idx % len(CAMERAS)],
                ]
            )
    rows.append([IMAGES_DIR / "missing_photo.jpg", "Missing", "Broken", 0.0, "-"])
    rows.append([None, "Blank", "-", 0.0, "-"])
    return rows


def main() -> None:
    """Launch the shared Table + Gallery demo window."""
    # --- 1. Window & State ---
    # Create the main window and bottom status readout variable.
    app = ctk.CTk()
    app.title("CTkTable & CTkGallery - Shared Live Data Demo")
    app.geometry("1280x720")
    app.minsize(820, 500)

    status_var = ctk.StringVar(value="")
    window_state = {"view": "Split", "split_width": 1280, "compact_width": 820, "ready": False}

    # --- 2. Callbacks & Helpers ---
    # Functions connected to top bar switches, widget actions, and window close.
    def _refresh_status(note: str = "") -> None:
        """Show visible vs total records and checked counts in the status bar."""
        checked_all = len(table.get_checked_ids())
        checked_vis = len(table.get_checked_ids(visible_only=True))
        tick_text = f"{checked_all}" if checked_all == checked_vis else f"{checked_vis} visible / {checked_all} total"
        prefix = f"{note} — " if note else ""
        status_var.set(
            f"{prefix}Showing {table.visible_count} / {table.total_count} record(s) | Checked: {tick_text}"
        )

    def _on_view_changed(choice: str) -> None:
        """Switch between Table only, Gallery only, and Split side-by-side layout."""
        prev_view = window_state["view"]
        if choice == "Table":
            gallery.grid_remove()
            table.grid(row=0, column=0, columnspan=2, sticky="nsew", padx=0)
            content.grid_columnconfigure(0, weight=1)
            content.grid_columnconfigure(1, weight=0)
        elif choice == "Gallery":
            table.grid_remove()
            gallery.grid(row=0, column=0, columnspan=2, sticky="nsew", padx=0)
            content.grid_columnconfigure(0, weight=1)
            content.grid_columnconfigure(1, weight=0)
        else:
            table.grid(row=0, column=0, columnspan=1, sticky="nsew", padx=(0, 6))
            gallery.grid(row=0, column=1, columnspan=1, sticky="nsew", padx=(6, 0))
            content.grid_columnconfigure(0, weight=1)
            content.grid_columnconfigure(1, weight=1)

        if window_state["ready"] and choice != prev_view:
            current_w, current_h = unscale(app, app.winfo_width(), app.winfo_height())
            compact_w = window_state["compact_width"]
            if prev_view == "Split":
                window_state["split_width"] = max(current_w, compact_w)
                if app.state() == "zoomed":
                    app.state("normal")
                    app.update_idletasks()
                    current_w, current_h = unscale(app, app.winfo_width(), app.winfo_height())
                if current_w > compact_w:
                    app.geometry(f"{compact_w}x{current_h}")
            elif choice == "Split":
                target_w = max(window_state["split_width"], compact_w)
                app.geometry(f"{target_w}x{current_h}")

        window_state["view"] = choice
        _refresh_status(f"View: {choice}")

    def _on_sort_changed(choice: str) -> None:
        """Sort the table so both views reorder together."""
        if choice == "Default":
            table.clear_sort()
            _refresh_status("Restored original order")
        elif choice == "Category A-Z":
            table.sort_by("Category", ascending=True)
            _refresh_status("Sorted by Category A-Z")
        else:
            table.sort_by("Size KB", ascending=False)
            _refresh_status("Sorted by Size High-Low")

    def _on_hide_broken_toggled() -> None:
        """Filter out missing or blank photos across both views without losing ticks."""
        if hide_broken_switch.get() == 1:
            table.set_filter(_is_valid_photo_row)
            _refresh_status("Hiding broken & blank records")
        else:
            table.set_filter(None)
            _refresh_status("Showing broken & blank records")

    def _on_checked_only_toggled() -> None:
        """Toggle showing only checked records (combines with Hide Broken)."""
        enabled = checked_only_switch.get() == 1
        table.set_checked_only(enabled)
        _refresh_status("Showing checked only" if enabled else "Showing checked & unchecked")

    def _clear_checks() -> None:
        """Clear all checkmarks (including hidden ones) across both views."""
        table.clear_checked_rows()
        _refresh_status("Cleared all checks")

    def _on_remove_record(record_id: int, _col: int | None = None) -> None:
        """Delete a record permanently from both views."""
        disp = table.get_display_row(record_id)
        if disp is not None:
            table.delete_rows(disp)
            _refresh_status(f"Deleted record_id={record_id}")

    def _on_table_check(record_id: int, checked: bool) -> None:
        """Report checkbox clicks originating in the table."""
        state = "checked" if checked else "unchecked"
        _refresh_status(f"Table {state} record_id={record_id}")

    def _on_gallery_check(record_id: int, checked: bool) -> None:
        """Report checkbox clicks originating in the gallery."""
        state = "checked" if checked else "unchecked"
        _refresh_status(f"Gallery {state} record_id={record_id}")

    def _toggle_theme(value: str) -> None:
        """Switch between Dark and Light appearance modes."""
        ctk.set_appearance_mode(value)

    def _on_closing() -> None:
        """Stop the event loop cleanly and destroy window resources."""
        app.quit()
        app.destroy()

    # --- 3. Top Bar (View Switch, Sort, Filters, Clear Checks & Theme Toggle) ---
    # Every control in the top menu bar, arranged in left-to-right screen order.
    top_bar = ctk.CTkFrame(app, fg_color="transparent")
    top_bar.pack(fill="x", padx=16, pady=(14, 8))

    ctk.CTkLabel(top_bar, text="View:").pack(side="left", padx=(0, 6))
    view_switch = ctk.CTkSegmentedButton(
        top_bar,
        values=["Split", "Table", "Gallery"],
        command=_on_view_changed,
    )
    view_switch.set("Split")
    view_switch.pack(side="left")

    ctk.CTkLabel(top_bar, text="Sort:").pack(side="left", padx=(14, 6))
    sort_switch = ctk.CTkSegmentedButton(
        top_bar,
        values=["Default", "Category A-Z", "Size High-Low"],
        command=_on_sort_changed,
    )
    sort_switch.set("Default")
    sort_switch.pack(side="left")

    hide_broken_switch = ctk.CTkSwitch(top_bar, text="Hide Broken", command=_on_hide_broken_toggled)
    hide_broken_switch.pack(side="left", padx=(14, 0))

    checked_only_switch = ctk.CTkSwitch(top_bar, text="Checked Only", command=_on_checked_only_toggled)
    checked_only_switch.pack(side="left", padx=(14, 0))

    ctk.CTkButton(top_bar, text="Clear Checks", width=110, command=_clear_checks).pack(side="left", padx=(14, 0))

    mode_switch = ctk.CTkSegmentedButton(top_bar, values=["Dark", "Light"], command=_toggle_theme)
    mode_switch.set("Dark")
    mode_switch.pack(side="right")

    # --- 4. Main Content Area (Shared CTkTable & CTkGallery) ---
    # Create the table first, then link the gallery in one line with data=table.cget("data").
    content = ctk.CTkFrame(app, fg_color="transparent")
    content.pack(fill="both", expand=True, padx=16, pady=6)
    content.grid_rowconfigure(0, weight=1)
    content.grid_columnconfigure(0, weight=1)
    content.grid_columnconfigure(1, weight=1)

    table = CTkTable(
        content,
        headers=["Photo", "Category", "Status", "Size KB", "Camera"],
        values=_build_rows(),
        sort_key={"Size KB": "float"},
        column_types={"Photo": "image"},
        column_widths={"Photo": 120, "Category": 100, "Status": 80, "Size KB": 85, "Camera": "fill"},
        row_height=100,
        image_checkboxes=True,
        image_remove_button=True,
        editable={"Category": True, "Camera": True},
        formatters={"Size KB": lambda v: f"{float(v):.1f}"},
        alternate_row_color=("gray92", "gray16"),
        on_image_check=_on_table_check,
        on_image_remove=_on_remove_record,
    )

    gallery = CTkGallery(
        content,
        data=table.cget("data"),
        image_column="Photo",
        formatter=_format_card_label,
        card_width=170,
        card_height=165,
        checkboxes=True,
        remove_button=True,
        card_hover_color=("gray82", "gray24"),
        on_check=_on_gallery_check,
        on_remove=_on_remove_record,
    )

    # --- 5. Bottom Status Bar ---
    # Single-line readout showing visible vs total record counts and checkmarks.
    status_bar = ctk.CTkLabel(app, textvariable=status_var, anchor="w")
    status_bar.pack(fill="x", padx=16, pady=(4, 12))

    # --- 6. Initial State & Event Loop ---
    # Start in Split view, compute compact width from the top bar, and wire clean shutdown.
    _on_view_changed("Split")
    app.update_idletasks()
    window_state["compact_width"] = max(1, unscale(app, top_bar.winfo_reqwidth()) + 48)
    app.minsize(window_state["compact_width"], 500)
    window_state["ready"] = True
    _refresh_status("Shared live data ready")
    app.protocol("WM_DELETE_WINDOW", _on_closing)
    app.mainloop()


if __name__ == "__main__":
    main()
