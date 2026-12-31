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
   - [Filtering & Sorting](#filtering--sorting)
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
    data: Any | None = None,
    headers: Sequence[str] | None = None,
    image_column: int | str | None = None,
    label_column: int | str | None = None,
    filter: Callable[[Any], bool] | None = None,
    checked_only: bool = False,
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
| `items` | `Sequence[Any] \| None` | `None` | Flat sequence of card entries (or 2D rows when `image_column` / `headers` is set). Cannot be passed together with `data=` (raises `ValueError`). Calling `configure(items=...)` resets the backing store in place (including when shared) and clears ticks, filter, sort, selection, and scroll position. |
| `data` | `Any \| None` | `None` | Optional shared data from a `CTkTable` via `table.cget("data")` so both views stay live-synced. Cannot be passed together with `items=` (raises `ValueError`). See [Sharing Live Data with CTkTable](gallery_user_guide.md#8-sharing-live-data-with-ctktable). |
| `headers` | `Sequence[str] \| None` | `None` | Optional column names for 2D rows (inherited automatically from the connected `CTkTable` when omitted). |
| `image_column` | `int \| str \| None` | `None` | Column index or header name holding photo paths in 2D mode. When connected to a `CTkTable` or multi-column gallery and left `None`, defaults to `0`. |
| `label_column` | `int \| str \| None` | `None` | Column index or header name supplying card labels in 2D mode. With `formatter` set too, that column's value is passed to `formatter`. |
| `filter` | `Callable[[Any], bool] \| None` | `None` | Live item filter function. Hides cards where `filter(record)` returns `False` without losing ticks or sort state. |
| `checked_only` | `bool` | `False` | When `True`, shows only checked cards (combines with `filter`). |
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
| `on_select` | `Callable[[list[int]], None] \| None` | `None` | Fired when selection changes — via mouse click, keyboard navigation, `Escape`, `delete_items()`, or `select_item()`/`deselect_item()`/`select_all()`/`clear_selection(notify=True)`. Receives a sorted list of selected **display positions** (never `item_id`). |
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
| `formatter` | `Callable[[Any], Any] \| None` | `None` | Label formatter returning the text to show (does not reload cached thumbnails when changed). In 1D mode, receives the extracted image path (`str \| Path`). In 2D mode, receives the `label_column` value when `label_column` is also set, or the full row record when `label_column` is omitted. |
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

- **`visible_count -> int`** / **`total_count -> int`**  
  Read-only properties reporting visible cards (after filtering) and total stored cards (including hidden ones).
- **`get(index: int | None = None) -> Any`**  
  Returns the visible item at display position `index`, or a shallow copy of visible items in display order when `index` is `None`.
- **`get_all() -> list[Any]`**  
  Returns a copy of **all** stored items (including hidden ones) in baseline storage order.
- **`get_item(index: int) -> Any`**  
  Returns the raw item value at display position `index`. Raises `IndexError` if out of range.
- **`get_displayed_label(index: int) -> str`**  
  Returns the label string currently displayed beneath the card at `index` (applying `label_column`, `formatter`, explicit tuple label, or filename fallback).
- **`get_item_id(display_item: int | Sequence[int]) -> int | list[int]`**  
  Translates one display position (or a `list`, `tuple`, or `set` of positions) into internal `item_id` values (valid until deleted or replaced via `configure(items=...)`).
- **`get_item_index(item_id: int | Sequence[int]) -> int | None | list[int | None]`**  
  Translates internal `item_id`(s) into current visible display positions. Returns `None` for items hidden by an active filter, and raises `IndexError` only for deleted or invalid IDs.
- **`get_item_by_id(item_id: int) -> Any`**  
  Returns the stored item associated with `item_id` even when hidden by a filter. Raises `IndexError` if deleted or invalid.
- **`insert_item(index: int | None = None, item: Any = None) -> int | None`**  
  Inserts `item` at display position `index` (or appends when `index` is `None`). Returns the new visible display position, or `None` if an active filter immediately hides it.
- **`update_item(index: int, item: Any) -> None`**  
  Replaces the item at display position `index` while preserving its internal `item_id`. If the resulting image cell is blank (`None` / `""`), any active checkmark for that item is cleared.
- **`delete_items(item_indexes: list[int] | set[int] | int) -> None`**  
  Deletes one or more visible items permanently (clearing sort/filter never restores them), updates selection and hover state cleanly, clamps vertical scroll, redraws, and invokes `on_select`.

### Filtering & Sorting

- **`set_filter(predicate: Callable[[Any], bool] | None) -> None`** / **`clear_filter() -> None`** / **`get_filter()`**  
  Sets, clears (including `checked_only`), or inspects the live item filter. Hidden cards lose selection immediately while keeping their checkmarks.
- **`set_checked_only(enabled: bool) -> None`** / **`get_checked_only() -> bool`**  
  Shows only checked cards (combines with `filter`).
- **`sort_by(key: int | str | Callable[[Any], Any] | None = None, ascending: bool = True) -> None`**  
  Sorts cards without replacing items or losing checkmarks. With `key=None`: sorts 1D photos by displayed label or filename (keeping blank tiles at the end in both directions), or sorts 2D rows by `label_column` if set and otherwise `image_column` (default `0`). Raises `IndexError` if a header name string is not found.
- **`clear_sort() -> None`** / **`commit_sort() -> None`** / **`get_sort_state() -> tuple[int | Callable[[Any], Any] | None, bool]`**  
  Clears sorting (keeping any active filter), commits sort order across all stored records (including hidden ones), or returns `(sort_target, is_ascending)`.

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
  Returns checked visible display positions in current visual order.
- **`get_checked_ids(visible_only: bool = False) -> list[int]`**  
  Returns checked permanent item IDs (all stored items by default, or only visible ones when `visible_only=True`).
- **`is_item_checked(index: int) -> bool`**  
  Returns whether the visible card at display position `index` is checked.
- **`set_item_checked(index: int, checked: bool, notify: bool = False, redraw: bool = True) -> None`**  
  Sets the checkbox state for the visible card at `index`. Checking a blank (`None` / `""`) card is ignored. Fires `on_check(item_id, checked)` when `notify=True`.
- **`clear_checked_items(visible_only: bool = False, redraw: bool = True) -> None`**  
  Unchecks all cards (visible and hidden) by default. Pass `visible_only=True` to keep ticks on hidden cards.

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
