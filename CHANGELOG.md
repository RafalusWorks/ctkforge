# Changelog

All notable changes to `ctkforge` are documented here.

## [Unreleased]

### Changed
- **Breaking:** Renamed `selection_mode="extended"` to `selection_mode="multiple"` in both `CTkTable` and `CTkGallery` (no legacy alias; passing `"extended"` raises `ValueError`). Updated all source code, tests, demos, examples, and documentation accordingly.

## [0.5.0] - 2026-12-29

### Added
- `CTkGallery`: Standalone virtualized, auto-reflowing image card-grid widget (`src/ctkforge/gallery/`) exported from `ctkforge`, rendering only visible rows plus overscan on a single `tk.Canvas` + vertical `CTkScrollbar`.
- `CTkGallery`: Windows Explorer-style horizontal reflow with fixed left margin (`card_gap`, default `10` px) and equally stretched inter-column gaps and trailing right margin until another column fits (`card_width=180`, `card_height=170`, default size `600×400`).
- `CTkGallery`: Independent top-strip controls (`checkboxes`, `expand_button`, `remove_button`) and permanent `item_id` callbacks (`on_check`, `on_expand`, `on_remove`, `on_double_click`), dynamic label `formatter` / `set_formatter()`, CRUD methods (`insert_item()`, `update_item()`, `delete_items()`), checkbox helpers, opt-in `card_hover_color`, and `hand2` cursor over corner icons.
- `src/ctkforge/image_controls.py`: Shared checkbox and action-icon (`⤢`, `×`) geometry, drawing, hit-testing, and ellipsis text truncation helpers used identically by `CTkTable` and `CTkGallery`.
- `tests/test_ctkgallery.py`: Automated test suite covering reflow math, gap hit-testing, virtualization, item shapes, blank/missing/corrupt tiles, corner controls, `item_id` stability, formatters, LRU eviction, selection, keyboard navigation, hover/cursor, and theme/resize cache rules.
- `examples/demo_gallery_basic.py` (38-card split-view demo with dynamic labels, host-side sorting, and preview panel), `examples/example_ctkgallery.py` (quickstart example), `docs/gallery.md`, and `docs/gallery_user_guide.md`.
- `CTkTable`: Image column support via `column_types="image"` (or scoped dict like `column_types={"Photo": "image"}`), with stacked thumbnail and optional label inside a uniform `row_height`.
- `CTkTable`: Bounded LRU thumbnail cache (`image_cache_size`, default `256`) and `clear_image_cache()` in `thumbnail_cache.py`, with EXIF auto-rotation, shrink-only scaling, and bundled missing/broken placeholder (`src/ctkforge/icons/image-broken.jpg`).
- `CTkTable`: `on_cell_double_click(row_id, col)` callback for mouse double-clicks on any non-editable cell (including image columns).
- `CTkTable`: Opt-in upper-left image cell checkboxes via `image_checkboxes` and `on_image_check(row_id, col, checked)`, with `get_checked_cells()`, `is_cell_checked()`, `set_cell_checked()`, and `clear_checked_cells()` tracked by permanent `row_id`.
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
