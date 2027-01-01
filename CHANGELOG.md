# Changelog

All notable changes to `ctkforge` are documented here.

## [0.7.0] - 2027-01-01

### Added
- `CTkTable` & `CTkGallery`: Added an internal shared data engine (`src/ctkforge/data_store.py`) that holds original records, permanent record IDs, 1-tick-per-record checkmarks, live filtering + `checked_only` toggle + sorting, and change notifications. Connect the two views in one line with `data=table.cget("data")` or `data=gallery.cget("data")` so edits, deletions, ticks, filters, and sorting stay live-synced across both views with no extra class to learn.
- `CTkTable` & `CTkGallery`: Added built-in live filtering (`filter`, `checked_only`, `set_filter()`, `clear_filter()`, `get_filter()`, `set_checked_only()`, `get_checked_only()`), `get_all()`, `visible_count`, `total_count`, and `get_checked_ids(visible_only=False)`.
- `CTkGallery`: Added built-in sorting (`sort_by()`, `clear_sort()`, `commit_sort()`, `get_sort_state()`) and 2D tabular record support (`headers`, `image_column`, `label_column`), preserving checkmarks, permanent IDs, and deletions across sort and filter changes.
- `CTkTable`: `sort_by()` now accepts column header names (e.g. `"Salary"`) and custom key functions (`lambda row: ...`) in addition to column indexes.
- Added `examples/demo_shared_table_gallery.py` and `tests/test_datastore.py`.
- `CTkGallery` & `CTkTable`: Added automatic background thumbnail loading using one shared pool of up to 4 daemon worker threads, with visible-first priority, automatic cancellation of scrolled-past queued work, and soft theme-matched loading placeholders while images decode.
- `CTkGallery` & `CTkTable`: Added clean `destroy()` overrides that cancel pending scroll, resize, and UI flush timers and stop queued thumbnail work.
- `CTkTable`: Added `deselect_cell(row_index, col_index, notify=True)` to match `deselect_row()`.
- `CTkTable`: Bound `<Command-c>` and `<Command-a>` on macOS (`darwin`) alongside `<Control-c>` and `<Control-a>`.

### Changed
- **Breaking (internal):** Renamed `CTkTable.get_displayed_header()` to `CTkTable._get_displayed_header()` to match its internal-only status (no legacy alias).
- **Breaking:** `CTkTable` moved from per-cell `(row, col)` checkboxes to **1 checkbox per row** drawn in the upper-left corner of the first visible image column (no legacy aliases): `on_image_check(row_id, col, checked)` → `on_image_check(row_id, checked)`, `get_checked_cells()` → `get_checked_rows()`, `is_cell_checked(row, col)` → `is_row_checked(row)`, `set_cell_checked(row, col, ...)` → `set_row_checked(row, ...)`, and `clear_checked_cells(...)` → `clear_checked_rows(visible_only=False, ...)`.
- **Breaking:** `CTkTable.get_display_row(row_id)` and `CTkGallery.get_item_index(item_id)` now return `None` (or `list[int | None]`) when a record is hidden by an active filter instead of raising `IndexError`; `insert_row()` and `insert_item()` return `int | None` (`None` when hidden immediately); `CTkTable.get_sort_state()` widens to `tuple[int | Callable[[Any], Any] | None, bool]`.
- **Breaking (internal):** Removed `src/ctkforge/table/data_model.py` (`TableDataModel`) and `src/ctkforge/gallery/data_model.py` (`GalleryDataModel`) in favor of the internal shared engine (`src/ctkforge/data_store.py`).
- `CTkTable` & `CTkGallery`: Passing both `data=` and `values=`/`items=` raises `ValueError`; passing a 1D photo gallery's `data` to `CTkTable` raises `ValueError`; calling `configure(values=...)` / `configure(items=...)` resets the shared data in place so sibling views update together.
- Updated `examples/demo_gallery_basic.py`, `examples/demo_gallery_folder_browser.py`, and `examples/demo_table_image.py` to use built-in sorting, filtering, and row-level checkboxes.
- **Breaking (internal):** `ctkforge.thumbnail_cache.ThumbnailCache.get_thumbnail()` is now **non-blocking only** (no legacy blocking wrapper). It returns a cached `PhotoImage` (or broken-image placeholder) immediately, or returns `None` while scheduling background decoding.
- `CTkGallery` & `CTkTable`: Rapid scroll and resize events now group into roughly 60 redraws per second (~16 ms). While dragging a `CTkTable` column divider or resizing a viewport that changes image column widths, new thumbnail loads wait briefly (~100 ms) until the size settles.
- `ThumbnailCache`: Trimmed wasted per-photo work by removing duplicate file-existence checks, rotating only photos that actually carry an EXIF orientation tag (in place), and shrinking with `Image.Resampling.BILINEAR` plus `reducing_gap` and JPEG `draft()`.
- `CTkTable`: Cached default body and header `tkfont.Font` measuring objects in `StyleResolver` instead of recreating them on every redraw.
- `examples/demo_gallery_folder_browser.py`: Removed the `image_cache_size=1024` override so the demo exercises the default `DEFAULT_IMAGE_CACHE_SIZE = 256`.
- `CTkTable`: `select_row()` / `deselect_row()` now no-op outside `selection_target="row"`, and `select_cell()` / `deselect_cell()` now no-op outside `selection_target="cell"` (without firing `on_select`).
- `CTkTable`: `sort_key="int"` and `sort_key="float"` now extract the first numeric token via regex instead of concatenating all digits across the string (e.g. `"Item 10 v2"` now sorts as `10` instead of `102`).

### Fixed
- `CTkTable`: Sorting now moves selected rows, selected cells, keyboard focus, and Shift-selection anchor with their records instead of leaving selection stuck on old display row numbers; filtering immediately drops hidden rows from selection without resurrecting them when un-hidden, while keeping ticks, sort state, and custom cell text colors intact.
- `CTkTable`: `commit_sort()` now sorts all stored records (including rows hidden by an active filter) instead of dropping hidden rows.
- `CTkTable`: `set_column_formatter()` now updates stored formatter rules so runtime changes persist across `configure(headers=...)`.
- Docs: Synced `docs/table_user_guide.md` with `docs/table.md` and actual behavior (`header_sortable` reconfigure semantics, image callbacks in the Callback Identifier Reference, and mouse/Shift selection controls).

## [0.6.0] - 2026-12-30

### Changed
- **Breaking:** Renamed `selection_mode="extended"` to `selection_mode="multiple"` in both `CTkTable` and `CTkGallery` (no legacy alias; passing `"extended"` raises `ValueError`). Updated all source code, tests, demos, examples, and documentation accordingly.
- **Breaking:** Renamed `command` → `on_select` (`CTkTable`, `CTkGallery`), `column_widths="auto"` → `"fill"` (`CTkTable`), `freeze_sort()` → `commit_sort()` (`CTkTable`), `sort_key="date"` → `"iso_date"` (`CTkTable`), `get_display_item()` → `get_item_index()` (`CTkGallery`), `get_formatted_cell()` → `get_displayed_cell()` (`CTkTable`), `get_formatted_label()` → `get_displayed_label()` (`CTkGallery`), and `justify` → `cell_alignment` (`CTkTable`) / `label_alignment` (`CTkGallery`). No legacy aliases were kept.
- **Breaking:** Standardized all `CTkTable` scoped dict options (`editable`, `show_columns`, `header_sortable`, `column_types`, `sort_key`) to **replace** previous rules on `configure()`, matching style options and `formatters`. Passing `sort_key=None` now resets to `"str"`.
- **Breaking:** `CTkPopup`: Renamed `callback` → `on_close`, `get()` → `wait()`, and `default_button` / `cancel_button` → `default_value` / `cancel_value` (including `CTkPopup.PRESETS`). Removed the undocumented `message` alias, the `icon` → `preset` init promotion, and the button-dict `"label"` fallback. 2-element button tuples now default the second button to `"cancel"` (matching `list[str]`). Unknown `preset` names and button `role` values now raise `ValueError`.
- **Breaking:** `CTkTable`: `get_selected_rows()` and `get_selected_cells()` now work across both `selection_target` modes (`get_selected_rows()` returns sorted unique rows from selected cells in `"cell"` mode; `get_selected_cells()` expands selected rows to visible columns in `"row"` mode). `on_select` payloads remain unchanged.
- **Breaking:** `CTkTable`: `copy_selection()` / `Ctrl+C` now exports **visible columns only** in all modes (row, cell, and focused-cell fallback), excluding hidden `show_columns` and trailing surplus fields beyond the visible columns. Missing cells in short rows export as `""` without calling formatters (keeping row-mode TSV aligned with visible columns).
- **Breaking:** `CTkTable`: `select_all()` / `Ctrl+A` in `"cell"` mode now selects **visible columns only** (excluding hidden `show_columns`).
- **Breaking:** `CTkSpinbox`: Renamed `command` → `on_change`, `justify` → `text_alignment`, and `start_value` → `value` (now supported in `cget()` / `configure()`). `set(value, notify=True)` now fires `on_change` only when the clamped value actually changes. Added validation for `min_value <= max_value`, `state`, and `text_alignment`.

### Fixed
- `CTkTable`: Registered `on_cell_edit` in `_create_option_getters()` so `cget("on_cell_edit")` returns the callback instead of raising `ValueError`.

## [0.5.0] - 2026-12-29

### Added
- `CTkGallery`: Standalone virtualized, auto-reflowing image card-grid widget (`src/ctkforge/gallery/`) exported from `ctkforge`, rendering only visible rows plus overscan on a single `tk.Canvas` + vertical `CTkScrollbar`.
- `CTkGallery`: Windows Explorer-style horizontal reflow with fixed left margin (`card_gap`, default `15` px) and equally stretched inter-column gaps and trailing right margin until another column fits (`card_width=180`, `card_height=170`, default size `600×400`).
- `CTkGallery`: Independent top-strip controls (`checkboxes`, `expand_button`, `remove_button`) and internal `item_id` callbacks (`on_check`, `on_expand`, `on_remove`, `on_double_click`), dynamic label `formatter` / `set_formatter()`, CRUD methods (`insert_item()`, `update_item()`, `delete_items()`), checkbox helpers, opt-in `card_hover_color`, and `hand2` cursor over corner icons.
- `src/ctkforge/image_controls.py`: Shared checkbox and action-icon (`⤢`, `×`) geometry, drawing, hit-testing, and ellipsis text truncation helpers used identically by `CTkTable` and `CTkGallery`.
- `tests/test_ctkgallery.py`: Automated test suite covering reflow math, gap hit-testing, virtualization, item shapes, blank/missing/corrupt tiles, corner controls, `item_id` stability, formatters, LRU eviction, selection, keyboard navigation, hover/cursor, and theme/resize cache rules.
- `examples/demo_gallery_basic.py` (38-card split-view demo with dynamic labels, host-side sorting, and preview panel), `examples/example_ctkgallery.py` (quickstart example), `docs/gallery.md`, and `docs/gallery_user_guide.md`.
- `CTkTable`: Image column support via `column_types="image"` (or scoped dict like `column_types={"Photo": "image"}`), with stacked thumbnail and optional label inside a uniform `row_height`.
- `CTkTable`: Bounded LRU thumbnail cache (`image_cache_size`, default `256`) and `clear_image_cache()` in `thumbnail_cache.py`, with EXIF auto-rotation, shrink-only scaling, and bundled missing/broken placeholder (`src/ctkforge/icons/image-broken.jpg`).
- `CTkTable`: `on_cell_double_click(row_id, col)` callback for mouse double-clicks on any non-editable cell (including image columns).
- `CTkTable`: Opt-in upper-left image cell checkboxes via `image_checkboxes` and `on_image_check(row_id, col, checked)`, with `get_checked_cells()`, `is_cell_checked()`, `set_cell_checked()`, and `clear_checked_cells()` tracked by internal `row_id`.
- `CTkTable`: Opt-in upper-right image cell action icons—expand (`⤢`) and remove (`×`)—via `image_expand_button`, `image_remove_button`, `on_image_expand(row_id, col)`, and `on_image_remove(row_id, col)`. Both are independently toggleable and right-aligned (expand shifts into the far-right corner when remove is hidden).
- `llms.txt` at the repo root and `examples/demo_table_image.py` with resized sample photos.

### Changed
- **Breaking (internal):** Moved `src/ctkforge/table/thumbnail_cache.py` to `src/ctkforge/thumbnail_cache.py` and `src/ctkforge/table/icons/image-broken.jpg` to `src/ctkforge/icons/image-broken.jpg` (no legacy forwarding shim). Removed duplicate `get_image_checkbox_rect`, `get_image_action_rects`, and `truncate_text` methods from `TableRenderer` in favor of `ctkforge.image_controls`.
- Updated `README.md`, `llms.txt`, and `pyproject.toml` metadata/keywords to include `CTkGallery`.
- `CTkTable`: `copyable=True` copies only visible text (formatted text for formatted columns, label text for image columns).
- `CTkTable`: Image columns are always read-only, default to `120` logical px width, lock divider drag-resizing and auto-fit, default label alignment to `"center"`, and sort by lowercase file name.
- `CTkTable`: Formatters on `"image"` columns receive the extracted path (`str | Path`) so switching labels does not reload cached thumbnails.

### Removed
- `requirements.txt` (dependencies are declared in `pyproject.toml`).

## [0.4.2] - 2026-12-05

### Fixed
- `CTkTable`: Resolved header titles properly in `scroll_to()`.

### Changed
- Replaced the `CTkTable` documentation preview with an animated WebP.

## [0.4.1] - 2026-10-26

### Added
- `CTkTable`: Cell-level text color styling methods (`set_cell_text_color()`, `get_cell_text_color()`, `clear_cell_text_colors()`) and tests.

### Fixed
- `CTkTable`: Reserved room for sort indicators during auto-fit.
