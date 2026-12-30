# CTkTable User Guide

Practical guide for building, styling, sorting, and editing data with the CustomTkinter table widget (`CTkTable`).

> For technical signatures, default values, and parameter types, see the [CTkTable API Reference](table.md).

---

## Table of Contents
1. [Setup & Geometry](#1-setup--geometry)
   - [Determining Columns & Headers](#determining-columns--headers)
   - [Column Widths & Auto-Fitting](#column-widths--auto-fitting)
2. [Visual Styling & Typography](#2-visual-styling--typography)
   - [Row Theming & Zebra Striping](#row-theming--zebra-striping)
   - [Per-Column & Header Alignment](#per-column--header-alignment)
   - [Text Colors & Theme Tuples](#text-colors--theme-tuples)
   - [Fonts & Typography Shortcuts](#fonts--typography-shortcuts)
   - [Header Hover Highlights](#header-hover-highlights)
3. [Selection & Clipboard](#3-selection--clipboard)
   - [Selection Target & Modes](#selection-target--modes)
   - [Reading & Modifying Selection State](#reading--modifying-selection-state)
   - [Clipboard Integration](#clipboard-integration)
4. [Sorting, In-Place Editing & Formatting](#4-sorting-in-place-editing--formatting)
   - [Interactive & Programmatic Sorting](#interactive--programmatic-sorting)
   - [Column Sort Keys](#column-sort-keys)
   - [In-Place Cell Editing](#in-place-cell-editing)
   - [Column Formatters & Visual Presentation](#column-formatters--visual-presentation)
   - [Image Columns](#image-columns)
5. [Runtime Data Operations](#5-runtime-data-operations)
   - [Inserting, Updating & Deleting Records](#inserting-updating--deleting-records)
   - [Managing Column Headers](#managing-column-headers)
   - [Display Rows vs. Internal Row IDs (`row_id`)](#display-rows-vs-internal-row-ids-row_id)
   - [Reading & Exporting Data](#reading--exporting-data)
6. [User Interaction Reference & Complete Recipe](#6-user-interaction-reference--complete-recipe)
   - [Keyboard & Mouse Controls Reference](#keyboard--mouse-controls-reference)
   - [Complete Working Recipe](#complete-working-recipe)

---

## 1. Setup & Geometry

### Determining Columns & Headers

`CTkTable` determines its active column count dynamically without requiring a separate column count parameter:

* **From `headers` (Primary)**: The number of items in `headers` sets the column count. Accepts a sequential list (`["ID", "Name", "Role"]`) or a dictionary for sparse definitions (`{0: "ID", 2: "Role"}`). Unmentioned columns default to `""` (or the optional `"default"` key). Trailing values exceeding the column count remain in the dataset but are hidden from display.
* **From `values` (Fallback)**: When `headers` is omitted or `None`, the length of the first data row (`values[0]`) sets the column count.
* **Empty Table**: If neither `headers` nor `values` is supplied, the table initializes with `0` columns.
* **Column Visibility (`show_columns`)**: Control whether all columns or specific columns are displayed. Accepts a boolean (`show_columns=True` or `False`) or a scoped dictionary with header titles or column indexes (`show_columns={"default": True, "Salary": False, 0: False}`). Hidden columns are not displayed, but their data remains in the table.

```python
import customtkinter as ctk
from ctkforge import CTkTable

app = ctk.CTk()

# 1. Standard list initialization (preferred method):
table1 = CTkTable(app, headers=["ID", "Name", "Role"])

# 2. Sparse dictionary initialization:
table2 = CTkTable(app, headers={"default": "N/A", 0: "ID", 1: "User"})

# 3. Headerless table with visible interactive header cells:
table3 = CTkTable(app, values=[[1, "Alice"], [2, "Bob"]], show_headers=True)

# 4. Column visibility overrides (hide specific columns by title or index):
table4 = CTkTable(
    app,
    headers=["ID", "Name", "Department", "Salary"],
    values=[[101, "Alice", "Engineering", 120000]],
    show_columns={"Salary": False},
)

# Dynamically toggle column visibility in code:
table4.configure(show_columns={"Salary": True, "Department": False})
```

### Column Widths & Auto-Fitting

Column sizing is controlled via the scoped attribute `column_widths`:
* **`"fill"` (Default)**: Evenly distributes available viewport width across columns and flexes with window resizing. It does **not** fit columns to cell text (use `auto_fit_column()` / `auto_fit_columns()` for that). `"image"` columns ignore `"fill"` and default to a fixed `120` px width unless given an explicit integer. The moment any column is manually dragged or auto-fitted, all flexing columns freeze at their current rendered pixel widths—expanding a column pushes trailing columns to the right into the horizontal scroll area rather than squishing neighboring columns.
* **Integer Pixel Width**: Assigns a fixed pixel width across all columns (e.g. `column_widths=120`).
* **Dictionary Override**: Configures specific column widths by header title, column index, or both, with an optional `"default"` fallback:
  ```python
  # Configure by header title, column index, or both:
  table = CTkTable(
      app,
      headers=["ID", "Description", "Price"],
      column_widths={"default": "fill", "ID": 80, 2: 110},
  )
  ```

> [!TIP]
> To unfreeze columns and restore dynamic window flexing after manual resizing, reconfigure the table:
> ```python
> table.configure(column_widths="fill")
> ```

#### Auto-Fitting Columns in Code
To measure cell content and snap columns to fit text without manual pixel calculations, call auto-fit methods:
```python
# Auto-fit all visible columns in a single pass:
table.auto_fit_columns()

# Or auto-fit specific columns by header title or index:
table.auto_fit_column("Description")
table.auto_fit_columns(["ID", 2])
```

Users can also manually resize columns by dragging header divider lines or double-clicking any divider to auto-fit that column to content.

---

## 2. Visual Styling & Typography

All color parameters accept either a single hex string (e.g. `"#3B8ED0"`) or a `(light_mode, dark_mode)` tuple (e.g. `("gray10", "#DCE4EE")`).

### Row Theming & Zebra Striping

By default, body rows use the table's `fg_color`. You can assign a custom row background color or opt into alternating zebra striping:

```python
table = CTkTable(
    app,
    ...,
    row_color=("#ffffff", "#1e1e1e"),  # Base row background
    alternate_row_color=("gray92", "gray14"),  # Odd row background (zebra striping)
)
```

### Per-Column & Header Alignment

Configure text alignment using `"left"`, `"center"`, or `"right"` via the scoped attributes `cell_alignment` (body cells) and `header_alignment` (headers):

```python
table = CTkTable(
    app,
    headers=["ID", "Item", "Quantity", "Price", "Status"],
    values=data,
    # Body cell alignment:
    cell_alignment={
        "default": "left",
        0: "center",
        2: "center",
        3: "right",
        4: "center",
    },
    # Center all column headers:
    header_alignment="center",
)
```

### Text Colors & Theme Tuples

Set text colors globally or per column using the scoped attributes `text_color` and `header_text_color`:

```python
table = CTkTable(
    app,
    headers=headers,
    values=data,
    # Body text color: override price column with green, status with amber:
    text_color={
        3: ("#1b7a37", "#2ecc71"),  # Emerald highlight for Price
        4: ("#8a6d00", "#f1c40f"),  # Amber highlight for Status
    },
    # Header text color: set fallback and override column 0:
    header_text_color={
        "default": "#3B8ED0",
        0: "#E06C75",
    },
)
```

### Fonts & Typography Shortcuts

The scoped attributes `font` and `header_font` accept font tuples `("Family", size, "weight")`, `CTkFont` instances, or convenient string shortcuts (`"bold"`, `"italic"`, `"bold italic"`):

```python
table = CTkTable(
    app,
    headers=headers,
    values=data,
    # Make Price column bold using shortcut string:
    font={3: "bold"},
    # Custom font on header column 0:
    header_font={0: ("Segoe UI", 13, "bold")},
)
```

### Header Hover Highlights

Highlight sortable column headers on hover by setting `header_hover_color`:

```python
table = CTkTable(
    app,
    headers=headers,
    values=data,
    header_hover_color=("#3a7ebf", "#1f538d"),
)
```

---

## 3. Selection & Clipboard

### Selection Target & Modes

Selection behavior is controlled by two parameters:

```python
table = CTkTable(
    app,
    selection_target="row",  # "row" (entire line) or "cell" (individual box)
    selection_mode="multiple",  # "multiple", "single", or "none"
)
```

* **`selection_target`**:
  * `"row"` *(default)*: Clicks highlight the entire horizontal row across all columns. Recommended for record lists and administrative panels.
  * `"cell"`: Clicks highlight only the targeted individual cell. Recommended for spreadsheets and numeric entry.

* **`selection_mode`**:
  * `"single"` *(default)*: Restricts selection to exactly one item at any time.
  * `"multiple"`: Full multi-selection support with `Ctrl+Click` (cherry-pick), `Shift+Click` (continuous range), `Ctrl+A` (select all), and `Shift+Up/Down` (extend selection).
  * `"none"`: Disables interactive and visual selection completely (suitable for read-only status monitors and logs).

> [!NOTE]
> `get_selected_rows()` and `get_selected_cells()` both work across target modes: in `"cell"` mode `get_selected_rows()` returns the unique sorted row indexes of selected cells, and in `"row"` mode `get_selected_cells()` expands selected rows to their visible columns. `select_all()` is a no-op outside `"multiple"` mode. `select_row()` and `select_cell()` replace selection in `"single"` mode and **add** to it in `"multiple"` mode. Changing `selection_target` clears active selection and focus.

### Reading & Modifying Selection State

Query or update selection programmatically:

```python
# Returns sorted list of selected display row indexes, e.g. [0, 2, 5]:
selected_rows = table.get_selected_rows()

# Returns sorted list of selected (row, column) coordinates, e.g. [(0, 1), (2, 3)]:
selected_cells = table.get_selected_cells()

# Select or deselect a specific row:
table.select_row(0)
table.deselect_row(0)

# Clear all active selections:
table.clear_selection()
```

#### Selection Event Callback
Listen for selection changes using the `on_select` parameter. It receives `display_row` indexes (`list[int]`) in `"row"` mode, or `(display_row, col)` tuples (`list[tuple[int, int]]`) in `"cell"` mode:

```python
def on_selection(items):
    print("Active selection:", items)


table = CTkTable(app, on_select=on_selection)
```

### Clipboard Integration

Set `copyable=True` to enable clipboard export:

```python
table = CTkTable(app, copyable=True)
```

* **Keyboard Shortcut**: Press **`Ctrl + C`** while focused on the table to copy selected items to the clipboard (`Cmd + C` is not bound on macOS). Copy-only — `Ctrl + V` (paste) is not supported.
* **Always-On Method**: `copyable` only gates the `Ctrl + C` keyboard shortcut; programmatic `table.copy_selection()` always works even when `copyable=False`. If nothing is selected, `copy_selection()` falls back to copying the focused cell.
* **Formatted & Image Text**: Formatted columns copy their formatted string (not the raw value), and image columns copy their label text (not the image file or pixels).
  ```text
  [█████████░]  95%
  ```
* **Format**: Data is formatted as standard Tab-Separated Values (TSV) with newlines, enabling clean pastes directly into Microsoft Excel, Google Sheets, or text editors.
* **Row vs. Cell Copy Scope**:
  * In **row mode** (`selection_target="row"`): copies **visible columns only** — hidden columns (`show_columns={...}`) and extra surplus fields beyond the visible columns are excluded. Missing items in short rows export as empty strings (keeping TSV columns aligned) without calling formatters.
  * In **cell mode** (`selection_target="cell"`): copies explicitly selected **visible** cells (hidden columns are skipped; missing items in short rows export as empty strings without calling formatters).
  * When all columns are hidden (`show_columns=False`), `copy_selection()` returns `""` and leaves the clipboard unchanged.
* **Programmatic Copy**: Call `table.copy_selection()` to export the TSV string in code:
  ```python
  tsv_output = table.copy_selection()
  ```

---

## 4. Sorting, In-Place Editing & Formatting

### Interactive & Programmatic Sorting

Clicking a column header cycles through 3 sorting states:
1. **1st Click**: Sorts **Ascending** (`▲`).
2. **2nd Click**: Sorts **Descending** (`▼`).
3. **3rd Click**: **Clears Sort** (restores original baseline dataset order).

#### Enabling & Restricting Header Sorting (`header_sortable`)
Control click sorting globally or per column via the scoped attribute `header_sortable`:
* `header_sortable=True`: All column headers are sortable (default).
* `header_sortable={0: False}`: All columns sortable except column 0.
* `header_sortable={"default": False, 2: True}`: All columns locked except column 2.

> When reconfiguring with a dictionary, omitting `"default"` preserves the active baseline.

#### Programmatic Sorting API
Disabling header clicks only restricts user mouse interactions. You can sort any column programmatically:

```python
# Sort column 2 descending:
table.sort_by(2, ascending=False)

# Restore original baseline order:
table.clear_sort()

# Permanently commit current sorted order as new baseline (cannot be undone by clear_sort()):
table.commit_sort()

# Inspect current sort column and direction:
sort_col, is_ascending = table.get_sort_state()  # e.g. (2, False)
```

### Column Sort Keys

Declare explicit comparison types per column using the scoped attribute `sort_key`:

```python
table = CTkTable(
    app,
    headers=["ID", "Name", "Salary", "Joined"],
    sort_key={
        "default": "str",  # Case-insensitive alphabetical
        0: "int",  # Integer comparison (10 sorts after 2)
        2: "float",  # Strips currency symbols and compares decimals
        3: "iso_date",  # Plain string comparison for ISO format (YYYY-MM-DD)
    },
)
```

| Key | Comparison Mode | Example Transformation | Fallback |
| :--- | :--- | :--- | :--- |
| `"str"` *(default)* | Case-insensitive alphabetical | `"Alice"`, `"bob"` → `"alice"`, `"bob"` | `""` |
| `"int"` | Strips non-digit chars (except `-`), compares integers | `"$1,420"`, `"-50kg"` → `1420`, `-50` (caution: `"Item 10 v2"` → `102`) | `0` |
| `"float"` | Strips non-digit chars (except `.` and `-`), compares floats | `"£1,420.50"`, `"99.9%"` → `1420.50`, `99.9` | `0.0` |
| `"iso_date"` | Plain `str(raw_val)` comparison (no date parsing) | `"2026-03-15"` < `"2026-10-23"` (ISO `YYYY-MM-DD` only) | `""` |

> [!NOTE]
> Calling `configure(sort_key=...)` replaces previous rules (`None` resets to `"str"`) and does **not** re-sort until the next header click or `sort_by()` call. `cget("sort_key")` always returns a dict with `"default"`.

#### Custom Sort Functions
Pass any `Callable[[Any], Any]` to define custom sorting logic:

```python
PRIORITY_ORDER = {"Critical": 3, "High": 2, "Medium": 1, "Low": 0}


def priority_key(val: str) -> int:
    return PRIORITY_ORDER.get(val, -1)


table = CTkTable(app, headers=["Task", "Priority"], sort_key={1: priority_key})
```

### In-Place Cell Editing

Enable interactive text editing across the table or on specific columns using the scoped attribute `editable`:

* `editable=False`: Table is read-only (default).
* `editable=True`: All cells are editable.
* `editable={"default": True, 0: False}`: All columns editable except locked primary key column 0.
* `editable={1: True, 2: True}`: Only columns 1 and 2 are editable.

```python
table = CTkTable(
    app,
    headers=["ID", "Name", "Role"],
    editable={"default": True, 0: False},
)
```

#### How Editing Works
* **Trigger**: Double-click any cell or press **`Enter`** on a focused cell.
* **Commit**: Press **`Enter`** or click outside the cell (`FocusOut`).
* **Cancel**: Press **`Escape`** to discard changes.
* **Sort Safety**: Committing an interactive edit to a cell in the actively sorted column permanently commits the sort (`commit_sort()`), clearing the header arrow so the row stays in place (`clear_sort()` can no longer restore the earlier order). Programmatic updates via `update_cell()` and `update_row()` re-sort automatically instead.

#### Commit Callback (`on_cell_edit`)
Hook into edit commits to trigger database syncs or validations. `row_id` is `CTkTable`'s internal sequential identifier—not your database primary key. Lock the key column (`editable={"default": True, "ID": False}`) so users cannot alter it, then read it with `get_row_by_id(row_id)` (or keep your own `dict` mapping `row_id` to your key). Optionally pass `show_columns={"ID": False}` to hide the column.

```python
def handle_cell_edit(row_id: int, col: int, old_val: str, new_val: str) -> None:
    record = table.get_row_by_id(row_id)
    pk = record[0]
    print(f"DB key {pk} (row_id={row_id}), Col {col}: '{old_val}' -> '{new_val}'")


table = CTkTable(
    app,
    headers=["ID", "Name", "Role"],
    editable={"default": True, "ID": False},
    on_cell_edit=handle_cell_edit,
)
```

#### Binding Custom Edit Keys (e.g. `F2`)
By default, function keys (`F1`–`F12`) are left free for application-wide shortcuts. To enable `F2` for in-place editing:

```python
table.bind("<F2>", lambda _event: table.edit_focused_cell())
```

### Column Formatters & Visual Presentation

Column formatters transform how raw data is visually presented on screen and exported to clipboard without mutating the underlying dataset. This preserves accurate numeric sorting and database synchronization.

* **Scoped Attribute**: Accepts a single function or a dictionary keyed by column indices or header titles.
* **Read-Only by Default**: Formatted columns automatically disable in-place cell editing to prevent visual strings from corrupting numeric or structured data. To override and allow editing, explicitly pass `editable={"Column": True}`.
* **Auto-Fit Integration**: `auto_fit_columns()` measures the rendered output of formatters, ensuring cells never clip long formatted strings.
* **Clipboard Sync**: `copy_selection()` exports the rendered formatted strings into TSV clipboard data.
* **Error Tolerant**: If a formatter lambda throws an exception (e.g. unexpected `None`), the table gracefully falls back to `str(value)` instead of crashing.

> [!TIP]
> For progress bars or text meters, use a monospace font like `("Consolas", 12)` so the bar length stays consistent across every row.

```python
# Format progress integers as progress bars and numbers as currency:
table = CTkTable(
    app,
    headers=["Task", "Progress", "Level", "Price"],
    values=[
        ["System Backup", 80, 15, 1299.5],
        ["Database Sync", 30, 45, 49.0],
    ],
    formatters={
        "Progress": lambda v: f"[{'=' * (int(v) // 10):<10}]",
        "Level": lambda v: "Low" if v < 25 else "Medium" if v < 75 else "High",
        "Price": lambda v: f"${v:,.2f}",
    },
)

# Read raw vs. formatted cell values:
raw_val = table.get(0, "Progress")  # Returns 80 (int)
raw_cell = table.get_cell(0, 1)  # Returns 80 (int)
disp_text = table.get_displayed_cell(0, 1)  # Returns "[========  ]" (str)

# Dynamically change or clear formatters at runtime:
table.set_column_formatter("Price", lambda v: f"€{v:,.2f}")
table.clear_column_formatters()
```

> [!NOTE]
> Calling `set_column_formatter(col, None)` removes only that column's override — if a default formatter is set (`formatters=func` or `formatters={"default": func}`), the column falls back to the default. A later `configure(headers=...)` also replays the last `formatters` dict passed to `CTkTable()` / `configure()` and overwrites runtime `set_column_formatter()` changes.

### Image Columns

Mark columns as `"image"` with `column_types` to display thumbnails stacked above an optional single-line label inside a uniform `row_height`.

* **Read-Only & Locked Widths**: Image columns cannot be edited inline, ignore header divider drag-resizing and auto-fit, and default to `120` logical pixels when no explicit width is set.
* **Cell Values**: Pass `str | Path` (displays the file name), `(path, label)` (`""` hides the label while keeping thumbnails aligned at the top), or `None` / `""` for a blank cell. Missing or unreadable files show a bundled broken-image placeholder.
* **Dynamic Labels**: Use `set_column_formatter(...)` to switch labels without reloading thumbnails. On image columns, formatters receive the extracted path.
* **Double-Click & Selection**: Single-click uses the `on_select` callback (passes display indexes). Mouse double-click on any **non-editable** cell (including image cells) calls `on_cell_double_click(row_id, col)`; editable cells swallow double-click to open the inline editor.
* **Checkboxes**: Set `image_checkboxes=True` (global across all image columns) to show a clickable square in the upper-left corner above each non-blank thumbnail (including missing-image placeholders). Clicking the checkbox toggles it and calls `on_image_check(row_id, col, checked)` without changing selection; clicking the image or label selects normally. Read or reset marks with `get_checked_cells()`, `is_cell_checked()`, `set_cell_checked()`, and `clear_checked_cells()`.
* **Action Icons**: Set `image_expand_button=True` (`⤢`) and/or `image_remove_button=True` (`×`) (global across all image columns) to show right-aligned mini icons in the upper-right corner above each non-blank thumbnail. When `image_remove_button` is `False`, the expand icon moves into the far-right corner. Both icons are **callback-only** (no built-in viewer or auto-delete): clicking either fires `on_image_expand(row_id, col)` or `on_image_remove(row_id, col)` without changing selection or toggling checkboxes.
* **Clipboard**: When `copyable=True`, `Ctrl+C` copies each visible image column's label text (file name, custom label, formatter output, or `""` for blank cells). Hidden image columns and trailing surplus fields are excluded in both row and cell modes.
* **Sorting**: Defaults to case-insensitive file name; override with `sort_key` when needed.
* **Cache Refresh**: Call `table.clear_image_cache()` after overwriting image files on disk.

```python
# Image column showing all cell value forms and a double-click callback.
from pathlib import Path
from ctkforge import CTkTable

table = CTkTable(
    app,
    headers=["Photo", "Category"],
    values=[
        [Path("photos/sunset.jpg"), "Landscape"],
        [(Path("photos/portrait.jpg"), "Custom Label"), "People"],
        [(Path("photos/icon.png"), ""), "UI"],
        [None, "Empty"],
    ],
    column_types={"Photo": "image"},
    column_widths={"default": "fill", "Photo": 160},
    row_height=110,
    on_cell_double_click=lambda row_id, col: print(f"Opened row {row_id}, col {col}"),
)
```

#### Handling Double-Clicks on Read-Only Columns

One `on_cell_double_click(row_id, col)` callback handles every non-editable column in the table (image columns, columns with `editable=False`, and formatted columns). Check `col` inside it to open different windows for different columns; editable columns still open the inline text editor instead.

```python
def on_double_click(row_id: int, col: int) -> None:
    match col:
        case 0:  # Image column (column_types="image")
            open_image_viewer(row_id)
        case 1:  # Text column (editable=False)
            open_text_editor_window(row_id)
```

---

## 5. Runtime Data Operations

### Inserting, Updating & Deleting Records

Modify table records directly on live datasets:

```python
# 1. Insert a new record:
# Appends to the end of dataset (respecting any active sort):
new_idx = table.insert_row(values=[105, "Grace Hopper", "Completed"])

# Or insert at a specific visual row index:
table.insert_row(index=0, values=[100, "Ada Lovelace", "Verified"])

# 2. Update an existing cell or row:
table.update_cell(row_index=0, col_index=1, value="Ada King")
table.update_row(display_row=0, values=[100, "Ada King", "Verified"])

# 3. Delete records:
# Delete a single row by index:
table.delete_rows(2)

# Or delete multiple rows in a batch (e.g. active user selection):
table.delete_rows(table.get_selected_rows())

# Bind the Delete key to remove highlighted records:
table.bind("<Delete>", lambda _e: table.delete_rows(table.get_selected_rows()))
```

### Managing Column Headers

Read or update individual header titles dynamically:

```python
# Read a header title by column index:
current_title = table.get_header(1)  # e.g. "Name"

# Update a single header title without re-supplying the entire list:
table.set_header(1, "Full Name")
```

### Display Rows vs. Internal Row IDs (`row_id`)

`CTkTable` separates three distinct concepts:

* **`display_row` (Display Order Index)**: A 0-based position in the full current display order (`0` is the first row in the dataset after sorting, even if scrolled down). Changes when sorting, inserting, or deleting rows—**not** when scrolling.
* **`row_id` (Internal Row ID)**: A sequential integer (`0, 1, 2, ...`) assigned internally by `CTkTable` when each row is loaded or inserted. Independent of cell values, and stable for the lifetime of the current dataset across sorting, `clear_sort()`, `commit_sort()`, editing, inserting, and deleting (deleted IDs are not reused). Calling `configure(values=...)` replaces the dataset and resets all `row_id` values back to `0..N-1`.
* **External Primary Key**: Managed by your application, not `CTkTable`. There is no built-in link between `row_id` and a database primary key. Lock the key column with `editable={"default": True, "ID": False}` and read it via `get_row_by_id(row_id)` (optionally hide it with `show_columns={"ID": False}`), or maintain your own `dict` mapping `row_id` to your key.

> [!WARNING]
> If you keep an external `dict` mapping `row_id` to database keys, rebuild it every time you call `configure(values=...)`. Resetting the dataset starts IDs at `0` again and can map old IDs to completely different records.

#### Callback Identifier Reference

| Callback | Identifier Passed |
| :--- | :--- |
| `on_select` | `display_row` (`list[int]` in `"row"` mode, `list[tuple[int, int]]` of `(display_row, col)` in `"cell"` mode) |
| `on_cell_edit` | Internal `row_id` (`row_id, col, old_val, new_val`) |
| `on_cell_double_click` | Internal `row_id` (`row_id, col`) |

```python
# 1. Translate a display row index to its internal row_id:
row_id = table.get_row_id(display_row)  # e.g. display_row 0 --> row_id 42

# 2. Translate multiple selected rows at once:
selected_ids = table.get_row_id(table.get_selected_rows())

# 3. Translate in reverse: find where record with row_id=42 sits in display order:
disp_row = table.get_display_row(42)
table.select_row(disp_row)
table.scroll_to(row=disp_row)

# 4. Fetch the record values directly by row_id (e.g. to read your DB primary key):
record = table.get_row_by_id(42)
```

### Reading & Exporting Data

Retrieve tabular data in visual sorted order or inspect raw values:

```python
# Export the full dataset in current visual sorted order (ideal for CSV export):
visible_records = table.get()

# Get all values for a single visual row:
row_record = table.get_row(0)  # or table.get(row=0)

# Get a single visual cell value:
cell_value = table.get_cell(row_index=0, col_index=1)  # or table.get(0, 1)

# Inspect live mutable unsorted baseline dataset (use get() for a display-order copy):
raw_dataset = table.cget("values")
```

---

## 6. User Interaction Reference & Complete Recipe

### Keyboard & Mouse Controls Reference

The following table summarizes all built-in mouse and keyboard interactions:

| Control | Event | Action |
| :--- | :--- | :--- |
| **`Up` / `Down`** | `<Up>`, `<Down>` | Move active focus up or down by 1 row. |
| **`Left` / `Right`** | `<Left>`, `<Right>` | Move active focus across columns (in Cell mode). |
| **`PageUp` / `PageDown`** | `<Prior>`, `<Next>` | Jump up or down by one visible page of rows. |
| **`Home` / `End`** | `<Home>`, `<End>` | Jump directly to the first or last row. |
| **`Space`** | `<space>` | Toggle selection on the highlighted item. |
| **`Enter`** | `<Return>` | Open in-place cell editor (or commit active edit). |
| **`Escape`** | `<Escape>` | Deselect all highlighted items (or cancel active edit). |
| **`Ctrl + C`** | `<Control-c>` | Copy selected rows or cells to system clipboard as TSV. |
| **`Ctrl + A`** | `<Control-a>` | Select all rows or cells in the table. |
| **`Mouse Wheel`** | `<MouseWheel>` | Scroll viewport vertically. |
| **`Shift + Mouse Wheel`** | `<Shift-MouseWheel>` | Scroll viewport horizontally. |
| **`Header Click`** | `<Button-1>` | Cycle column sort: Ascending (▲), Descending (▼), Clear. |
| **`Header Divider Drag`** | `<B1-Motion>` | Interactively resize column width. |
| **`Header Divider Double-Click`** | `<Double-Button-1>` | Auto-fit column width to content. |

### Complete Working Recipe

```python
import customtkinter as ctk
from ctkforge import CTkTable

app = ctk.CTk()
app.geometry("960x540")
app.title("CTkTable Demo")

headers = ["ID", "Customer Name", "Quantity", "Price", "Status"]
data = [
    [101, "Emma Watson", 4, "$120.00", "Shipped"],
    [102, "Liam Neeson", 1, "$450.00", "Pending"],
    [103, "Olivia Colman", 12, "$85.50", "Completed"],
    [104, "James Bond", 2, "$950.00", "Shipped"],
    [105, "Helen Mirren", 6, "$310.00", "Completed"],
]


def on_cell_edit(row_id: int, col: int, old_val: str, new_val: str) -> None:
    print(f"Row ID {row_id}, Col {col} changed: '{old_val}' -> '{new_val}'")


def on_selection(items) -> None:
    print("Selection changed:", items)


table = CTkTable(
    app,
    headers=headers,
    values=data,
    # Layout and sizing:
    column_widths={"default": "fill", 0: 80, 2: 90, 3: 110, 4: 120},
    row_height=30,
    header_height=34,
    # Sorting:
    header_sortable={0: False},  # Lock ID column from sorting
    sort_key={"default": "str", 0: "int", 2: "int", 3: "float"},
    # Alignment & Typography:
    cell_alignment={"default": "left", 0: "center", 2: "center", 3: "right", 4: "center"},
    font={3: "bold"},
    text_color={3: ("#1b7a37", "#2ecc71")},
    header_alignment="center",
    header_hover_color=("#3a7ebf", "#1f538d"),
    # Theming:
    alternate_row_color=("gray92", "gray14"),
    # Selection & Interaction:
    selection_target="row",
    selection_mode="multiple",
    copyable=True,
    on_select=on_selection,
    # Editing:
    editable={1: True, 2: True, 3: True},  # Edit Name, Quantity, and Price only
    on_cell_edit=on_cell_edit,
)
table.pack(fill="both", expand=True, padx=20, pady=20)

# Optional custom keybindings:
table.bind("<F2>", lambda _e: table.edit_focused_cell())
table.bind("<Delete>", lambda _e: table.delete_rows(table.get_selected_rows()))

app.mainloop()
```
