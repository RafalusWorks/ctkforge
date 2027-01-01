"""Layout defaults, dialog presets, and button role colors for CTkPopup.

Shared presets and colors live here so apps can customize them in one place.
"""

from typing import Any

# fmt: off
# Layout dimensions and thresholds
MAX_LABEL_HEIGHT: int = 300
TEXTBOX_HEIGHT: int = 220
TEXTBOX_WIDTH_PADDING: int = 40
DEFAULT_POPUP_WIDTH: int = 478  # Baseline width (floor is ~355px for 2 buttons; ~478px fits full wrap 340 + icon 138)
DEFAULT_WRAPLENGTH: int = 340  # Maximum horizontal wrap boundary for text
ICON_DISPLAY_SIZE: tuple[int, int] = (64, 64)

# Layout padding tokens
POPUP_PADDING: int = 8
CONTENT_PADDING_X: int = 20
CONTENT_PADDING_Y: tuple[int, int] = (20, 16)
BUTTON_CONTAINER_PADDING_X: int = 20
BUTTON_CONTAINER_PADDING_BOTTOM: int = 18
BUTTON_SPACING: int = 5
ICON_PADDING_RIGHT: int = 18
ICON_PADDING_TOP: int = 4

# Styling and typography tokens
MESSAGE_FONT_SIZE: int = 13
TEXTBOX_FONT_SIZE: int = 12
DEFAULT_CORNER_RADIUS: int = 12
POPUP_BORDER_COLOR: tuple[str, str] = ("gray80", "gray25")
POPUP_BORDER_WIDTH: int = 1
# fmt: on

# Each color entry is a (light_mode, dark_mode) pair.
# "primary" uses None so CustomTkinter fills in the active theme's accent color automatically.
ROLE_COLORS: dict[str, dict[str, Any]] = {
    "primary": {
        "fg_color": None,
        "hover_color": None,
        "text_color": None,
    },
    "destructive": {
        "fg_color": ("#DC2626", "#EF4444"),
        "hover_color": ("#B91C1C", "#DC2626"),
        "text_color": ("#FFFFFF", "#FFFFFF"),
    },
    "cancel": {
        "fg_color": ("#E5E7EB", "#374151"),
        "hover_color": ("#D1D5DB", "#4B5563"),
        "text_color": ("#1F2937", "#F9FAFB"),
    },
    "normal": {
        "fg_color": ("#F3F4F6", "#1F2937"),
        "hover_color": ("#E5E7EB", "#374151"),
        "text_color": ("#374151", "#E5E7EB"),
    },
}

# Buttons follow Windows dialog order: primary action on the left, cancel on the right.
# See docs/popup.md for full preset details.
PRESETS: dict[str, dict[str, Any]] = {
    "info": {
        "title": "Information",
        "icon": "info",
        "buttons": [{"text": "OK", "value": "ok", "role": "primary"}],
        "default_value": "ok",
        "cancel_value": "ok",
    },
    "warning": {
        "title": "Warning",
        "icon": "warning",
        "buttons": [
            {"text": "OK", "value": "ok", "role": "primary"},
            {"text": "Cancel", "value": "cancel", "role": "cancel"},
        ],
        "default_value": "ok",
        "cancel_value": "cancel",
    },
    "error": {
        "title": "Error",
        "icon": "error",
        "buttons": [{"text": "OK", "value": "ok", "role": "destructive"}],
        "default_value": "ok",
        "cancel_value": "ok",
    },
    "question": {
        "title": "Confirm",
        "icon": "question",
        "buttons": [
            {"text": "Yes", "value": "yes", "role": "primary"},
            {"text": "No", "value": "no", "role": "cancel"},
        ],
        "default_value": "yes",
        "cancel_value": "no",
    },
    "success": {
        "title": "Success",
        "icon": "success",
        "buttons": [{"text": "OK", "value": "ok", "role": "primary"}],
        "default_value": "ok",
        "cancel_value": "ok",
    },
}

# Public customization tables (safe for application-wide customization).
# All other constants in this file are internal layout defaults subject to change.
__all__ = [
    "PRESETS",
    "ROLE_COLORS",
]
