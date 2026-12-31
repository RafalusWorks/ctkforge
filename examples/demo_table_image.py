"""Demo of CTkTable image columns, dynamic label switching, preview panel, and double-click hook.

Demonstrates:
  - Read-only image column with shrink-to-fit thumbnails and reserved label zone.
  - Bare Path, (path, label), empty-label (path, ""), missing-file fallback, and blank None cells.
  - Switching thumbnail labels dynamically with set_column_formatter without reloading images.
  - Built-in filtering (Hide Broken) that keeps checkmarks, sort state, and custom cell colors intact.
  - Single-click side preview via on_select and double-click status via on_cell_double_click(row_id, col).
  - Light/Dark appearance mode toggle with a single thumbnail per image.

Author: Rafalus
Repository: https://github.com/RafalusWorks/ctkforge
"""

import random
from pathlib import Path
from typing import Any

import customtkinter as ctk
from PIL import Image, ImageOps

from ctkforge import CTkTable

IMAGES_DIR = Path(__file__).resolve().parent / "images"
PHOTO_FILES = sorted(IMAGES_DIR.glob("scenery_*.jpg")) * 2

WHITE_BALANCES = (
    "Auto (AWB)",
    "Daylight (5200K)",
    "Shade (7000K)",
    "Cloudy (6000K)",
    "Tungsten (3200K)",
    "Fluorescent (4000K)",
    "Flash (5500K)",
    "Custom (4800K)",
)
SHUTTER_SPEEDS = (
    "1/4000s",
    "1/2000s",
    "1/1000s",
    "1/500s",
    "1/250s",
    "1/125s",
    "1/100s",
    "1/60s",
    "1/30s",
)
CAMERAS = (
    "Sony A7 IV",
    "Canon EOS R5",
    "Fujifilm X100VI",
    "Nikon Z8",
    "Ricoh GR IIIx",
    "Leica Q3",
)
LENS_MODELS = (
    "Sony FE 24-70mm f/2.8 GM II",
    "Canon RF 50mm f/1.2L USM",
    "Sigma 35mm f/1.4 DG DN Art",
    "Nikon NIKKOR Z 70-200mm f/2.8 VR S",
    "Tamron 28-75mm f/2.8 Di III VXD G2",
    "Fujifilm XF 23mm f/1.4 R LM WR",
)
STATUS_COLORS: dict[str, tuple[str, str]] = {
    "Inactive": ("#c0392b", "#e74c3c"),  # Red
    "Probation": ("#d35400", "#e67e22"),  # Orange
}

PREVIEW_WIDTH = 280
PREVIEW_GAP = 12
PREVIEW_TOTAL_WIDTH = PREVIEW_WIDTH + PREVIEW_GAP
MIN_WIDTH_WITH_PREVIEW = 900
MIN_WIDTH_NO_PREVIEW = 820
MIN_HEIGHT = 480

ctk.set_appearance_mode("Dark")
ctk.set_default_color_theme("blue")


def _format_file_size(path_value: Any) -> str:
    """Return a compact file size string in kilobytes, or 'Missing' if the file is unavailable."""
    path = Path(path_value)
    if not path.is_file():
        return "Missing"
    return f"{path.stat().st_size / 1024:.1f} KB"


def _format_photo_filename(cell_value: Any) -> str:
    """Return only the file name in text mode, unwrapping (path, label) tuples and blank cells."""
    raw_path = cell_value[0] if isinstance(cell_value, tuple) else cell_value
    if not raw_path:
        return ""
    return Path(raw_path).name


def _format_ai_blended(value: Any) -> str:
    """Format AI-blended percentage into a block-shaded bar with percentage, passing '-' through."""
    if value in (None, "", "-"):
        return "-"
    pct = int(str(value).rstrip("%"))
    filled = min(10, max(0, pct // 10))
    return f"[{'█' * filled}{'░' * (10 - filled)}] {pct:>3}%"


def _format_ai_blended_plain(value: Any) -> str:
    """Format AI-blended value as a plain percentage string, passing '-' through."""
    if value in (None, "", "-"):
        return "-"
    return f"{int(str(value).rstrip('%'))}%"


def _is_valid_photo_row(row: list[Any]) -> bool:
    """Return True when the row's Photo cell points to an existing file on disk."""
    photo_val = row[0]
    raw_path = photo_val[0] if isinstance(photo_val, tuple) else photo_val
    return bool(raw_path) and Path(raw_path).is_file()


def _build_rows(repeats: int = 6) -> list[list[Any]]:
    """Create 38 sample rows: 6 photos repeated 6 times, 1 missing file, and 1 blank cell."""
    rows: list[list[Any]] = []
    categories = ["Mountains", "Coast", "Forest", "Valley", "Horizon", "Lake"]
    for batch in range(1, repeats + 1):
        for idx, photo_path in enumerate(PHOTO_FILES):
            cell_value: Any = (photo_path, "") if batch == 1 and idx == 2 else photo_path
            note = "Empty label (stays top-aligned)" if batch == 1 and idx == 2 else f"Sample scenery photo #{batch}"
            status_val = random.choice(("Inactive", "Probation")) if random.random() < 0.25 else "Active"
            rows.append(
                [
                    cell_value,
                    categories[idx % len(categories)],
                    status_val,
                    random.randrange(0, 101, 5),
                    random.choice(CAMERAS),
                    random.choice(LENS_MODELS),
                    random.choice(SHUTTER_SPEEDS),
                    random.choice(WHITE_BALANCES),
                    note,
                ]
            )

    missing_path = IMAGES_DIR / "missing_photo.jpg"
    rows.append(
        [
            missing_path,
            "Missing",
            "-",
            "-",
            "-",
            "-",
            "-",
            "-",
            "Triggers broken-image placeholder",
        ]
    )
    rows.append([None, "Blank", "-", "-", "-", "-", "-", "-", "Empty cell renders nothing"])
    return rows


def main() -> None:
    """Launch the interactive image-column demo window."""
    # --- 1. Window & State ---
    # Set up the main window, starting dimensions, and shared runtime state.
    app = ctk.CTk()
    app.title("CTkTable - Image Columns Demo")
    app.geometry("1120x640")
    app.minsize(MIN_WIDTH_NO_PREVIEW, MIN_HEIGHT)

    preview_refs: dict[str, ctk.CTkImage | None] = {"current": None}
    preview_visible = {"value": False}  # Start with the preview panel hidden
    all_rows = _build_rows()
    status_var = ctk.StringVar(value="Checked: 0 image(s) — tick upper-left boxes or double-click a read-only cell.")

    # --- 2. Callbacks & Helpers ---
    # All functions triggered by buttons, switches, and table clicks live here.
    def _on_image_check(_row_id: int, _checked: bool) -> None:
        """Update the status bar with the current number of checked images."""
        count = len(table.get_checked_ids())
        status_var.set(f"Checked: {count} image(s)")

    def _clear_checks() -> None:
        """Uncheck all image checkboxes and refresh the status bar."""
        table.clear_checked_rows()
        status_var.set("Checked: 0 image(s)")

    def _on_expand_image(row_id: int, _col: int) -> None:
        """Open a simple modal window displaying the clicked image at a larger size."""
        record = table.get_row_by_id(row_id)
        photo_val = record[0]
        photo_path = photo_val[0] if isinstance(photo_val, tuple) else photo_val
        path = Path(photo_path) if photo_path else None

        dialog = ctk.CTkToplevel(app)
        dialog.title(path.name if path is not None else "Image")
        dialog.geometry("700x480")
        dialog.transient(app)
        dialog.grab_set()

        if path is None or not path.is_file():
            ctk.CTkLabel(dialog, text=f"File missing: {path.name if path else ''}").pack(expand=True)
            return

        with Image.open(path) as img:
            prepared = ImageOps.exif_transpose(img).copy()
            prepared.thumbnail((640, 420), Image.Resampling.LANCZOS)
            size = prepared.size
        modal_img = ctk.CTkImage(light_image=prepared, dark_image=prepared, size=size)
        img_label = ctk.CTkLabel(dialog, text="", image=modal_img)
        img_label.pack(expand=True, padx=16, pady=16)

    def _on_remove_image(row_id: int, _col: int) -> None:
        """Remove the clicked record from the table and refresh the status bar."""
        display_row = table.get_display_row(row_id)
        if display_row is None:
            return
        table.delete_rows(display_row)
        count = len(table.get_checked_ids())
        status_var.set(f"Removed row_id={row_id} — Checked: {count} image(s)")

    def _on_double_click(row_id: int, col: int) -> None:
        """Show the internal row ID and column index when a read-only cell is double-clicked."""
        record = table.get_row_by_id(row_id)
        status_var.set(f"Double-clicked row_id={row_id}, col={col} ({record[1]})")

    def _toggle_mode(value: str) -> None:
        """Switch between Dark and Light appearance modes."""
        ctk.set_appearance_mode(value)

    def _clear_preview(message: str, caption: str = "") -> None:
        """Detach the current preview image from the label before releasing its reference."""
        preview_image_label.configure(image=None)
        # CTkLabel._update_image() skips None, so clear the inner tk.Label directly
        preview_image_label._label.configure(image="")
        preview_refs["current"] = None
        preview_image_label.configure(text=message)
        preview_caption.configure(text=caption)

    def _update_preview(selected_rows: list[int]) -> None:
        """Display a larger preview of the selected row's photo in the side panel."""
        if not selected_rows:
            _clear_preview("Select a row")
            return

        row_val = table.get_cell(selected_rows[0], "Photo")
        photo_path = row_val[0] if isinstance(row_val, tuple) else row_val
        if not photo_path:
            _clear_preview("Blank cell")
            return

        path = Path(photo_path)
        if not path.is_file():
            _clear_preview("File missing", caption=path.name)
            return

        with Image.open(path) as img:
            prepared = ImageOps.exif_transpose(img).copy()
            # Fit within the 280 px panel minus 14 px padding on each side.
            prepared.thumbnail((252, 252), Image.Resampling.LANCZOS)
            size = prepared.size
        ctk_img = ctk.CTkImage(light_image=prepared, dark_image=prepared, size=size)
        preview_image_label.configure(image=ctk_img, text="")
        preview_refs["current"] = ctk_img
        preview_caption.configure(text=f"{path.name} ({_format_file_size(path)})")

    def _apply_status_highlights() -> None:
        """Apply cell text colors to Status, Camera, and Lens Model for non-active rows."""
        total_rows = len(table.get())
        for row_idx in range(total_rows):
            status_val = str(table.get_cell(row_idx, "Status"))
            if status_val in STATUS_COLORS:
                color = STATUS_COLORS[status_val]
                table.set_cell_text_color(row_idx, "Status", color, redraw=False)
                table.set_cell_text_color(row_idx, "Camera", color, redraw=False)
                table.set_cell_text_color(row_idx, "Lens Model", color, redraw=False)
        table._redraw()

    def _on_show_images_toggled() -> None:
        """Switch the Photo column between thumbnail images and plain file names."""
        if show_images_switch.get() == 1:
            table.configure(column_types={"Photo": "image"}, row_height=130)
            table.set_column_formatter("Photo", lambda p: Path(p).name)
        else:
            table.configure(column_types={"Photo": "text"}, row_height=34)
            table.set_column_formatter("Photo", _format_photo_filename)

    def _on_custom_formatter_toggled() -> None:
        """Toggle block-bar formatting on or off for the AI-blended column."""
        if custom_formatter_switch.get() == 1:
            table.set_column_formatter("AI-blended", _format_ai_blended)
        else:
            table.set_column_formatter("AI-blended", _format_ai_blended_plain)

    def _on_custom_color_toggled() -> None:
        """Toggle cell text coloring on or off for Inactive and Probation rows."""
        if custom_color_switch.get() == 1:
            _apply_status_highlights()
        else:
            table.clear_cell_text_colors()

    def _on_hide_broken_toggled() -> None:
        """Hide or restore rows whose photo is missing, broken, or blank."""
        hide = hide_broken_switch.get() == 1
        if hide:
            table.set_filter(_is_valid_photo_row)
            hidden_count = table.total_count - table.visible_count
            status_var.set(f"Showing {table.visible_count} valid row(s) ({hidden_count} broken/blank hidden)")
        else:
            table.clear_filter()
            status_var.set(f"Showing all {table.visible_count} row(s)")

    def _on_show_preview_toggled() -> None:
        """Show or hide the side preview panel and resize the window width accordingly."""
        want_visible = show_preview_switch.get() == 1
        if want_visible == preview_visible["value"]:
            return
        preview_visible["value"] = want_visible

        scale = ctk.ScalingTracker.get_window_scaling(app) or 1.0
        logical_w = round(app.winfo_width() / scale)
        logical_h = round(app.winfo_height() / scale)

        if want_visible:
            preview_frame.grid()
            content.grid_columnconfigure(1, minsize=PREVIEW_WIDTH)
            app.minsize(MIN_WIDTH_WITH_PREVIEW, MIN_HEIGHT)
            new_w = max(MIN_WIDTH_WITH_PREVIEW, logical_w + PREVIEW_TOTAL_WIDTH)
        else:
            preview_frame.grid_remove()
            content.grid_columnconfigure(1, minsize=0)
            app.minsize(MIN_WIDTH_NO_PREVIEW, MIN_HEIGHT)
            new_w = max(MIN_WIDTH_NO_PREVIEW, logical_w - PREVIEW_TOTAL_WIDTH)

        app.geometry(f"{new_w}x{logical_h}")

    def _on_closing() -> None:
        """Stop the event loop immediately and destroy window resources."""
        app.quit()
        app.destroy()

    # --- 3. Top Bar (Menu Buttons, Switches & Theme Toggle) ---
    # Every control in the top menu bar, listed in exact left-to-right display order.
    top_bar = ctk.CTkFrame(app, fg_color="transparent")
    top_bar.pack(fill="x", padx=16, pady=(14, 8))

    ctk.CTkButton(top_bar, text="Clear Checks", width=110, command=_clear_checks).pack(side="left")

    show_images_switch = ctk.CTkSwitch(top_bar, text="Show Images", command=_on_show_images_toggled)
    show_images_switch.select()
    show_images_switch.pack(side="left", padx=(14, 0))

    custom_formatter_switch = ctk.CTkSwitch(
        top_bar,
        text="Custom Formatter",
        command=_on_custom_formatter_toggled,
    )
    custom_formatter_switch.select()
    custom_formatter_switch.pack(side="left", padx=(14, 0))

    custom_color_switch = ctk.CTkSwitch(top_bar, text="Custom Color", command=_on_custom_color_toggled)
    custom_color_switch.select()
    custom_color_switch.pack(side="left", padx=(14, 0))

    hide_broken_switch = ctk.CTkSwitch(top_bar, text="Hide Broken", command=_on_hide_broken_toggled)
    hide_broken_switch.pack(side="left", padx=(14, 0))

    show_preview_switch = ctk.CTkSwitch(top_bar, text="Show Preview", command=_on_show_preview_toggled)
    show_preview_switch.pack(side="left", padx=(14, 0))

    mode_switch = ctk.CTkSegmentedButton(top_bar, values=["Dark", "Light"], command=_toggle_mode)
    mode_switch.set("Dark")
    mode_switch.pack(side="right")

    # --- 4. Main Content Area (Table & Side Preview Panel) ---
    # Split layout: table fills remaining width; preview panel stays fixed at 280 px when visible.
    content = ctk.CTkFrame(app, fg_color="transparent")
    content.pack(fill="both", expand=True, padx=16, pady=6)
    content.grid_columnconfigure(0, weight=1)
    content.grid_columnconfigure(1, weight=0, minsize=0)
    content.grid_rowconfigure(0, weight=1)

    preview_frame = ctk.CTkFrame(content, width=PREVIEW_WIDTH, height=300)
    preview_frame.grid(row=0, column=1, sticky="n", padx=(PREVIEW_GAP, 0))
    preview_frame.grid_remove()
    preview_frame.pack_propagate(False)

    ctk.CTkLabel(preview_frame, text="Preview", font=ctk.CTkFont(size=15, weight="bold")).pack(
        anchor="w", padx=14, pady=(14, 6)
    )
    preview_image_label = ctk.CTkLabel(preview_frame, text="Select a row")
    preview_image_label.pack(fill="both", expand=True, padx=14, pady=6)
    preview_caption = ctk.CTkLabel(preview_frame, text="", wraplength=240)
    preview_caption.pack(padx=14, pady=(0, 14))

    table = CTkTable(
        content,
        headers=[
            "Photo",
            "Category",
            "Status",
            "AI-blended",
            "Camera",
            "Lens Model",
            "Shutter Speed",
            "White Balance",
            "Notes",
        ],
        values=all_rows,
        column_types={"Photo": "image"},
        formatters={"Photo": lambda p: Path(p).name, "AI-blended": _format_ai_blended},
        font={"AI-blended": ("Consolas", 12)},
        text_color={
            "Shutter Speed": ("#1b7a37", "#2ecc71"),  # Forest green (light) / emerald (dark)
        },
        column_widths={
            "default": "fill",
            "Photo": 160,
            "Category": 110,
            "Status": 110,
            "AI-blended": 160,
            "Camera": 150,
            "Lens Model": 260,
            "Shutter Speed": 130,
            "White Balance": 160,
            "Notes": 240,
        },
        row_height=130,
        image_checkboxes=True,
        image_expand_button=True,
        image_remove_button=True,
        alternate_row_color=("gray92", "gray16"),
        cell_alignment={
            "default": "left",
            "Category": "center",
            "Status": "center",
            "Shutter Speed": "center",
            "AI-blended": "center",
        },
        header_alignment="center",
        # Controls which columns can be edited by double-clicking a cell (all others are read-only)
        editable={"Category": True, "Camera": True, "Lens Model": True, "Notes": True},
        on_select=_update_preview,
        on_image_check=_on_image_check,
        on_image_expand=_on_expand_image,
        on_image_remove=_on_remove_image,
        on_cell_double_click=_on_double_click,
    )
    table.grid(row=0, column=0, sticky="nsew")

    # --- 5. Bottom Status Bar ---
    # Single-line readout at the bottom showing checked counts and action feedback.
    status_bar = ctk.CTkLabel(app, textvariable=status_var, anchor="w")
    status_bar.pack(fill="x", padx=16, pady=(4, 12))

    # --- 6. Initial State & Event Loop ---
    # Apply initial row highlights after all widgets are built, then start the app.
    _apply_status_highlights()
    app.protocol("WM_DELETE_WINDOW", _on_closing)
    app.mainloop()


if __name__ == "__main__":
    main()
