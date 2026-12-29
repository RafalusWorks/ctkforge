"""Global constants and layout thresholds for CTkGallery."""

from typing import Final

# Event state modifier bitmasks in Tkinter
TK_SHIFT_MASK: Final[int] = 0x0001
TK_CONTROL_MASK: Final[int] = 0x0004

# Dimension and layout defaults
DEFAULT_GALLERY_WIDTH: Final[int] = 600
DEFAULT_GALLERY_HEIGHT: Final[int] = 400
DEFAULT_CARD_WIDTH: Final[int] = 180
DEFAULT_CARD_HEIGHT: Final[int] = 170
DEFAULT_CARD_GAP: Final[int] = 15
MIN_CARD_WIDTH: Final[int] = 60
MIN_CARD_HEIGHT: Final[int] = 60
DEFAULT_BORDER_SPACING: Final[int] = 5
DEFAULT_OVERSCAN_ROWS: Final[int] = 3
DEFAULT_FONT_SIZE: Final[int] = 13

# Mousewheel step constants
MOUSEWHEEL_BASE_DELTA: Final[int] = 120
MOUSEWHEEL_ROW_FRACTION: Final[int] = 3

# Focus indicator ring style
FOCUS_RING_DASH: Final[tuple[int, int]] = (2, 2)

__all__ = [
    "DEFAULT_BORDER_SPACING",
    "DEFAULT_CARD_GAP",
    "DEFAULT_CARD_HEIGHT",
    "DEFAULT_CARD_WIDTH",
    "DEFAULT_FONT_SIZE",
    "DEFAULT_GALLERY_HEIGHT",
    "DEFAULT_GALLERY_WIDTH",
    "DEFAULT_OVERSCAN_ROWS",
    "FOCUS_RING_DASH",
    "MIN_CARD_HEIGHT",
    "MIN_CARD_WIDTH",
    "MOUSEWHEEL_BASE_DELTA",
    "MOUSEWHEEL_ROW_FRACTION",
    "TK_CONTROL_MASK",
    "TK_SHIFT_MASK",
]
