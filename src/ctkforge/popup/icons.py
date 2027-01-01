"""Internal icon loading and fallback helpers for CTkPopup."""

import sys
from pathlib import Path
from typing import Any

import customtkinter as ctk
from PIL import Image

from ctkforge.resources import resource_path

from .constants import ICON_DISPLAY_SIZE, PRESETS

__all__: list[str] = []


def load_image_as_ctk(
    image_path: Path,
    display_size: tuple[int, int] = ICON_DISPLAY_SIZE,
) -> ctk.CTkImage:
    """Open an image file with Pillow and wrap it into a DPI-aware CTkImage.

    Copies the image before closing the file so Pillow releases the handle,
    and leaves downscaling to CustomTkinter for sharp rendering at any DPI.

    Raises:
        OSError: If the image file cannot be opened or decoded.
    """
    with Image.open(image_path) as img:
        pil_img = img.copy()
    return ctk.CTkImage(light_image=pil_img, dark_image=pil_img, size=display_size)


def load_stock_icon(
    icon_name: str,
    display_size: tuple[int, int] = ICON_DISPLAY_SIZE,
) -> ctk.CTkImage | None:
    """Load a bundled stock icon from ``popup/icons/``, or return None if missing.

    Accepts names with or without the ``.png`` extension (for example, ``"warning"``).
    """
    filename = icon_name if icon_name.endswith(".png") else f"{icon_name}.png"

    # 1. Direct package location (works anywhere the package is installed)
    local_path = Path(__file__).parent / "icons" / filename

    # 2. If not found locally, route through resource_path for PyInstaller bundles
    target = local_path if local_path.is_file() else resource_path(f"icons/{filename}")

    if target and target.is_file():
        return load_image_as_ctk(target, display_size)

    return None


def resolve_icon(
    icon_input: Any,
    preset_name: str | None = None,
    display_size: tuple[int, int] = ICON_DISPLAY_SIZE,
) -> ctk.CTkImage | None:
    """Resolve an icon input to a CTkImage, or return None if no icon applies.

    Checks existing ``CTkImage`` objects, preset names in ``PRESETS``, and file
    paths (including ``resource_path``). If a custom icon cannot be loaded, prints
    a warning to ``sys.stderr`` and falls back to the active preset's stock icon.
    """
    if icon_input is None:
        if preset_name and preset_name in PRESETS:
            stock_name = PRESETS[preset_name].get("icon", preset_name)
            return load_stock_icon(stock_name, display_size)
        return None

    if isinstance(icon_input, ctk.CTkImage):
        return icon_input

    if isinstance(icon_input, str) and icon_input in PRESETS:
        stock_name = PRESETS[icon_input].get("icon", icon_input)
        stock_img = load_stock_icon(stock_name, display_size)
        if stock_img is not None:
            return stock_img

    if isinstance(icon_input, (str, Path)):
        path_candidate = Path(icon_input)
        resolved_file = path_candidate if path_candidate.is_file() else resource_path(str(icon_input))
        if resolved_file is not None and resolved_file.is_file():
            try:
                return load_image_as_ctk(resolved_file, display_size)
            except (OSError, ValueError) as e:
                print(
                    f"[CTkPopup Warning]: Error reading icon file '{resolved_file}': {e}",
                    file=sys.stderr,
                )

    print(
        f"[CTkPopup Warning]: Custom icon '{icon_input}' could not be resolved. Falling back to preset stock icon.",
        file=sys.stderr,
    )

    if preset_name and preset_name in PRESETS:
        stock_name = PRESETS[preset_name].get("icon", preset_name)
        return load_stock_icon(stock_name, display_size)

    return None
