"""Resolves colors, scaled fonts, and text alignment for CTkGallery cards."""

import tkinter.font as tkfont
from collections.abc import Callable, Mapping
from typing import Any, Final

import customtkinter as ctk

from ctkforge.gallery.constants import DEFAULT_FONT_SIZE
from ctkforge.thumbnail_cache import DEFAULT_LOADING_PLACEHOLDER_COLOR

__all__ = ["COLOR_OPTIONS", "FONT_OPTIONS", "STYLE_OPTIONS", "GalleryStyleResolver"]

COLOR_OPTIONS: Final[frozenset[str]] = frozenset(
    {
        "card_color",
        "card_border_color",
        "card_hover_color",
        "text_color",
        "selected_color",
        "selected_text_color",
    }
)
FONT_OPTIONS: Final[frozenset[str]] = frozenset({"font"})
STYLE_OPTIONS: Final[frozenset[str]] = COLOR_OPTIONS | FONT_OPTIONS | frozenset({"label_alignment"})

_VALID_ALIGNMENTS: Final[frozenset[str]] = frozenset({"left", "center", "right"})
_FONT_SHORTCUTS: Final[frozenset[str]] = frozenset({"bold", "italic", "bold italic", "bold_italic"})


class GalleryStyleResolver:
    """Owns gallery style settings and keeps ready-to-draw hex colors and fonts updated."""

    def __init__(
        self,
        *,
        options: Mapping[str, Any],
        default_border_color: str | tuple[str, str] | list[str],
        get_frame_color: Callable[[], Any],
        apply_font_scaling: Callable[[Any], Any],
    ) -> None:
        """Store initial style options and build the first resolved colors and font.

        Raises:
            ValueError: If label_alignment is not 'left', 'center', or 'right'.
        """
        self._default_border_color = default_border_color
        self._get_frame_color = get_frame_color
        self._apply_font_scaling = apply_font_scaling

        self._options: dict[str, Any] = {name: self._with_default(name, options.get(name)) for name in STYLE_OPTIONS}
        self._validate_label_alignment(self._options["label_alignment"])

        self._colors: dict[str, str] = {}
        self._scaled_font: Any = None
        self._font_obj: tkfont.Font | None = None

        self.update_colors()
        self.update_fonts()

    def get_option(self, name: str) -> Any:
        """Return the current raw value for a style option.

        Raises:
            KeyError: If name is not a known style option.
        """
        return self._options[name]

    def configure_options(self, options: Mapping[str, Any]) -> bool:
        """Apply new style options and return True if the label font changed.

        Setting an option to None resets it to its theme default, except
        card_hover_color where None turns hover highlighting off.
        Validates label_alignment before mutating any stored options.

        Raises:
            ValueError: If label_alignment is not 'left', 'center', or 'right'.
        """
        if "label_alignment" in options:
            self._validate_label_alignment(options["label_alignment"])

        for name, value in options.items():
            self._options[name] = self._with_default(name, value)

        if options.keys() & COLOR_OPTIONS:
            self.update_colors()

        font_changed = bool(options.keys() & FONT_OPTIONS)
        if font_changed:
            self.update_fonts()
        return font_changed

    @property
    def has_card_hover_color(self) -> bool:
        """Return whether an opt-in card hover color is currently configured."""
        return self._options["card_hover_color"] is not None

    @property
    def colors(self) -> dict[str, str]:
        """Return ready-to-draw hex colors keyed by role.

        Includes 'card_hover' only when card_hover_color is set.
        """
        return self._colors

    @property
    def label_alignment(self) -> str:
        """Return the active label alignment ('left', 'center', or 'right')."""
        return str(self._options["label_alignment"]).lower()

    @property
    def scaled_font(self) -> Any:
        """Return the scaled font descriptor for drawing labels onto the canvas."""
        return self._scaled_font

    @property
    def font_obj(self) -> tkfont.Font:
        """Return the measuring font object matching scaled_font."""
        if self._font_obj is None:
            self.update_fonts()
        assert self._font_obj is not None
        return self._font_obj

    @staticmethod
    def resolve_color(color: Any) -> str:
        """Convert a single color or light/dark pair into a plain hex string for Tk.

        Returns an empty string when color is None.
        """
        if color is None:
            return ""
        if isinstance(color, (tuple, list)):
            return str(color[1] if ctk.get_appearance_mode() == "Dark" else color[0])
        return str(color)

    def get_canvas_background(self) -> str:
        """Return the hex color the gallery canvas should use for its background.

        Falls back to the theme CTkFrame fg_color when the frame color is empty or 'transparent'.
        """
        canvas_bg = self.resolve_color(self._get_frame_color())
        if not canvas_bg or canvas_bg == "transparent":
            canvas_bg = self.resolve_color(ctk.ThemeManager.theme["CTkFrame"]["fg_color"])
        return canvas_bg

    def update_colors(self) -> None:
        """Rebuild ready-to-draw hex colors from current options and appearance mode."""
        opts = self._options
        self._colors = {
            "card_bg": self.resolve_color(opts["card_color"]),
            "card_border": self.resolve_color(opts["card_border_color"]),
            "text": self.resolve_color(opts["text_color"]),
            "selected_bg": self.resolve_color(opts["selected_color"]),
            "selected_text": self.resolve_color(opts["selected_text_color"]),
            "placeholder_bg": self.resolve_color(DEFAULT_LOADING_PLACEHOLDER_COLOR),
        }
        if opts["card_hover_color"] is not None:
            self._colors["card_hover"] = self.resolve_color(opts["card_hover_color"])

    def update_fonts(self) -> None:
        """Rebuild the scaled label font and its measuring font object."""
        raw_font = self._options["font"]
        resolved_font = self._resolve_font_descriptor(raw_font)
        self._scaled_font = self._apply_font_scaling(resolved_font)
        self._font_obj = tkfont.Font(font=self._scaled_font)

    def close(self) -> None:
        """Release Tk font objects on the UI thread before the widget is destroyed."""
        self._font_obj = None
        self._scaled_font = None
        self._options.clear()

    def _with_default(self, name: str, value: Any) -> Any:
        """Replace None with the matching theme default for style options that have one."""
        if value is not None:
            return value

        theme = ctk.ThemeManager.theme
        if name == "card_color":
            return theme["CTkFrame"].get("top_fg_color", theme["CTkFrame"]["fg_color"])
        if name == "card_border_color":
            return self._default_border_color
        if name == "text_color":
            return theme["CTkLabel"]["text_color"]
        if name == "selected_color":
            return theme["CTkButton"]["fg_color"]
        if name == "selected_text_color":
            return theme["CTkButton"]["text_color"]
        if name == "font":
            return ctk.CTkFont()
        if name == "label_alignment":
            return "center"
        return None

    @staticmethod
    def _validate_label_alignment(value: Any) -> None:
        if not isinstance(value, str) or value.lower() not in _VALID_ALIGNMENTS:
            raise ValueError(f"Invalid label_alignment value {value!r}; expected 'left', 'center', or 'right'")

    @staticmethod
    def _resolve_font_descriptor(raw_font: Any) -> Any:
        """Convert font shortcut strings like 'bold' into a concrete CTkFont."""
        if not isinstance(raw_font, str):
            return raw_font

        shortcut = raw_font.lower().strip()
        if shortcut not in _FONT_SHORTCUTS:
            return raw_font

        return ctk.CTkFont(
            family="TkDefaultFont",
            size=DEFAULT_FONT_SIZE,
            weight="bold" if "bold" in shortcut else "normal",
            slant="italic" if "italic" in shortcut else "roman",
        )
