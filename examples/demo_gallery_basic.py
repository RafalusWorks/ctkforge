"""Demo of CTkGallery with 38 auto-reflowing photo cards, dynamic labels, and preview panel.

Demonstrates:
  - Repeating sample scenery photos 6 times (36 photos) plus 1 missing file and 1 blank tile (38 cards).
  - Auto-reflowing Windows Explorer-style grid spacing when resizing the window.
  - Dynamic label switching with set_formatter() without reloading cached thumbnails.
  - Host-side sorting (Default / Sort A-Z / Sort Z-A) passed back into configure(items=...).
  - Checkbox selection, modal expand preview, card removal, double-click callback, and Light/Dark mode toggle.

Author: Rafalus
Repository: https://github.com/RafalusWorks/ctkforge
"""

from pathlib import Path
from typing import Any

import customtkinter as ctk
from PIL import Image, ImageOps

from ctkforge import CTkGallery
from ctkforge.thumbnail_cache import parse_image_cell

IMAGES_DIR = Path(__file__).resolve().parent / "images"
PHOTO_FILES = sorted(IMAGES_DIR.glob("scenery_*.jpg"))

ctk.set_appearance_mode("Dark")
ctk.set_default_color_theme("blue")


def _format_file_size(path_value: Any) -> str:
    """Return a compact file size string in kilobytes, or 'Missing' if unavailable."""
    path = Path(path_value)
    if not path.is_file():
        return "Missing"
    return f"{path.stat().st_size / 1024:.1f} KB"


def _build_items() -> list[Any]:
    """Create 38 gallery cards: 6 scenery photos repeated 6 times, 1 missing file, and 1 blank slot."""
    items: list[Any] = []
    for batch in range(1, 7):
        for idx, photo_path in enumerate(PHOTO_FILES):
            if batch == 1 and idx == 2:
                # Demonstrate an empty label keeping the thumbnail top-aligned
                items.append((photo_path, ""))
            else:
                items.append((photo_path, f"{photo_path.stem} #{batch}"))

    items.append(IMAGES_DIR / "missing_photo.jpg")
    items.append(None)
    return items


def _sort_key_for_item(item: Any) -> tuple[int, str]:
    """Sort photo cards by their label or filename while keeping blank tiles at the end."""
    path, explicit_label = parse_image_cell(item)
    if path is None:
        return (1, "")
    name = explicit_label if explicit_label else Path(path).name
    return (0, name.lower())


def main() -> None:
    """Launch the interactive CTkGallery demo window."""
    # --- 1. Window & State ---
    # Set up the main window, starting dimensions, and shared runtime state.
    app = ctk.CTk()
    app.title("CTkGallery - Basic Demo")
    app.geometry("1160x680")
    app.minsize(720, 460)

    original_items = _build_items()
    preview_refs: dict[str, ctk.CTkImage | None] = {"current": None}
    status_var = ctk.StringVar(value=f"Cards: {len(original_items)} | Checked: 0 — resize window to see reflow.")

    # --- 2. Callbacks & Helpers ---
    # All functions triggered by top bar controls, card actions, and window close.
    def _refresh_status(note: str = "") -> None:
        """Update the bottom status bar with card and checked counts."""
        total = len(gallery.get())
        checked = len(gallery.get_checked_items())
        prefix = f"{note} — " if note else ""
        status_var.set(f"{prefix}Cards: {total} | Checked: {checked}")

    def _on_check(_item_id: int, _checked: bool) -> None:
        """Refresh the checked count after toggling a card checkbox."""
        _refresh_status()

    def _clear_checks() -> None:
        """Uncheck all card checkboxes and refresh the status bar."""
        gallery.clear_checked_items()
        _refresh_status("Cleared checks")

    def _on_expand(item_id: int) -> None:
        """Open a modal dialog showing the clicked card's photo at a larger size."""
        raw_item = gallery.get_item_by_id(item_id)
        photo_path, _ = parse_image_cell(raw_item)
        path = Path(photo_path) if photo_path is not None else None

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
        ctk.CTkLabel(dialog, text="", image=modal_img).pack(expand=True, padx=16, pady=16)

    def _on_remove(item_id: int) -> None:
        """Delete the clicked card using its permanent item ID."""
        display_idx = gallery.get_display_item(item_id)
        gallery.delete_items(display_idx)
        _refresh_status(f"Removed item_id={item_id}")

    def _on_double_click(item_id: int) -> None:
        """Report the permanent item ID when a card is double-clicked."""
        _refresh_status(f"Double-clicked item_id={item_id} ({gallery.get_item_by_id(item_id)})")

    def _toggle_mode(value: str) -> None:
        """Switch between Dark and Light appearance modes."""
        ctk.set_appearance_mode(value)

    def _clear_preview(message: str, caption: str = "") -> None:
        """Detach the current preview image before releasing its reference."""
        preview_image_label.configure(image=None)
        # CTkLabel._update_image() ignores None, so clear the inner tk.Label directly
        preview_image_label._label.configure(image="")
        preview_refs["current"] = None
        preview_image_label.configure(text=message)
        preview_caption.configure(text=caption)

    def _update_preview(selected_items: list[int]) -> None:
        """Display the first selected card's photo in the fixed side panel."""
        if not selected_items:
            _clear_preview("Select a card")
            return

        photo_path, _ = parse_image_cell(gallery.get_item(selected_items[0]))
        if photo_path is None:
            _clear_preview("Blank card")
            return

        path = Path(photo_path)
        if not path.is_file():
            _clear_preview("File missing", caption=path.name)
            return

        with Image.open(path) as img:
            prepared = ImageOps.exif_transpose(img).copy()
            prepared.thumbnail((252, 252), Image.Resampling.LANCZOS)
            size = prepared.size
        ctk_img = ctk.CTkImage(light_image=prepared, dark_image=prepared, size=size)
        preview_image_label.configure(image=ctk_img, text="")
        preview_refs["current"] = ctk_img
        preview_caption.configure(text=f"{path.name} ({_format_file_size(path)})")

    def _on_label_mode_changed(choice: str) -> None:
        """Switch displayed labels via formatter without reloading cached thumbnails."""
        if choice == "File Name":
            gallery.set_formatter(None)
        elif choice == "File Size":
            gallery.set_formatter(_format_file_size)
        else:
            gallery.set_formatter(lambda _p: "")

    def _on_sort_mode_changed(choice: str) -> None:
        """Demonstrate host-side sorting by ordering items and passing them back to CTkGallery."""
        current = gallery.get()
        if choice == "Default":
            gallery.configure(items=original_items)
            _clear_preview("Select a card")
            _refresh_status("Restored default order")
            return
        reverse = choice == "Z-A"
        sorted_items = sorted(current, key=_sort_key_for_item, reverse=reverse)
        gallery.configure(items=sorted_items)
        _clear_preview("Select a card")
        _refresh_status(f"Sorted {choice}")

    def _on_closing() -> None:
        """Stop the event loop immediately and destroy window resources."""
        app.quit()
        app.destroy()

    # --- 3. Top Bar (Label, Sort, Clear Checks & Theme Toggle) ---
    # Every control in the top menu bar, listed in exact left-to-right display order.
    top_bar = ctk.CTkFrame(app, fg_color="transparent")
    top_bar.pack(fill="x", padx=16, pady=(14, 8))

    ctk.CTkLabel(top_bar, text="Label:").pack(side="left", padx=(0, 6))
    label_mode = ctk.CTkSegmentedButton(
        top_bar,
        values=["File Name", "File Size", "Hide Label"],
        command=_on_label_mode_changed,
    )
    label_mode.set("File Name")
    label_mode.pack(side="left")

    ctk.CTkLabel(top_bar, text="Sort:").pack(side="left", padx=(14, 6))
    sort_mode = ctk.CTkSegmentedButton(
        top_bar,
        values=["Default", "A-Z", "Z-A"],
        command=_on_sort_mode_changed,
    )
    sort_mode.set("Default")
    sort_mode.pack(side="left")

    ctk.CTkButton(top_bar, text="Clear Checks", width=110, command=_clear_checks).pack(side="left", padx=(14, 0))

    mode_switch = ctk.CTkSegmentedButton(top_bar, values=["Dark", "Light"], command=_toggle_mode)
    mode_switch.set("Dark")
    mode_switch.pack(side="right")

    # --- 4. Main Content Area (Gallery & Side Preview Panel) ---
    # Auto-reflowing gallery takes remaining width; preview panel stays fixed at 280 px.
    content = ctk.CTkFrame(app, fg_color="transparent")
    content.pack(fill="both", expand=True, padx=16, pady=6)
    content.grid_columnconfigure(0, weight=1)
    content.grid_columnconfigure(1, weight=0, minsize=280)
    content.grid_rowconfigure(0, weight=1)

    gallery = CTkGallery(
        content,
        items=original_items,
        selection_mode="multiple",
        checkboxes=True,
        expand_button=True,
        remove_button=True,
        card_hover_color=("gray82", "gray24"),
        command=_update_preview,
        on_check=_on_check,
        on_expand=_on_expand,
        on_remove=_on_remove,
        on_double_click=_on_double_click,
    )
    gallery.grid(row=0, column=0, sticky="nsew")

    preview_frame = ctk.CTkFrame(content, width=280, height=320)
    preview_frame.grid(row=0, column=1, sticky="n", padx=(12, 0))
    preview_frame.pack_propagate(False)

    ctk.CTkLabel(preview_frame, text="Preview", font=ctk.CTkFont(size=15, weight="bold")).pack(
        anchor="w", padx=14, pady=(14, 6)
    )
    preview_image_label = ctk.CTkLabel(preview_frame, text="Select a card")
    preview_image_label.pack(fill="both", expand=True, padx=14, pady=6)
    preview_caption = ctk.CTkLabel(preview_frame, text="", wraplength=240)
    preview_caption.pack(padx=14, pady=(0, 14))

    # --- 5. Bottom Status Bar ---
    # Single-line readout at the bottom showing card count, checked count, and action hints.
    status_bar = ctk.CTkLabel(app, textvariable=status_var, anchor="w")
    status_bar.pack(fill="x", padx=16, pady=(4, 12))

    # --- 6. Initial State & Event Loop ---
    app.protocol("WM_DELETE_WINDOW", _on_closing)
    app.mainloop()


if __name__ == "__main__":
    main()
