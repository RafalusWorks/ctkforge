"""Parses image cell values, formats labels, and caches scaled Tk thumbnails in memory.

Keeps scrolling fast by reusing resized PhotoImage objects in a bounded least-recently-used
cache and swapping in a bundled placeholder when an image file is missing or unreadable.
"""

import tkinter as tk
from collections import OrderedDict
from collections.abc import Callable
from pathlib import Path
from typing import Any, Final

from PIL import Image, ImageDraw, ImageOps, ImageTk, UnidentifiedImageError

from ctkforge.resources import resource_path

DEFAULT_IMAGE_CACHE_SIZE: Final[int] = 256

__all__ = [
    "DEFAULT_IMAGE_CACHE_SIZE",
    "ThumbnailCache",
    "extract_image_sort_key",
    "parse_image_cell",
    "resolve_image_label",
]

_MISSING: Final[object] = object()
_BROKEN_ICON_FILENAMES: Final[tuple[str, ...]] = ("image-broken.jpg", "image-broken.png")
_FALLBACK_FILL: Final[tuple[int, int, int, int]] = (140, 140, 140, 255)
_FALLBACK_STROKE: Final[tuple[int, int, int, int]] = (90, 90, 90, 255)
_FALLBACK_BORDER: Final[tuple[int, int, int, int]] = (110, 110, 110, 255)
_LABEL_FORMAT_ERRORS: Final[tuple[type[Exception], ...]] = (
    OSError,
    ValueError,
    TypeError,
    KeyError,
    IndexError,
    AttributeError,
    ZeroDivisionError,
)


def parse_image_cell(raw_value: Any) -> tuple[Path | str | None, str | None]:
    """Extract an image path and optional explicit label from a table cell value.

    Returns (None, None) for blank cells such as None, empty strings, or tuples with an empty path.
    """
    if raw_value is None:
        return (None, None)

    if isinstance(raw_value, tuple) and len(raw_value) == 2:
        raw_path, raw_label = raw_value
        if raw_path is None or (isinstance(raw_path, str) and not raw_path.strip()):
            return (None, None)
        label = "" if raw_label is None else str(raw_label)
        return (raw_path, label)

    if isinstance(raw_value, Path):
        return (raw_value, None)

    if isinstance(raw_value, str):
        return (None, None) if not raw_value.strip() else (raw_value, None)

    text = str(raw_value)
    return (None, None) if not text.strip() else (text, None)


def resolve_image_label(
    raw_value: Any,
    formatter: Callable[[Any], Any] | None = None,
) -> str:
    """Return the label text shown under a thumbnail, passing the extracted path to any formatter."""
    path, explicit_label = parse_image_cell(raw_value)
    if path is None:
        return ""

    if formatter is not None:
        try:
            result = formatter(path)
            return "" if result is None else str(result)
        except _LABEL_FORMAT_ERRORS:
            return explicit_label if explicit_label is not None else Path(path).name

    if explicit_label is not None:
        return explicit_label

    return Path(path).name


def extract_image_sort_key(raw_value: Any) -> str:
    """Return the lowercase file name for sorting an image column, or an empty string for blank cells."""
    path, _ = parse_image_cell(raw_value)
    if path is None:
        return ""
    return Path(path).name.lower()


def _resolve_broken_icon_path() -> Path | None:
    """Locate the bundled missing-image placeholder inside the package or a PyInstaller bundle."""
    icons_dir = Path(__file__).parent / "icons"
    for filename in _BROKEN_ICON_FILENAMES:
        local_candidate = icons_dir / filename
        if local_candidate.is_file():
            return local_candidate
        bundled_candidate = resource_path(f"icons/{filename}")
        if bundled_candidate is not None and bundled_candidate.is_file():
            return bundled_candidate
    return None


class ThumbnailCache:
    """Stores scaled Tk PhotoImage thumbnails in a bounded least-recently-used cache."""

    def __init__(self, master: tk.Misc, max_size: int = DEFAULT_IMAGE_CACHE_SIZE) -> None:
        """Create a thumbnail cache tied to the table canvas's Tk interpreter."""
        self._master = master
        self._max_size: int = max(1, int(max_size))
        self._cache: OrderedDict[tuple[str, int, int], ImageTk.PhotoImage | object] = OrderedDict()
        self._broken_cache: dict[tuple[int, int], ImageTk.PhotoImage] = {}
        self._load_count: int = 0

    @property
    def max_size(self) -> int:
        """Return the maximum number of thumbnails kept in memory."""
        return self._max_size

    @property
    def size(self) -> int:
        """Return the number of entries currently stored in the cache."""
        return len(self._cache)

    def set_max_size(self, max_size: int) -> None:
        """Update the cache entry limit and drop the oldest thumbnails if the cache is over capacity."""
        self._max_size = max(1, int(max_size))
        while len(self._cache) > self._max_size:
            self._cache.popitem(last=False)

    def clear(self) -> None:
        """Remove all cached thumbnails and broken-image placeholders from memory."""
        self._cache.clear()
        self._broken_cache.clear()

    def get_thumbnail(self, path: str | Path, box_w: int, box_h: int) -> ImageTk.PhotoImage | None:
        """Return a cached thumbnail fitting within (box_w, box_h), or the broken-image placeholder."""
        if box_w <= 0 or box_h <= 0:
            return None

        cache_key = (Path(path).as_posix(), box_w, box_h)
        if cache_key in self._cache:
            self._cache.move_to_end(cache_key)
            cached = self._cache[cache_key]
            if cached is _MISSING:
                return self._get_broken_thumbnail(box_w, box_h)
            return cached  # type: ignore[return-value]

        photo = self._load_photo(Path(path), box_w, box_h)
        self._cache[cache_key] = photo if photo is not None else _MISSING
        while len(self._cache) > self._max_size:
            self._cache.popitem(last=False)

        if photo is None:
            return self._get_broken_thumbnail(box_w, box_h)
        return photo

    def _decode_image_to_photo(
        self,
        file_path: Path,
        box_w: int,
        box_h: int,
    ) -> ImageTk.PhotoImage | None:
        """Open, orient, shrink, and wrap a single image file as a Tk PhotoImage."""
        if not file_path.is_file():
            return None

        try:
            with Image.open(file_path) as img:
                if img.format == "JPEG":
                    max_dim = max(box_w, box_h)
                    img.draft("RGB", (max_dim, max_dim))
                prepared = ImageOps.exif_transpose(img)
                prepared.thumbnail((box_w, box_h), Image.Resampling.LANCZOS)
                if prepared.mode not in ("RGB", "RGBA"):
                    prepared = prepared.convert("RGBA")
                return ImageTk.PhotoImage(prepared, master=self._master)
        except (OSError, ValueError, UnidentifiedImageError, Image.DecompressionBombError, tk.TclError):
            return None

    def _load_photo(self, file_path: Path, box_w: int, box_h: int) -> ImageTk.PhotoImage | None:
        """Load a cell image from disk and record the load attempt for cache-hit tracking."""
        if not file_path.is_file():
            return None
        self._load_count += 1
        return self._decode_image_to_photo(file_path, box_w, box_h)

    def _get_broken_thumbnail(self, box_w: int, box_h: int) -> ImageTk.PhotoImage | None:
        """Return a cached placeholder PhotoImage for missing or unreadable image files."""
        size_key = (box_w, box_h)
        cached = self._broken_cache.get(size_key)
        if cached is not None:
            return cached

        icon_path = _resolve_broken_icon_path()
        photo = self._decode_image_to_photo(icon_path, box_w, box_h) if icon_path is not None else None
        if photo is None:
            photo = self._build_fallback_photo(box_w, box_h)

        if photo is not None:
            self._broken_cache[size_key] = photo
        return photo

    def _build_fallback_photo(self, box_w: int, box_h: int) -> ImageTk.PhotoImage | None:
        """Draw a plain gray X-box placeholder if the bundled broken-image file cannot be loaded."""
        side = max(1, min(box_w, box_h))
        image = Image.new("RGBA", (side, side), _FALLBACK_FILL)
        draw = ImageDraw.Draw(image)
        if side >= 3:
            draw.rectangle((0, 0, side - 1, side - 1), outline=_FALLBACK_BORDER)
            draw.line((2, 2, side - 3, side - 3), fill=_FALLBACK_STROKE, width=1)
            draw.line((2, side - 3, side - 3, 2), fill=_FALLBACK_STROKE, width=1)
        try:
            return ImageTk.PhotoImage(image, master=self._master)
        except tk.TclError:
            return None
