# CTkGallery User Guide

Practical guide for building a responsive, auto-reflowing CustomTkinter thumbnail gallery and image grid with `CTkGallery`.

> For exact constructor signatures, default values, and method contracts, see the [CTkGallery API Reference](gallery.md).

---

## Table of Contents
1. [Setup & Auto-Reflowing Grid](#1-setup--auto-reflowing-grid)
2. [Item Shapes, Blank Slots & Missing Files](#2-item-shapes-blank-slots--missing-files)
3. [Card Styling & Opt-In Hover](#3-card-styling--opt-in-hover)
4. [Top-Strip Controls](#4-top-strip-controls)
5. [Dynamic Labels with Formatters](#5-dynamic-labels-with-formatters)
6. [Mutations & Internal Item IDs](#6-mutations--internal-item-ids)
7. [Built-In Sorting & Filtering](#7-built-in-sorting--filtering)
8. [Sharing Live Data with CTkTable](#8-sharing-live-data-with-ctktable)
9. [Selection & Keyboard Navigation](#9-selection--keyboard-navigation)
10. [Common Pitfalls](#10-common-pitfalls)
11. [Complete Working Recipe](#11-complete-working-recipe)

---

## 1. Setup & Auto-Reflowing Grid

`CTkGallery` renders only visible card rows (plus a small overscan buffer) onto a single `tk.Canvas` paired with a vertical `CTkScrollbar`. This avoids creating hundreds of child CustomTkinter widgets when displaying large photo folders.

As the window widens, `CTkGallery` uses Windows Explorer-style spacing:

1. The left margin, top/bottom outer margins, and vertical gap between rows stay fixed at `card_gap` (default `15` px), so column 0 never drifts sideways while resizing.
2. Card dimensions stay fixed at `card_width` × `card_height` (default `180` × `170` px).
3. Any extra horizontal space stretches the gaps between columns and the trailing right margin equally.
4. Once enough width exists for another card plus `card_gap`, the column count increases by one and all gaps snap back to `card_gap`.

```python
from pathlib import Path
import customtkinter as ctk
from ctkforge import CTkGallery

app = ctk.CTk()
app.geometry("760x480")

photos = sorted(Path("examples/images").glob("scenery_*.jpg"))
gallery = CTkGallery(app, items=photos, card_width=180, card_height=170, card_gap=15)
gallery.pack(fill="both", expand=True, padx=16, pady=16)

app.mainloop()
```

Resize the window wider and narrower to observe the gaps stretching smoothly before snapping into the next column count.

### Smooth Background Loading

You do not need any extra options to keep large photo folders responsive:

- **Smooth scrolling right away:** Photos open, rotate, and shrink in the background (up to 4 at a time across the app) instead of freezing the window.
- **On-screen photos first:** Cards you can see load before nearby off-screen rows. If you scroll past a row before its photos start loading, those photos are skipped.
- **Soft placeholder boxes:** Each photo area shows a subtle shaded box (matched to Light or Dark mode) until the real image is ready.
- **Lean memory cache:** Up to `256` ready thumbnails stay in memory by default (`image_cache_size=256`). If you scroll back past older cards, they reload smoothly in the background.
- **Steady redraws & clean shutdown:** Rapid mouse wheel ticks and window resizes are grouped to about 60 redraws per second. Closing the window or calling `destroy()` stops any leftover background loading and redraw timers automatically.

---

## 2. Item Shapes, Blank Slots & Missing Files

`CTkGallery` accepts the same item formats as `CTkTable` image columns:

| Item Value | Rendered Thumbnail | Rendered Label | Controls Active |
| :--- | :--- | :--- | :--- |
| `Path("a.jpg")` or `"a.jpg"` | Scaled `a.jpg` (EXIF auto-rotated) | `"a.jpg"` | Yes |
| `(Path("a.jpg"), "Beach")` | Scaled `a.jpg` | `"Beach"` | Yes |
| `(Path("a.jpg"), "")` | Scaled `a.jpg` (stays top-aligned) | *(hidden)* | Yes |
| `Path("missing.jpg")` or corrupt file | Bundled broken-image placeholder | `"missing.jpg"` | Yes |
| `None` or `""` | *(none)* | *(none)* | No (empty bordered tile, still selectable) |

The single label line reserves its height even when the label is `""`, so thumbnails stay aligned across rows.

---

## 3. Card Styling & Opt-In Hover

Cards draw as crisp square tiles with a 1 px border (`card_border_color`) and a subtle theme fill (`card_color`). Selecting a card fills the entire tile with `selected_color` and switches the label text, focus ring, and corner icons to `selected_text_color` — matching `CTkTable`'s image cells.

Hover tinting is **opt-in** (disabled when `card_hover_color=None`). Pass a single color or a `(light, dark)` pair to enable it:

```python
gallery.configure(
    card_color=("gray92", "gray17"),
    card_border_color=("gray75", "gray28"),
    card_hover_color=("gray82", "gray24"),
    label_alignment="center",
)
```

Moving the pointer over an enabled checkbox, expand (`⤢`), or remove (`×`) icon switches the cursor to `hand2` regardless of whether `card_hover_color` is set.

---

## 4. Top-Strip Controls

The three upper-strip toggles are independent booleans defaulting to `False`:

- `checkboxes=True` draws an upper-left checkbox and fires `on_check(item_id, checked)`.
- `expand_button=True` draws an upper-right expand icon (`⤢`) and fires `on_expand(item_id)`.
- `remove_button=True` draws an upper-right remove icon (`×`) and fires `on_remove(item_id)`.

When `expand_button=True` and `remove_button=False`, `⤢` slides into the far-right corner. Clicking any control hitbox never changes selection and never triggers `on_double_click`, even when `selection_mode="none"`.

Clicking `×` does **not** remove the card automatically. Your app decides whether to confirm, archive, or delete it:

```python
def handle_remove(item_id: int) -> None:
    display_index = gallery.get_item_index(item_id)
    gallery.delete_items(display_index)
```

---

## 5. Dynamic Labels with Formatters

Use `formatter` (or `set_formatter()` at runtime) to switch displayed labels without rebuilding `items` or reloading cached thumbnails:

```python
def show_size(path_value: str | Path) -> str:
    path = Path(path_value)
    return f"{path.stat().st_size / 1024:.1f} KB" if path.is_file() else "Missing"


gallery.set_formatter(show_size)  # Shows file sizes; thumbnails stay cached
gallery.set_formatter(lambda _p: "")  # Hides labels while keeping thumbnails aligned
gallery.set_formatter(None)  # Restores (path, label) or filename fallback
```

> Avoid uncached slow disk I/O inside formatters for huge galleries, because `formatter(path)` runs for visible cards during redraws. Precompute metadata in a dict lookup if you have thousands of files on slow storage.

---

## 6. Mutations & Internal Item IDs

Like `CTkTable`, `CTkGallery` separates visual **display positions** from internal **`item_id`** integers:

- Display positions (`0, 1, 2, ...`) shift whenever earlier cards are inserted or deleted.
- `item_id` stays attached to the same item across `insert_item()`, `update_item()`, and `delete_items()`, **not** across `configure(items=...)`. Replacing the list regenerates all `item_id` values starting from `0` and clears selection, checkmarks, filter, `checked_only`, sort, and vertical scroll position.

Action callbacks (`on_check`, `on_expand`, `on_remove`, `on_double_click`) receive `item_id`. Selection methods (`get_selected_items()`, `select_item()`, `deselect_item()`, `on_select`), checked-list inspection (`get_checked_items()`), and mutation methods (`insert_item()`, `update_item()`, `delete_items()`) work with current display positions.

Translate between them with:

- `gallery.get_item_id(display_index)`
- `gallery.get_item_index(item_id)`
- `gallery.get_item_by_id(item_id)`

---

## 7. Built-In Sorting & Filtering

`CTkGallery` sorts and filters cards directly without replacing `items`, so checkmarks, permanent `item_id`s, and deletions stay intact:

```python
gallery.sort_by()  # Sort A-Z (blank cards stay at the end)
gallery.sort_by(ascending=False)  # Sort Z-A (blank cards still stay at the end)
gallery.clear_sort()  # Restore original order (never brings back deleted cards)

gallery.set_filter(lambda item: item is not None)  # Hide blank slots without losing ticks
gallery.set_checked_only(True)  # Show only checked cards (combines with filter)
gallery.clear_filter()  # Clear both filter and checked-only
```

To share the same records, checkmarks, filter, and sort live with a `CTkTable`, see [Sharing Live Data with CTkTable](#8-sharing-live-data-with-ctktable) below.

---

## 8. Sharing Live Data with CTkTable

You do **not** need any extra helper class to connect a `CTkGallery` and a `CTkTable`. Grab the live data from whichever widget you built first with `.cget("data")` and hand it to the second one.

### Connect a Gallery to an Existing Table (One Line)

If your app already has a `CTkTable`, add a gallery in one line without rewriting any of your existing `table.*` calls:

```python
gallery = CTkGallery(
    app,
    data=table.cget("data"),
    image_column="Photo",
    label_column="Name",
)
```

* If you leave `image_column` out, `CTkGallery` automatically uses column `0`.
* Card labels follow four simple rules:
  * Both `label_column` and `formatter` set: passes that column's value into `formatter(value)`.
  * Only `formatter` set: passes the entire row into `formatter(row)` (useful for calculated text like `f"{row[1]} ({row[2]} KB)"`).
  * Only `label_column` set: shows that column's value as-is.
  * Neither set: shows the image cell's explicit label or file name.
* Calling `gallery.sort_by()` with no key sorts by `label_column` if set, otherwise `image_column`.
* Do not pass both `data=` and `items=` at the same time — that raises `ValueError`.

### Connect a Table to an Existing Gallery (One Line)

If you built the gallery first, connect a table the same way:

```python
table = CTkTable(
    app,
    data=gallery.cget("data"),
    column_types={"Photo": "image"},
    row_height=90,
)
```

Because a table needs columns, the gallery must hold **multi-column rows** with `headers` — not a plain flat list of photo paths:

```python
# Will raise ValueError if connected to CTkTable (only 1 value per card):
gallery = CTkGallery(app, items=[Path("lake.jpg"), Path("coast.jpg")])

# Works cleanly with CTkTable (headers + one row list per card):
gallery = CTkGallery(
    app,
    headers=["Photo", "Name", "Size KB"],
    items=[
        [Path("lake.jpg"), "Lake", 420],
        [Path("coast.jpg"), "Coast", 1850],
    ],
    image_column="Photo",
    label_column="Name",
)
table = CTkTable(app, data=gallery.cget("data"), column_types={"Photo": "image"})
```

When `headers` is omitted on `CTkTable`, it automatically copies the column names from the gallery.

### What Stays in Sync vs. What Stays Separate

* **Stays in sync automatically:**
  * Adding, editing, or deleting records from either widget.
  * Checkmarks (tick a photo in the gallery and the table row ticks right away).
  * Active filter, `checked_only`, and sort order.
  * Calling `configure(items=...)` or `configure(values=...)` replaces the shared records for both views at once.
* **Stays separate on each widget:**
  * Selected highlights and scroll position.
  * Click and check callbacks (`on_check` only fires when the user clicks in the gallery; `on_image_check` only fires when the user clicks in the table).

### Hiding, Swapping, or Destroying One View

* To switch between views quickly, hide one with `table.grid_remove()` (or `pack_forget()`) and show the other — both stay ready in memory.
* If you destroy one view to replace it later, save `saved = gallery.cget("data")` (or `table.cget("data")`) before calling `.destroy()`, then pass `data=saved` to the new widget so your rows, checkmarks, filter, and sort carry over.

For a complete runnable example with Split, Table, and Gallery switching, run:

```powershell
python examples/demo_shared_table_gallery.py
```

---

## 9. Selection & Keyboard Navigation

Set `selection_mode="multiple"` to allow multi-select with `Ctrl+Click`, `Shift+Click`, `Shift+Arrows`, and `Ctrl+A`. Supported navigation keys are:

- `Left`, `Right`, `Up`, `Down`
- `PageUp`, `PageDown`
- `Home`, `End`
- `Ctrl+A` (select all in `multiple` mode)
- `Escape` (clear selection)

`Space` and `Enter` are intentionally left unbound.

---

## 10. Common Pitfalls

1. **Passing display index inside `on_remove`:** `on_remove` passes `item_id`, not display index. Always call `gallery.get_item_index(item_id)` before `gallery.delete_items(...)`.
2. **Expecting `CTkLabel.configure(image=None)` to clear a preview label:** In CustomTkinter, clearing a `CTkLabel` image also requires `label._label.configure(image="")` before releasing your `CTkImage` reference.
3. **Updating the gallery from worker threads:** Tkinter is not thread-safe. Dispatch updates back to the main thread with `app.after(0, lambda: gallery.configure(items=...))`.

---

## 11. Complete Working Recipe

Run the bundled 38-card interactive demo to see Explorer-style reflow, dynamic labels, built-in sorting, checkboxes, modal expand preview, card removal, and Light/Dark switching together:

```powershell
python examples/demo_gallery_basic.py
```

Source: [`examples/demo_gallery_basic.py`](../examples/demo_gallery_basic.py).
