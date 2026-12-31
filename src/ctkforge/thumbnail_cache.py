"""Parses image cell values, formats labels, and caches scaled Tk thumbnails in memory.

Keeps scrolling smooth by decoding and shrinking images on shared background daemon threads,
keeping a bounded least-recently-used cache of PhotoImage objects on the main UI thread, and
swapping in a bundled placeholder when an image file is missing or unreadable.
"""

import heapq
import itertools
import os
import threading
import tkinter as tk
import weakref
from collections import OrderedDict, deque
from collections.abc import Callable, Iterable
from contextlib import suppress
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Final

from PIL import Image, ImageDraw, ImageOps, ImageTk, UnidentifiedImageError

from ctkforge.resources import resource_path

DEFAULT_IMAGE_CACHE_SIZE: Final[int] = 256
DEFAULT_LOADING_PLACEHOLDER_COLOR: Final[tuple[str, str]] = ("gray75", "gray26")
PRIORITY_VISIBLE: Final[int] = 0
PRIORITY_OVERSCAN: Final[int] = 1

type CacheKey = tuple[str, int, int]

__all__ = [
    "DEFAULT_IMAGE_CACHE_SIZE",
    "DEFAULT_LOADING_PLACEHOLDER_COLOR",
    "PRIORITY_OVERSCAN",
    "PRIORITY_VISIBLE",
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
_FLUSH_INTERVAL_MS: Final[int] = 16
_MAX_WORKERS: Final[int] = min(4, max(2, os.cpu_count() or 2))
_EXIF_ORIENTATION_TAG: Final[int] = 274
_TRANSPOSE_ORIENTATIONS: Final[frozenset[int]] = frozenset({2, 3, 4, 5, 6, 7, 8})
_HEAP_COMPACT_THRESHOLD: Final[int] = 256
_DECODE_ERRORS: Final[tuple[type[Exception], ...]] = (
    OSError,
    ValueError,
    UnidentifiedImageError,
    Image.DecompressionBombError,
)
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


def _decode_image_to_pil(file_path: Path, box_w: int, box_h: int) -> Image.Image | None:
    """Open, rotate if needed, and shrink an image file into a plain RGB or RGBA Pillow image.

    Safe to run on background threads because it never touches Tkinter.
    """
    try:
        with Image.open(file_path) as img:
            if img.format == "JPEG":
                max_dim = max(box_w, box_h)
                img.draft("RGB", (max_dim, max_dim))
            if img.getexif().get(_EXIF_ORIENTATION_TAG, 1) in _TRANSPOSE_ORIENTATIONS:
                ImageOps.exif_transpose(img, in_place=True)
            img.thumbnail((box_w, box_h), Image.Resampling.BILINEAR, reducing_gap=2.0)
            if img.mode not in ("RGB", "RGBA"):
                return img.convert("RGBA")
            return img.copy()
    except _DECODE_ERRORS:
        return None


@dataclass(slots=True)
class _DecodeJob:
    """One background thumbnail decode request tied to a cache generation."""

    cache_ref: weakref.ref["ThumbnailCache"]
    generation: int
    cache_key: CacheKey
    file_path: Path
    box_w: int
    box_h: int
    priority: int
    cancelled: bool = False
    started: bool = False


class _ThumbnailWorkerPool:
    """Shared pool of daemon threads that decode thumbnails with visible-first priority."""

    def __init__(self, worker_count: int = _MAX_WORKERS) -> None:
        self._cond = threading.Condition()
        self._heap: list[tuple[int, int, _DecodeJob]] = []
        self._seq = itertools.count()
        self._workers: list[threading.Thread] = []
        for idx in range(worker_count):
            worker = threading.Thread(
                target=self._worker_loop,
                name=f"ctkforge-thumb-{idx}",
                daemon=True,
            )
            worker.start()
            self._workers.append(worker)

    def submit_batch(
        self,
        jobs: list[_DecodeJob],
        cancel_jobs: list[_DecodeJob] | None = None,
    ) -> None:
        """Cancel obsolete queued jobs and push new jobs onto the priority queue."""
        with self._cond:
            if cancel_jobs:
                for job in cancel_jobs:
                    if not job.started:
                        job.cancelled = True

            if len(self._heap) >= _HEAP_COMPACT_THRESHOLD:
                self._heap = [entry for entry in self._heap if not entry[2].cancelled]
                heapq.heapify(self._heap)

            for job in jobs:
                heapq.heappush(self._heap, (job.priority, next(self._seq), job))

            if jobs:
                self._cond.notify_all()

    def cancel_jobs(self, jobs: Iterable[_DecodeJob]) -> None:
        """Mark queued or running jobs cancelled so they are skipped or discarded."""
        with self._cond:
            for job in jobs:
                job.cancelled = True

    def _worker_loop(self) -> None:
        """Wait for the highest-priority job, decode it off the UI thread, and post the result."""
        while True:
            with self._cond:
                while not self._heap:
                    self._cond.wait()
                _, _, job = heapq.heappop(self._heap)
                if job.cancelled:
                    continue
                job.started = True

            cache = job.cache_ref()
            if cache is None or job.cancelled:
                continue

            pil_image = _decode_image_to_pil(job.file_path, job.box_w, job.box_h)
            cache = job.cache_ref()
            if cache is not None and not job.cancelled:
                cache._enqueue_completed(job.generation, job.cache_key, pil_image)


_POOL_LOCK = threading.Lock()
_WORKER_POOL: _ThumbnailWorkerPool | None = None


def _get_worker_pool() -> _ThumbnailWorkerPool:
    """Return the single shared thumbnail worker pool, creating it on first use."""
    global _WORKER_POOL
    if _WORKER_POOL is None:
        with _POOL_LOCK:
            if _WORKER_POOL is None:
                _WORKER_POOL = _ThumbnailWorkerPool()
    return _WORKER_POOL


class ThumbnailCache:
    """Loads scaled thumbnails on background threads and stores Tk PhotoImages in an LRU cache.

    get_thumbnail() is non-blocking: it returns a cached image (or the broken-image placeholder)
    immediately, or returns None while queuing background decoding.
    """

    def __init__(
        self,
        master: tk.Misc,
        max_size: int = DEFAULT_IMAGE_CACHE_SIZE,
        on_ready: Callable[[], None] | None = None,
    ) -> None:
        """Create a non-blocking thumbnail cache tied to a widget's Tk interpreter."""
        self._master = master
        self._max_size: int = max(1, int(max_size))
        self._on_ready: Callable[[], None] | None = on_ready
        self._cache: OrderedDict[CacheKey, ImageTk.PhotoImage | object] = OrderedDict()
        self._broken_cache: dict[tuple[int, int], ImageTk.PhotoImage] = {}
        self._load_count: int = 0
        self._generation: int = 0
        self._closed: bool = False

        self._pending: dict[CacheKey, _DecodeJob] = {}
        self._completed_lock = threading.Lock()
        self._completed: deque[tuple[int, CacheKey, Image.Image | None]] = deque()
        self._drain_after_id: str | None = None

        self._in_frame: bool = False
        self._frame_requests: dict[CacheKey, tuple[Path, int, int, int]] = {}
        self._frame_all_keys: list[tuple[int, CacheKey]] = []
        self._active_frame_keys: set[CacheKey] | None = None

    @property
    def max_size(self) -> int:
        """Return the maximum number of thumbnails kept in memory."""
        return self._max_size

    @property
    def size(self) -> int:
        """Return the number of entries currently stored in the cache."""
        return len(self._cache)

    @property
    def has_pending(self) -> bool:
        """Return True while background decodes or UI drain timers are still active."""
        if self._pending or self._drain_after_id is not None:
            return True
        with self._completed_lock:
            return bool(self._completed)

    def set_max_size(self, max_size: int) -> None:
        """Update the cache entry limit and drop the oldest thumbnails if over capacity."""
        self._max_size = max(1, int(max_size))
        while len(self._cache) > self._max_size:
            self._cache.popitem(last=False)

    def begin_frame(self) -> None:
        """Start collecting thumbnail requests for one canvas redraw pass."""
        self._in_frame = True
        self._frame_requests.clear()
        self._frame_all_keys.clear()

    def end_frame(self) -> None:
        """Drop queued work outside the active viewport and submit new requests in priority order."""
        if not self._in_frame:
            return
        self._in_frame = False

        if self._closed:
            self._frame_requests.clear()
            self._frame_all_keys.clear()
            return

        # Keep strictly visible items ahead of overscan and cap targets to max_size
        # so small caches never get stuck reloading and evicting the same frame forever.
        ordered_keys: list[CacheKey] = []
        seen: set[CacheKey] = set()
        for target_priority in (PRIORITY_VISIBLE, PRIORITY_OVERSCAN):
            for priority, key in self._frame_all_keys:
                if priority == target_priority and key not in seen:
                    seen.add(key)
                    ordered_keys.append(key)
        for priority, key in self._frame_all_keys:
            if priority not in (PRIORITY_VISIBLE, PRIORITY_OVERSCAN) and key not in seen:
                seen.add(key)
                ordered_keys.append(key)

        target_keys = ordered_keys[: self._max_size]
        target_set = set(target_keys)
        self._active_frame_keys = target_set

        to_cancel: list[_DecodeJob] = []
        for key, job in list(self._pending.items()):
            if key not in target_set and not job.started:
                self._pending.pop(key, None)
                to_cancel.append(job)

        to_submit: list[_DecodeJob] = []
        self_ref = weakref.ref(self)
        for key in target_keys:
            req = self._frame_requests.get(key)
            if req is None:
                continue
            file_path, box_w, box_h, priority = req
            existing = self._pending.get(key)
            if existing is not None:
                if not existing.started and priority < existing.priority:
                    to_cancel.append(existing)
                    upgraded = _DecodeJob(
                        cache_ref=self_ref,
                        generation=self._generation,
                        cache_key=key,
                        file_path=file_path,
                        box_w=box_w,
                        box_h=box_h,
                        priority=priority,
                    )
                    self._pending[key] = upgraded
                    to_submit.append(upgraded)
                continue

            new_job = _DecodeJob(
                cache_ref=self_ref,
                generation=self._generation,
                cache_key=key,
                file_path=file_path,
                box_w=box_w,
                box_h=box_h,
                priority=priority,
            )
            self._pending[key] = new_job
            to_submit.append(new_job)

        self._frame_requests.clear()
        self._frame_all_keys.clear()

        if to_submit or to_cancel:
            _get_worker_pool().submit_batch(to_submit, to_cancel)
        if self._pending:
            self._ensure_drain_scheduled()

    def clear(self) -> None:
        """Remove all cached thumbnails and cancel any pending background decodes."""
        self._generation += 1

        if self._pending:
            _get_worker_pool().cancel_jobs(list(self._pending.values()))
            self._pending.clear()

        self._frame_requests.clear()
        self._frame_all_keys.clear()

        with self._completed_lock:
            self._completed.clear()

        if self._drain_after_id is not None:
            with suppress(tk.TclError):
                self._master.after_cancel(self._drain_after_id)
            self._drain_after_id = None

        self._cache.clear()
        self._broken_cache.clear()

    def close(self) -> None:
        """Stop all timers, drop queued work, and prevent future callbacks after widget destruction."""
        self._closed = True
        self._on_ready = None
        self._active_frame_keys = None
        self.clear()

    def get_thumbnail(
        self,
        path: str | Path,
        box_w: int,
        box_h: int,
        *,
        priority: int = PRIORITY_VISIBLE,
        enqueue: bool = True,
    ) -> ImageTk.PhotoImage | None:
        """Return a cached thumbnail fitting (box_w, box_h) immediately, or None while loading.

        When enqueue is True, uncached images are scheduled for background decoding.
        """
        if self._closed or box_w <= 0 or box_h <= 0:
            return None

        file_path = Path(path)
        cache_key: CacheKey = (file_path.as_posix(), box_w, box_h)
        if self._in_frame:
            self._frame_all_keys.append((priority, cache_key))

        if cache_key in self._cache:
            self._cache.move_to_end(cache_key)
            cached = self._cache[cache_key]
            if cached is _MISSING:
                return self._get_broken_thumbnail(box_w, box_h)
            return cached  # type: ignore[return-value]

        if not enqueue:
            return None

        if self._in_frame:
            existing_req = self._frame_requests.get(cache_key)
            if existing_req is None:
                self._frame_requests[cache_key] = (file_path, box_w, box_h, priority)
            elif priority < existing_req[3]:
                self._frame_requests[cache_key] = (file_path, box_w, box_h, priority)
            return None

        self._active_frame_keys = None
        existing = self._pending.get(cache_key)
        cancel_list: list[_DecodeJob] | None = None
        if existing is not None:
            if not existing.started and priority < existing.priority:
                cancel_list = [existing]
            else:
                self._ensure_drain_scheduled()
                return None

        job = _DecodeJob(
            cache_ref=weakref.ref(self),
            generation=self._generation,
            cache_key=cache_key,
            file_path=file_path,
            box_w=box_w,
            box_h=box_h,
            priority=priority,
        )
        self._pending[cache_key] = job
        _get_worker_pool().submit_batch([job], cancel_list)
        self._ensure_drain_scheduled()
        return None

    def _enqueue_completed(
        self,
        generation: int,
        cache_key: CacheKey,
        pil_image: Image.Image | None,
    ) -> None:
        """Store a decoded Pillow image for the next UI-thread flush (never touches Tkinter)."""
        with self._completed_lock:
            if not self._closed and generation == self._generation:
                self._completed.append((generation, cache_key, pil_image))

    def _ensure_drain_scheduled(self) -> None:
        """Schedule a batched UI-thread flush if one is not already queued."""
        if self._closed or self._drain_after_id is not None:
            return
        with suppress(tk.TclError):
            self._drain_after_id = self._master.after(_FLUSH_INTERVAL_MS, self._drain_completed)

    def _drain_completed(self) -> None:
        """Convert finished Pillow images into PhotoImages on the main UI thread and repaint once."""
        self._drain_after_id = None
        if self._closed:
            with self._completed_lock:
                self._completed.clear()
            return

        with self._completed_lock:
            if self._completed:
                batch = list(self._completed)
                self._completed.clear()
            else:
                batch = []

        should_redraw = False
        for generation, cache_key, pil_image in batch:
            if generation != self._generation:
                continue

            pending_job = self._pending.get(cache_key)
            if pending_job is not None and pending_job.generation == generation:
                self._pending.pop(cache_key, None)

            if pil_image is None:
                self._cache[cache_key] = _MISSING
            else:
                try:
                    photo = ImageTk.PhotoImage(pil_image, master=self._master)
                except tk.TclError:
                    self.close()
                    return
                self._cache[cache_key] = photo

            self._cache.move_to_end(cache_key)
            while len(self._cache) > self._max_size:
                self._cache.popitem(last=False)

            self._load_count += 1
            if self._active_frame_keys is None or cache_key in self._active_frame_keys:
                should_redraw = True

        with self._completed_lock:
            has_completed = bool(self._completed)
        if self._pending or has_completed:
            self._ensure_drain_scheduled()

        if should_redraw and self._on_ready is not None and not self._closed:
            self._on_ready()

    def _get_broken_thumbnail(self, box_w: int, box_h: int) -> ImageTk.PhotoImage | None:
        """Return a cached placeholder PhotoImage for missing or unreadable image files."""
        size_key = (box_w, box_h)
        cached = self._broken_cache.get(size_key)
        if cached is not None:
            return cached

        photo: ImageTk.PhotoImage | None = None
        icon_path = _resolve_broken_icon_path()
        if icon_path is not None:
            pil_image = _decode_image_to_pil(icon_path, box_w, box_h)
            if pil_image is not None:
                try:
                    photo = ImageTk.PhotoImage(pil_image, master=self._master)
                except tk.TclError:
                    return None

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
