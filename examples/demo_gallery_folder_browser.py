"""Extended CTkGallery demo that loads all JPEG and PNG photos from a chosen folder.

Demonstrates:
  - Picking a local folder with a native dialog and optionally scanning subfolders.
  - Auto-reflowing Windows Explorer-style grid spacing when resizing the window.
  - Dynamic label switching with set_formatter() without reloading cached thumbnails.
  - Host-side sorting (Default / A-Z / Z-A) passed back into configure(items=...).
  - Checkboxes, modal expand preview, card removal, double-click callback, and Light/Dark mode toggle.

Author: Rafalus
Repository: https://github.com/RafalusWorks/ctkforge
"""

from pathlib import Path
from tkinter import filedialog
from typing import Any, Final

import customtkinter as ctk
from PIL import Image, ImageOps

from ctkforge import CTkGallery, unscale
from ctkforge.thumbnail_cache import parse_image_cell

SUPPORTED_EXTENSIONS: Final[frozenset[str]] = frozenset({".jpg", ".jpeg", ".png"})

ctk.set_appearance_mode("Dark")
ctk.set_default_color_theme("blue")


def _format_file_size(path_value: Any) -> str:
    """Return a compact file size string in kilobytes, or 'Missing' if unavailable."""
    path = Path(path_value)
    if not path.is_file():
        return "Missing"
    return f"{path.stat().st_size / 1024:.1f} KB"


def _scan_photos(folder: Path, *, include_subfolders: bool) -> list[Path]:
    """Return sorted JPEG and PNG files inside folder, optionally recursing into subfolders."""
    iterator = folder.rglob("*") if include_subfolders else folder.iterdir()
    found: list[Path] = []
    for entry in iterator:
        if entry.is_file() and entry.suffix.lower() in SUPPORTED_EXTENSIONS:
            found.append(entry)
    found.sort(key=lambda p: str(p).lower())
    return found


def _sort_key_for_item(item: Any) -> tuple[int, str]:
    """Sort photo cards by their label or filename while keeping blank tiles at the end."""
    path, explicit_label = parse_image_cell(item)
    if path is None:
        return (1, "")
    name = explicit_label if explicit_label else Path(path).name
    return (0, name.lower())


def main() -> None:
    """Launch the interactive folder-browser CTkGallery demo window."""
    # --- 1. Window & State ---
    # Set up the main window, starting dimensions, and shared runtime state.
    app = ctk.CTk()
    app.title("CTkGallery - Folder Browser Demo")
    app.geometry("1160x700")
    app.minsize(720, 480)

    state: dict[str, Any] = {
        "folder": None,
        "original_items": [],
        "preview_image": None,
    }
    include_subfolders_var = ctk.BooleanVar(value=False)
    folder_label_var = ctk.StringVar(value="No folder selected")
    status_var = ctk.StringVar(value="Choose a folder to load photos")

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
        """Open a modal lightbox dialog with left/right arrows to step through gallery photos."""
        items = gallery.get()
        if not items:
            return

        current = {"index": gallery.get_display_item(item_id), "image": None}

        dialog = ctk.CTkToplevel(app)
        dialog.geometry("820x500")
        dialog.minsize(520, 340)
        dialog.transient(app)
        dialog.grab_set()

        dialog.grid_rowconfigure(0, weight=1)
        dialog.grid_rowconfigure(1, weight=0)
        dialog.grid_columnconfigure(0, weight=0)
        dialog.grid_columnconfigure(1, weight=1)
        dialog.grid_columnconfigure(2, weight=0)

        prev_btn = ctk.CTkButton(dialog, text="◀", width=30, height=92, font=ctk.CTkFont(size=18))
        prev_btn.grid(row=0, column=0, padx=(8, 4), pady=(8, 4))

        img_label = ctk.CTkLabel(dialog, text="")
        img_label.grid(row=0, column=1, sticky="nsew", padx=2, pady=(8, 4))

        next_btn = ctk.CTkButton(dialog, text="▶", width=30, height=92, font=ctk.CTkFont(size=18))
        next_btn.grid(row=0, column=2, padx=(4, 8), pady=(8, 4))

        caption_label = ctk.CTkLabel(dialog, text="")
        caption_label.grid(row=1, column=0, columnspan=3, pady=(2, 8))

        def _clear_modal_image(message: str) -> None:
            """Detach the current lightbox image before releasing its reference."""
            img_label.configure(image=None)
            img_label._label.configure(image="")
            current["image"] = None
            img_label.configure(text=message)

        def _show_at(index: int) -> None:
            """Render the photo at index and update arrow button states and caption."""
            current["index"] = max(0, min(len(items) - 1, index))
            idx = current["index"]
            photo_path, _ = parse_image_cell(items[idx])
            path = Path(photo_path) if photo_path is not None else None

            prev_btn.configure(state="normal" if idx > 0 else "disabled")
            next_btn.configure(state="normal" if idx < len(items) - 1 else "disabled")

            if path is None:
                dialog.title(f"Blank card ({idx + 1} / {len(items)})")
                _clear_modal_image("Blank card")
                caption_label.configure(text=f"{idx + 1} / {len(items)}")
                return

            dialog.title(f"{path.name} ({idx + 1} / {len(items)})")
            if not path.is_file():
                _clear_modal_image(f"File missing: {path.name}")
                caption_label.configure(text=f"{path.name}  —  {idx + 1} / {len(items)}")
                return

            dialog.update_idletasks()
            raw_w = dialog.winfo_width()
            raw_h = dialog.winfo_height()
            max_w = max(320, int(unscale(dialog, raw_w)) - 92) if raw_w > 1 else 728
            max_h = max(240, int(unscale(dialog, raw_h)) - 48) if raw_h > 1 else 452

            with Image.open(path) as img:
                prepared = ImageOps.exif_transpose(img).copy()
                prepared.thumbnail((max_w, max_h), Image.Resampling.LANCZOS)
                size = prepared.size
            modal_img = ctk.CTkImage(light_image=prepared, dark_image=prepared, size=size)
            img_label.configure(image=modal_img, text="")
            current["image"] = modal_img
            caption_label.configure(text=f"{path.name} ({_format_file_size(path)})  —  {idx + 1} / {len(items)}")

        def _step(delta: int) -> None:
            """Move to the previous or next photo in the gallery."""
            new_idx = current["index"] + delta
            if 0 <= new_idx < len(items):
                _show_at(new_idx)

        prev_btn.configure(command=lambda: _step(-1))
        next_btn.configure(command=lambda: _step(1))
        dialog.bind("<Left>", lambda _e: _step(-1))
        dialog.bind("<Right>", lambda _e: _step(1))
        dialog.bind("<Escape>", lambda _e: dialog.destroy())

        _show_at(current["index"])
        dialog.focus_set()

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
        state["preview_image"] = None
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
        state["preview_image"] = ctk_img
        preview_caption.configure(text=f"{path.name} ({_format_file_size(path)})")

    def _load_folder(folder: Path) -> None:
        """Scan folder for JPEG and PNG photos and display them in the gallery."""
        include_sub = bool(include_subfolders_var.get())
        try:
            photos = _scan_photos(folder, include_subfolders=include_sub)
        except OSError as error:
            status_var.set(f"Could not read folder: {error}")
            return

        state["folder"] = folder
        state["original_items"] = list(photos)
        folder_label_var.set(str(folder))
        _clear_preview("Select a card")

        choice = sort_mode.get()
        if choice == "Default":
            items_to_show = list(photos)
        else:
            items_to_show = sorted(photos, key=_sort_key_for_item, reverse=(choice == "Z-A"))

        gallery.configure(items=items_to_show)
        if not photos:
            scope = "folder and subfolders" if include_sub else "folder"
            status_var.set(f"No JPEG or PNG photos found in {scope} — Cards: 0 | Checked: 0")
        else:
            _refresh_status(f"Loaded {len(photos)} photo(s)")

    def _select_folder_dialog() -> None:
        """Prompt the user to pick a folder and enable the Load Images button."""
        initial = str(state["folder"]) if state["folder"] is not None else ""
        chosen = filedialog.askdirectory(parent=app, title="Select Photo Folder", initialdir=initial or None)
        if not chosen:
            return
        state["folder"] = Path(chosen)
        folder_label_var.set(chosen)
        load_btn.configure(state="normal")
        status_var.set("Folder selected — click 'Load Images' to scan photos.")

    def _on_load_clicked() -> None:
        """Scan the selected folder using the current Include Subfolders setting."""
        if state["folder"] is not None:
            _load_folder(state["folder"])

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
        if not current:
            return
        if choice == "Default":
            gallery.configure(items=state["original_items"])
            _clear_preview("Select a card")
            _refresh_status("Restored default order")
            return
        sorted_items = sorted(current, key=_sort_key_for_item, reverse=(choice == "Z-A"))
        gallery.configure(items=sorted_items)
        _clear_preview("Select a card")
        _refresh_status(f"Sorted {choice}")

    def on_closing() -> None:
        """Stop the event loop immediately and destroy window resources."""
        app.quit()
        app.destroy()

    # --- 3. Top Bar (Folder Picker & Gallery Controls) ---
    # Both top control rows, with every button and toggle listed in left-to-right screen order.
    folder_bar = ctk.CTkFrame(app, fg_color="transparent")
    folder_bar.pack(fill="x", padx=16, pady=(14, 4))

    open_btn = ctk.CTkButton(folder_bar, text="Select Folder...", width=130, command=_select_folder_dialog)
    open_btn.pack(side="left")

    subfolder_check = ctk.CTkCheckBox(
        folder_bar,
        text="Include Subfolders",
        variable=include_subfolders_var,
    )
    subfolder_check.pack(side="left", padx=(14, 12))

    load_btn = ctk.CTkButton(
        folder_bar,
        text="Load Images",
        width=115,
        state="disabled",
        command=_on_load_clicked,
    )
    load_btn.pack(side="left", padx=(0, 14))

    ctk.CTkLabel(
        folder_bar,
        textvariable=folder_label_var,
        anchor="w",
        text_color=("gray35", "gray70"),
    ).pack(side="left", fill="x", expand=True)

    controls_bar = ctk.CTkFrame(app, fg_color="transparent")
    controls_bar.pack(fill="x", padx=16, pady=(4, 8))

    ctk.CTkLabel(controls_bar, text="Label:").pack(side="left", padx=(0, 6))
    label_mode = ctk.CTkSegmentedButton(
        controls_bar,
        values=["File Name", "File Size", "Hide Label"],
        command=_on_label_mode_changed,
    )
    label_mode.set("File Name")
    label_mode.pack(side="left")

    ctk.CTkLabel(controls_bar, text="Sort:").pack(side="left", padx=(14, 6))
    sort_mode = ctk.CTkSegmentedButton(
        controls_bar,
        values=["Default", "A-Z", "Z-A"],
        command=_on_sort_mode_changed,
    )
    sort_mode.set("Default")
    sort_mode.pack(side="left")

    ctk.CTkButton(controls_bar, text="Clear Checks", width=110, command=_clear_checks).pack(side="left", padx=(14, 0))

    mode_switch = ctk.CTkSegmentedButton(controls_bar, values=["Dark", "Light"], command=_toggle_mode)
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
        items=[],
        selection_mode="extended",
        checkboxes=True,
        expand_button=True,
        remove_button=True,
        image_cache_size=1024,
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
    # Single-line readout at the bottom showing folder scan and selection feedback.
    status_bar = ctk.CTkLabel(app, textvariable=status_var, anchor="w")
    status_bar.pack(fill="x", padx=16, pady=(4, 12))

    # --- 6. Initial State & Event Loop ---
    app.protocol("WM_DELETE_WINDOW", on_closing)
    app.mainloop()


if __name__ == "__main__":
    main()
