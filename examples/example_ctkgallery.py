"""Quick-start example for CTkGallery image card grids.

Displays sample photos in an auto-reflowing gallery with corner controls
and prints callback events to the console.

Author: Rafalus
Repository: https://github.com/RafalusWorks/ctkforge
"""

from pathlib import Path

import customtkinter as ctk

from ctkforge import CTkGallery

app = ctk.CTk()
app.title("CTkGallery - Quick Start")
app.geometry("760x480")

photos = sorted((Path(__file__).resolve().parent / "images").glob("scenery_*.jpg")) * 4

gallery = CTkGallery(
    app,
    items=photos,
    selection_mode="multiple",
    checkboxes=True,
    expand_button=True,
    remove_button=True,
    card_hover_color=("gray82", "gray24"),
    on_check=lambda item_id, checked: print(f"Checked item_id={item_id}: {checked}"),
    on_expand=lambda item_id: print(f"Expand item_id={item_id}"),
    on_remove=lambda item_id: print(f"Remove item_id={item_id}"),
)
gallery.pack(fill="both", expand=True, padx=16, pady=16)


def on_closing() -> None:
    """Stop the event loop immediately and destroy window resources."""
    app.quit()
    app.destroy()


app.protocol("WM_DELETE_WINDOW", on_closing)
app.mainloop()
