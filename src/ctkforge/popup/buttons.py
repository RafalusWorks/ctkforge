"""Internal button normalization and styling helpers for CTkPopup."""

from collections.abc import Callable
from typing import Any

import customtkinter as ctk

from .constants import ROLE_COLORS

__all__: list[str] = []


def normalize_buttons(
    raw_buttons: Any,
    role_colors: dict[str, dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    """Turn shorthand button inputs into a standard list of button dicts.

    Each returned dict has ``text``, ``value``, and ``role`` keys (plus any
    per-button color overrides). Empty input falls back to a single OK button.
    See ``docs/popup.md`` for supported input formats and auto-role rules.

    Raises:
        ValueError: If a button specifies a role not in ``role_colors`` (or ``ROLE_COLORS``).
    """
    valid_roles = role_colors if role_colors is not None else ROLE_COLORS

    def _validate_role(role: str) -> str:
        if role not in valid_roles:
            expected = ", ".join(sorted(valid_roles))
            raise ValueError(f"Invalid button role {role!r}; expected one of: {expected}")
        return role

    def _default_role(index: int, total: int) -> str:
        if total == 1:
            return "primary"
        if total == 2:
            return "primary" if index == 0 else "cancel"
        if index == 0:
            return "primary"
        if index == total - 1:
            return "cancel"
        return "normal"

    if not raw_buttons:
        return [{"text": "OK", "value": "ok", "role": "primary"}]

    # Wrap a single button item in a list so callers do not have to
    if isinstance(raw_buttons, (str, dict, tuple)):
        raw_buttons = [raw_buttons]

    normalized: list[dict[str, Any]] = []
    total = len(raw_buttons)

    for index, item in enumerate(raw_buttons):
        if isinstance(item, dict):
            btn_text = str(item.get("text", "OK"))
            value = item.get("value", btn_text)
            role = _validate_role(str(item.get("role", "normal")))
            spec: dict[str, Any] = {"text": btn_text, "value": value, "role": role}

            for color_key in ("fg_color", "hover_color", "text_color"):
                if color_key in item:
                    spec[color_key] = item[color_key]

            normalized.append(spec)

        elif isinstance(item, tuple):
            if len(item) == 1:
                btn_text = str(item[0])
                value = btn_text
                role = _default_role(index, total)
            elif len(item) == 2:
                btn_text = str(item[0])
                value = item[1]
                role = _default_role(index, total)
            else:
                btn_text = str(item[0])
                value = item[1]
                role = _validate_role(str(item[2]))
            normalized.append({"text": btn_text, "value": value, "role": role})

        elif isinstance(item, str):
            btn_text = item
            value = item
            role = _default_role(index, total)
            normalized.append({"text": btn_text, "value": value, "role": role})

        else:
            btn_text = str(item)
            normalized.append({"text": btn_text, "value": item, "role": "normal"})

    return normalized


def create_button(
    master: Any,
    spec: dict[str, Any],
    on_click: Callable[[Any], None],
    role_colors: dict[str, dict[str, Any]] | None = None,
) -> ctk.CTkButton:
    """Create a styled CTkButton from a normalized button dict.

    Unknown roles fall back to ``"normal"`` styling. Per-button color keys in
    ``spec`` override the role palette, while ``None`` lets CustomTkinter use
    the active theme.
    """
    colors_map = role_colors or ROLE_COLORS
    role = spec.get("role", "normal")
    styling = colors_map.get(role, colors_map.get("normal", {}))

    kwargs: dict[str, Any] = {
        "text": spec.get("text", "OK"),
        "command": lambda: on_click(spec.get("value")),
        "height": 36,
        "corner_radius": 6,
    }

    # Only pass explicit colors if defined (None lets CTk inherit theme accent)
    if styling.get("fg_color") is not None:
        kwargs["fg_color"] = styling["fg_color"]
    if styling.get("hover_color") is not None:
        kwargs["hover_color"] = styling["hover_color"]
    if styling.get("text_color") is not None:
        kwargs["text_color"] = styling["text_color"]

    # Explicit per-button overrides take precedence
    for color_key in ("fg_color", "hover_color", "text_color"):
        if spec.get(color_key) is not None:
            kwargs[color_key] = spec[color_key]

    return ctk.CTkButton(master, **kwargs)
