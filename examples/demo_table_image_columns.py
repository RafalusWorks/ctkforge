"""Demo of CTkTable image columns, dynamic label switching, preview panel, and double-click hook.

Demonstrates:
  - Read-only image column with shrink-to-fit thumbnails and reserved label zone.
  - Bare Path, (path, label), empty-label (path, ""), missing-file fallback, and blank None cells.
  - Switching thumbnail labels dynamically with set_column_formatter without reloading images.
  - Single-click side preview via command and double-click status via on_cell_double_click(row_id, col).
  - Light/Dark appearance mode toggle with a single thumbnail per image.

Author: Rafalus
Repository: https://github.com/RafalusWorks/ctkforge
"""

from pathlib import Path
from typing import Any

import customtkinter as ctk
from PIL import Image, ImageOps

from ctkforge import CTkTable

IMAGES_DIR = Path(__file__).resolve().parent / "images"
PHOTO_FILES = sorted(IMAGES_DIR.glob("scenery_*.jpg"))

ctk.set_appearance_mode("Dark")
ctk.set_default_color_theme("blue")


def _format_file_size(path_value: Any) -> str:
    """Return a compact file size string in kilobytes, or 'Missing' if the file is unavailable."""
    path = Path(path_value)
    if not path.is_file():
        return "Missing"
    return f"{path.stat().st_size / 1024:.1f} KB"


def _build_rows() -> list[list[Any]]:
    """Create sample rows covering standard photos, empty labels, a missing file, and a blank cell."""
    rows: list[list[Any]] = []
    categories = ["Mountains", "Coast", "Forest", "Valley", "Horizon", "Lake"]
    for idx, photo_path in enumerate(PHOTO_FILES):
        size_kb = _format_file_size(photo_path)
        cell_value: Any = (photo_path, "") if idx == 2 else photo_path
        note = "Empty label (stays top-aligned)" if idx == 2 else "Sample scenery photo"
        rows.append([cell_value, categories[idx % len(categories)], size_kb, note])

    missing_path = IMAGES_DIR / "missing_photo.jpg"
    rows.append([missing_path, "Missing", _format_file_size(missing_path), "Triggers broken-image placeholder"])
    rows.append([None, "Blank", "-", "Empty cell renders nothing"])
    return rows


def main() -> None:
    """Launch the interactive image-column demo window."""
    app = ctk.CTk()
    app.title("CTkTable - Image Columns Demo")
    app.geometry("1120x640")
    app.minsize(900, 480)

    preview_refs: dict[str, ctk.CTkImage | None] = {"current": None}

    top_bar = ctk.CTkFrame(app, fg_color="transparent")
    top_bar.pack(fill="x", padx=16, pady=(14, 8))

    ctk.CTkLabel(top_bar, text="Thumbnail Label:").pack(side="left", padx=(0, 8))
    label_mode = ctk.CTkSegmentedButton(top_bar, values=["File Name", "File Size", "Hide Label"])
    label_mode.set("File Name")
    label_mode.pack(side="left")

    status_var = ctk.StringVar(value="Checked: 0 image(s) — tick upper-left boxes or double-click a read-only cell.")

    def _on_image_check(_row_id: int, _col: int, _checked: bool) -> None:
        """Update the status bar with the current number of checked images."""
        count = len(table.get_checked_cells())
        status_var.set(f"Checked: {count} image(s)")

    def _clear_checks() -> None:
        """Uncheck all image checkboxes and refresh the status bar."""
        table.clear_checked_cells()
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
        table.delete_rows(display_row)
        count = len(table.get_checked_cells())
        status_var.set(f"Removed row_id={row_id} — Checked: {count} image(s)")

    def _on_double_click(row_id: int, col: int) -> None:
        """Show the permanent row ID and column index when a read-only cell is double-clicked."""
        record = table.get_row_by_id(row_id)
        status_var.set(f"Double-clicked row_id={row_id}, col={col} ({record[1]})")

    ctk.CTkButton(top_bar, text="Clear Checks", width=110, command=_clear_checks).pack(side="left", padx=(10, 0))

    def _toggle_mode(value: str) -> None:
        """Switch between Dark and Light appearance modes."""
        ctk.set_appearance_mode(value)

    mode_switch = ctk.CTkSegmentedButton(top_bar, values=["Dark", "Light"], command=_toggle_mode)
    mode_switch.set("Dark")
    mode_switch.pack(side="right")

    # Main split area: table takes all extra width, preview panel stays fixed at 280 px.
    content = ctk.CTkFrame(app, fg_color="transparent")
    content.pack(fill="both", expand=True, padx=16, pady=6)
    content.grid_columnconfigure(0, weight=1)
    content.grid_columnconfigure(1, weight=0, minsize=280)
    content.grid_rowconfigure(0, weight=1)

    # Side panel locked to 280x360, pinned top-right so it never stretches with the window.
    preview_frame = ctk.CTkFrame(content, width=280, height=300)
    preview_frame.grid(row=0, column=1, sticky="n", padx=(12, 0))
    # Prevent the panel from resizing to fit its packed child widgets.
    preview_frame.pack_propagate(False)

    # Header, image/placeholder area, and caption stacked top to bottom.
    ctk.CTkLabel(preview_frame, text="Preview", font=ctk.CTkFont(size=15, weight="bold")).pack(
        anchor="w", padx=14, pady=(14, 6)
    )
    preview_image_label = ctk.CTkLabel(preview_frame, text="Select a row")
    preview_image_label.pack(fill="both", expand=True, padx=14, pady=6)
    preview_caption = ctk.CTkLabel(preview_frame, text="", wraplength=240)
    preview_caption.pack(padx=14, pady=(0, 14))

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

    table = CTkTable(
        content,
        headers=["Photo", "Category", "File Size", "Notes"],
        values=_build_rows(),
        column_types={"Photo": "image"},
        column_widths={"default": "auto", "Photo": 160, "Category": 110, "File Size": 100},
        row_height=130,
        image_checkboxes=True,
        image_expand_button=True,
        image_remove_button=True,
        alternate_row_color=("gray92", "gray16"),
        justify={"default": "left", "Category": "center", "File Size": "center"},
        header_alignment="center",
        editable={"Notes": True},
        command=_update_preview,
        on_image_check=_on_image_check,
        on_image_expand=_on_expand_image,
        on_image_remove=_on_remove_image,
        on_cell_double_click=_on_double_click,
    )
    table.grid(row=0, column=0, sticky="nsew")

    def _on_label_mode_changed(choice: str) -> None:
        """Switch the image column's label formatter without reloading cached thumbnails."""
        if choice == "File Name":
            table.set_column_formatter("Photo", lambda p: Path(p).name)
        elif choice == "File Size":
            table.set_column_formatter("Photo", _format_file_size)
        else:
            table.set_column_formatter("Photo", lambda _p: "")

    label_mode.configure(command=_on_label_mode_changed)

    status_bar = ctk.CTkLabel(app, textvariable=status_var, anchor="w")
    status_bar.pack(fill="x", padx=16, pady=(4, 12))

    app.mainloop()


if __name__ == "__main__":
    main()
