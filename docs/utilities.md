# Utilities

Utility functions for High-DPI coordinate conversion and cross-environment asset resolution.

## 1. DPI Scaling (`unscale` & `scale`)

Convert between physical device pixels (e.g. Tkinter `winfo_width()` / `winfo_height()`) and logical 100% baseline (96 DPI) integers:

- `unscale(target, *values) -> int | tuple[int, ...]`
- `scale(target, *values) -> int | tuple[int, ...]`

Both return a single `int` when given one value, a `tuple[int, ...]` when given multiple values, and raise `ValueError` if called with no values. Values are rounded with `round()`. If `target` does not expose a positive scaling factor, a factor of `1.0` is used.

Use `unscale()` for **dimensions** (`width` / `height`) passed to `geometry()`. Keep screen **positions** (`+x+y`) in physical pixels to avoid placement drift on High-DPI displays.

```python
import customtkinter as ctk
from ctkforge import scale, unscale

app = ctk.CTk()
app.update_idletasks()

# Unscale physical dimensions back to logical units for geometry():
width, height = unscale(app, app.winfo_width(), app.winfo_height())
app.geometry(f"{width}x{height}")

# Scale logical dimensions to physical device pixels:
phys_width, phys_height = scale(app, 480, 320)
```

## 2. Resource Path Resolution (`resource_path`)

`resource_path(relative_path: str | Path, *, strict: bool = False) -> Path | None`

Resolves asset paths in both source runs and PyInstaller single-file executables (`.exe`). Relative paths are checked in order:

1. `sys._MEIPASS / relative_path` (PyInstaller frozen mode only)
2. Direct path (`Path(relative_path)`, relative to current working directory or absolute)
3. Entry script directory (`Path(sys.argv[0]).resolve().parent / relative_path`, relative paths only)

Passing an absolute path emits a `UserWarning`. When a file is not found (or the path is empty), `resource_path()` returns `None` by default, or raises `FileNotFoundError` / `ValueError` when `strict=True`.

```python
from ctkforge import resource_path

# Returns an absolute Path if found, or None otherwise
icon_path = resource_path("assets/custom_icon.png")

# Raises FileNotFoundError if missing
required_path = resource_path("assets/custom_icon.png", strict=True)
```
