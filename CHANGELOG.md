# Changelog

All notable changes to `ctkforge` are documented here.

## [Unreleased]

### Added
- `CTkTable`: Image column support via `column_types="image"` (or scoped dict like `column_types={"Photo": "image"}`), with stacked thumbnail and optional label inside a uniform `row_height`.
- `CTkTable`: Bounded LRU thumbnail cache (`image_cache_size`, default `256`) and `clear_image_cache()` in `thumbnail_cache.py`, with EXIF auto-rotation, shrink-only scaling, and bundled missing/broken placeholder (`src/ctkforge/table/icons/image-broken.jpg`).
- `CTkTable`: `on_cell_double_click(row_id, col)` callback for mouse double-clicks on any non-editable cell (including image columns).
- `llms.txt` at the repo root and `examples/demo_table_image_columns.py` with resized sample photos.

### Changed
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
