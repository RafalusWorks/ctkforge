# CustomTkinter Thumbnail Gallery & Image Grid (CTkGallery)

A fast, auto-reflowing virtualized image card-grid widget for CustomTkinter with Explorer-style flexible gap spacing, thumbnail caching, and optional corner controls.

> For practical recipes and usage walkthroughs, see the [CTkGallery User Guide](gallery_user_guide.md).

<img width="1280" height="720" alt="CustomTkinter thumbnail gallery and image grid (CTkGallery) demo showing auto-reflow, thumbnail caching, and corner controls" src="https://github.com/user-attachments/assets/d04b427d-30a8-4769-a743-243d03b4cde9" />

---

## Table of Contents
1. [Quickstart](#1-quickstart)
2. [Arguments](#2-arguments)
   - [Constructor Signature](#constructor-signature)
   - [Widget Frame & Layout](#widget-frame--layout)
   - [Dataset & Card Layout](#dataset--card-layout)
   - [Selection & Interaction](#selection--interaction)
   - [Top-Strip Controls, Formatting & Cache](#top-strip-controls-formatting--cache)
3. [Methods](#3-methods)
   - [Configuration & Inspection](#configuration--inspection)
   - [Data & Item Identity](#data--item-identity)
   - [Selection & Navigation](#selection--navigation)
   - [Checkboxes](#checkboxes)
   - [Formatting & Image Cache](#formatting--image-cache)
   - [Event Binding](#event-binding)
4. [Keyboard & Mouse Controls](#4-keyboard--mouse-controls)

---

## 1. Quickstart

```python
from pathlib import Path
import customtkinter as ctk

from ctkforge import CTkGallery

app = ctk.CTk()
app.geometry("760x480")

photos = sorted(Path("examples/images").glob("scenery_*.jpg"))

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

app.mainloop()
```

---

## 2. Arguments

### Constructor Signature

```python
CTkGallery(
    master: Any,
    # Widget Frame & Layout
    width: int = 600,
    height: int = 400,
    corner_radius: int | None = None,
    border_width: int | None = None,
    border_spacing: int = 5,
    fg_color: str | tuple[str, str] | None = None,
    border_color: str | tuple[str, str] | None = None,
    # Dataset & Card Layout
    items: Sequence[Any] | None = None,
    card_width: int = 180,
    card_height: int = 170,
    card_gap: int = 15,
    card_color: str | tuple[str, str] | None = None,
    card_border_color: str | tuple[str, str] | None = None,
    card_hover_color: str | tuple[str, str] | None = None,
    text_color: str | tuple[str, str] | None = None,
    font: tuple[str, int] | ctk.CTkFont | str | None = None,
    label_alignment: Literal["left", "center", "right"] = "center",
    # Selection & Interaction
    selection_mode: Literal["single", "multiple", "none"] = "single",
    selected_color: str | tuple[str, str] | None = None,
    selected_text_color: str | tuple[str, str] | None = None,
    on_select: Callable[[list[int]], None] | None = None,
    on_double_click: Callable[[int], None] | None = None,
    # Top-Strip Controls, Formatting & Cache
    checkboxes: bool = False,
    expand_button: bool = False,
    remove_button: bool = False,
    on_check: Callable[[int, bool], None] | None = None,
    on_expand: Callable[[int], None] | None = None,
    on_remove: Callable[[int], None] | None = None,
    formatter: Callable[[Any], Any] | None = None,
    image_cache_size: int = 256,
    **kwargs: Any,
)
```

### Widget Frame & Layout

| Argument | Type | Default | Description |
| :--- | :--- | :--- | :--- |
| `master` | `Any` | *Required* | Parent CustomTkinter or Tkinter container. |
| `width` | `int` | `600` | Initial widget width in unscaled pixels. |
| `height` | `int` | `400` | Initial widget height in unscaled pixels. |
| `corner_radius` | `int \| None` | Theme default | Outer `CTkFrame` corner radius. |
| `border_width` | `int \| None` | Theme default | Outer `CTkFrame` border thickness. |
| `border_spacing` | `int` | `5` | Padding between the outer border and the inner canvas/scrollbar viewport (clamped `>= 0`). |
| `fg_color` | `str \| tuple[str, str] \| None` | Theme default | Outer frame and canvas background color. Falls back to theme `CTkFrame.fg_color` when `"transparent"`. |
| `border_color` | `str \| tuple[str, str] \| None` | Theme default | Outer frame border color and fallback default for `card_border_color`. |

### Dataset & Card Layout

| Argument | Type | Default | Description |
| :--- | :--- | :--- | :--- |
| `items` | `Sequence[Any] \| None` | `None` | Flat sequence of card entries. Each entry accepts a `Path`/`str`, a `(path, label)` 2-tuple (`""` hides the label without shifting the thumbnail), or `None`/`""` for a blank tile. Replacing via `configure(items=...)` regenerates item IDs, clears selection/checks/hover, and resets vertical scroll to the top. |
| `card_width` | `int` | `180` | Fixed card width in unscaled pixels (clamped `>= 60`). Changing it clears the thumbnail cache. |
| `card_height` | `int` | `170` | Fixed card height in unscaled pixels (clamped `>= 60`). Changing it clears the thumbnail cache. |
| `card_gap` | `int` | `15` | Fixed left margin, top/bottom outer margins, vertical gap between rows, and **minimum** horizontal gap/trailing right margin in unscaled pixels (clamped `>= 0`). Leftover horizontal width stretches inter-column gaps and the trailing right margin equally until another column fits. |
| `card_color` | `str \| tuple[str, str] \| None` | Theme `top_fg_color` | Fill color for unselected, unhovered cards. |
| `card_border_color` | `str \| tuple[str, str] \| None` | `border_color` | 1 px square border color around each card and stroke color for corner icons when unselected. |
| `card_hover_color` | `str \| tuple[str, str] \| None` | `None` | Opt-in background fill color for the card under the mouse pointer. Disabled when `None`. |
| `text_color` | `str \| tuple[str, str] \| None` | Theme `CTkLabel.text_color` | Card label text color when unselected. |
| `font` | `tuple[str, int] \| ctk.CTkFont \| str \| None` | `ctk.CTkFont()` | Label font descriptor or shortcut string (`"bold"`, `"italic"`, `"bold italic"`, `"bold_italic"`). Changing it clears the thumbnail cache because label line height changes. |
| `label_alignment` | `"left" \| "center" \| "right"` | `"center"` | Horizontal alignment of the single label line beneath the thumbnail. Raises `ValueError` for other strings. |

### Selection & Interaction

| Argument | Type | Default | Description |
| :--- | :--- | :--- | :--- |
| `selection_mode` | `"single" \| "multiple" \| "none"` | `"single"` | `"single"` allows one selected card; `"multiple"` adds `Ctrl+Click`, `Shift+Click`, `Shift+Arrows`, and `Ctrl+A`; `"none"` disables selection (corner controls remain active). Raises `ValueError` for other strings. |
| `selected_color` | `str \| tuple[str, str] \| None` | Theme `CTkButton.fg_color` | Fill and border color applied to selected cards and checked boxes. |
| `selected_text_color` | `str \| tuple[str, str] \| None` | Theme `CTkButton.text_color` | Label text, focus ring, checkmark, and action icon color on selected cards. |
| `on_select` | `Callable[[list[int]], None] \| None` | `None` | Fired when selection changes — via mouse click, keyboard navigation, `Escape`, `delete_items()`, or `select_item()`/`clear_selection(notify=True)`. Receives a sorted list of selected **display positions** (never `item_id`). |
| `on_double_click` | `Callable[[int], None] \| None` | `None` | Fired when double-clicking a card (including blank tiles) outside its top-strip controls. Receives the internal `item_id` (valid until deleted or replaced via `configure(items=...)`). Does not fire on `Enter`. |

### Top-Strip Controls, Formatting & Cache

| Argument | Type | Default | Description |
| :--- | :--- | :--- | :--- |
| `checkboxes` | `bool` | `False` | Shows an upper-left checkbox on every non-blank card. |
| `expand_button` | `bool` | `False` | Shows an upper-right expand icon (`⤢`) on every non-blank card. Slides to the far-right corner when `remove_button` is `False`. Display + callback only (no built-in viewer). |
| `remove_button` | `bool` | `False` | Shows an upper-right remove icon (`×`) on every non-blank card. Display + callback only (clicking it only fires `on_remove(item_id)` without auto-deleting). |
| `on_check` | `Callable[[int, bool], None] \| None` | `None` | Fired when toggling a card checkbox. Signature: `(item_id: int, checked: bool) -> None`. |
| `on_expand` | `Callable[[int], None] \| None` | `None` | Fired when clicking the expand icon. Signature: `(item_id: int) -> None`. |
| `on_remove` | `Callable[[int], None] \| None` | `None` | Fired when clicking the remove icon. Signature: `(item_id: int) -> None`. |
| `formatter` | `Callable[[Any], Any] \| None` | `None` | Function receiving the extracted image path (`str \| Path`) and returning the label string to show. Does not reload cached thumbnails when changed. |
| `image_cache_size` | `int` | `256` | Maximum number of scaled `PhotoImage` thumbnails kept in memory (minimum `1`). Thumbnails load automatically in the background (see [Smooth Background Loading](gallery_user_guide.md#smooth-background-loading)); if you scroll back past older cards, they reload smoothly without freezing the window. |

> **When top controls reload thumbnails:** Turning on the first top control (`checkboxes`, `expand_button`, or `remove_button`) makes room at the top of each card, which shrinks the photo area and reloads thumbnails at the new size. Adding or removing another control while that top strip is already visible keeps the cached thumbnails as-is.

---

## 3. Methods

### Configuration & Inspection

- **`configure(require_redraw: bool = False, **kwargs: Any) -> None`**  
  Updates one or more gallery or `CTkFrame` options and redraws once in a batched pass.
- **`cget(attribute_name: str) -> Any`**  
  Returns the current value of any gallery, style, or `CTkFrame` option. Note: `cget("items")` returns the live mutable internal item list (use `get()` for a shallow copy).

### Data & Item Identity

- **`get(index: int | None = None) -> Any`**  
  Returns the item at display position `index`, or a shallow copy of the full item list when `index` is `None`.
- **`get_item(index: int) -> Any`**  
  Returns the raw item value at display position `index`. Raises `IndexError` if out of range.
- **`get_displayed_label(index: int) -> str`**  
  Returns the label string currently displayed beneath the card at `index` (applying `formatter`, explicit tuple label, or filename fallback), even when no `formatter` is set.
- **`get_item_id(display_item: int | Sequence[int]) -> int | list[int]`**  
  Translates one display position (or a `list`, `tuple`, or `set` of positions) into internal `item_id` values (valid until deleted or replaced via `configure(items=...)`).
- **`get_item_index(item_id: int | Sequence[int]) -> int | list[int]`**  
  Translates one internal `item_id` (or a `list`, `tuple`, or `set` of IDs) into current display positions (`int` indexes, not item values). Raises `IndexError` if an ID is not found.
- **`get_item_by_id(item_id: int) -> Any`**  
  Returns the item value associated with internal `item_id`. Raises `IndexError` if not found.
- **`insert_item(index: int | None = None, item: Any = None) -> int`**  
  Inserts `item` at display position `index` (or appends when `index` is `None` or past the end), shifts selection indexes forward, redraws, and returns the inserted display position.
- **`update_item(index: int, item: Any) -> None`**  
  Replaces the item at display position `index` while preserving its internal `item_id`. If the new value is blank (`None` / `""`), any active checkmark for that item is cleared.
- **`delete_items(item_indexes: list[int] | set[int] | int) -> None`**  
  Deletes one or more items by display position, shifts selection and hover state cleanly, clamps vertical scroll, redraws, and invokes `on_select`.

### Selection & Navigation

- **`get_selected_items() -> list[int]`**  
  Returns selected display positions in ascending order.
- **`select_item(index: int, notify: bool = True) -> None`**  
  Selects the card at display position `index`: replaces selection in `"single"` mode, **adds** to selection in `"multiple"` mode, and no-ops in `"none"` mode. Raises `IndexError` if out of range.
- **`deselect_item(index: int, notify: bool = True) -> None`**  
  Removes `index` from the active selection.
- **`select_all(notify: bool = True) -> None`**  
  Selects all cards when `selection_mode="multiple"`. No-op in other modes.
- **`clear_selection(notify: bool = True) -> None`**  
  Clears all selected cards and the keyboard focus ring.
- **`scroll_to(index: int) -> None`**  
  Scrolls vertically just enough so the card at `index` is fully visible.

### Checkboxes

- **`get_checked_items() -> list[int]`**  
  Returns checked display positions in current visual order.
- **`is_item_checked(index: int) -> bool`**  
  Returns whether the card at display position `index` is checked.
- **`set_item_checked(index: int, checked: bool, notify: bool = False, redraw: bool = True) -> None`**  
  Sets the checkbox state for the card at `index`. Fires `on_check(item_id, checked)` when `notify=True`. Note: does not block marking blank (`None` / `""`) tiles checked in memory even though no checkbox is drawn on them.
- **`clear_checked_items(redraw: bool = True) -> None`**  
  Unchecks every card in the gallery.

### Formatting & Image Cache

- **`get_formatter() -> Callable[[Any], Any] | None`**  
  Returns the currently active label formatter, or `None`.
- **`set_formatter(formatter: Callable[[Any], Any] | None, redraw: bool = True) -> None`**  
  Assigns or clears the label formatter without clearing cached thumbnails.
- **`clear_image_cache(redraw: bool = True) -> None`**  
  Drops all cached thumbnails and broken-image placeholders so files reload from disk on the next redraw.

### Event Binding

- **`bind(sequence: str | None = None, command: Callable[[Any], Any] | None = None, add: Literal["", "+"] | bool | None = True) -> None`**  
  Binds an event sequence to both the outer `CTkFrame` and the internal `tk.Canvas`.

---

## 4. Keyboard & Mouse Controls

| Input | Action |
| :--- | :--- |
| Left click (card body) | Selects the card (`Ctrl+Click` toggles and `Shift+Click` selects a linear range in `multiple` mode). |
| Left click (checkbox / `⤢` / `×`) | Fires `on_check`, `on_expand`, or `on_remove` with internal `item_id` without changing selection. Active even when `selection_mode="none"`. |
| Double-click (card body) | Fires `on_double_click(item_id)`. Ignored on top-strip controls. |
| Mouse wheel | Scrolls vertically through card rows. |
| `Left` / `Right` | Moves focus by 1 card (`Shift` extends selection linearly in `multiple` mode). |
| `Up` / `Down` | Moves focus by 1 row (`cols` cards) (`Shift` extends selection linearly in `multiple` mode). |
| `PageUp` / `PageDown` | Moves focus by one viewport page of rows. |
| `Home` / `End` | Jumps focus to the first or last card. |
| `Ctrl+A` | Selects all cards when `selection_mode="multiple"`. |
| `Escape` | Clears selection and focus ring. |

> `Space` and `Enter` are intentionally unbound in `CTkGallery`.
