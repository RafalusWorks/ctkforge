# CustomTkinter Popup Messagebox (CTkPopup)

A modern, DPI-aware modal dialog and alert popup for CustomTkinter with semantic button roles, automatic scrolling for long messages, and preset themes.

<img width="780" height="476" alt="CustomTkinter popup messagebox (CTkPopup) demo showing preset themes, button roles, and scrolling" src="https://github.com/user-attachments/assets/16a2ac7f-1615-42cc-8483-47b262e889e6" />


> For practical recipes and usage walkthroughs, see the [CTkPopup User Guide](popup_user_guide.md).

---

## Table of Contents
1. [Quickstart](#1-quickstart)
2. [Arguments](#2-arguments)
   - [Constructor Signature](#constructor-signature)
   - [Container & Dimensions](#container--dimensions)
   - [Content & Presets](#content--presets)
   - [Button Configuration](#button-configuration)
   - [Appearance & Typography](#appearance--typography)
   - [Interaction & Lifecycle](#interaction--lifecycle)
3. [Methods](#3-methods)
4. [Class Attributes](#4-class-attributes)

---

## 1. Quickstart

```python
import customtkinter as ctk

from ctkforge import CTkPopup

app = ctk.CTk()
app.geometry("400x240")
app.title("CTkPopup Demo")


def show_confirm() -> None:
    popup = CTkPopup(
        master=app,
        title="Confirm Deletion",
        text="Are you sure you want to delete this record? This action cannot be undone.",
        preset="warning",
        buttons=[
            {"text": "Delete", "value": "delete", "role": "destructive"},
            {"text": "Cancel", "value": "cancel", "role": "cancel"},
        ],
        default_value="cancel",
    )
    choice = popup.wait()
    print(f"User choice: {choice}")


btn = ctk.CTkButton(app, text="Delete Item", command=show_confirm)
btn.pack(expand=True)

app.mainloop()
```

---

## 2. Arguments

### Constructor Signature

```python
CTkPopup(
    master: Any = None,
    title: str | None = None,
    text: str = "",
    icon: Any = None,
    buttons: Any = None,
    preset: str | None = None,
    default_value: Any = _SENTINEL,
    cancel_value: Any = _SENTINEL,
    on_close: Callable[[Any], None] | None = None,
    sound: bool = False,
    wraplength: int = 340,
    max_label_height: int = 300,
    width: int = 478,
    height: int | None = None,
    corner_radius: int = 12,
    border_width: int = 1,
    border_color: str | tuple[str, str] = ("gray80", "gray25"),
    fg_color: str | tuple[str, str] | None = None,
    text_color: str | tuple[str, str] | None = None,
    font: ctk.CTkFont | tuple[Any, ...] | None = None,
    **kwargs: Any,
)
```

Additional `**kwargs` are forwarded to `ctk.CTkToplevel`.

### Container & Dimensions

| Parameter | Type | Default | Description |
| :--- | :--- | :--- | :--- |
| `master` | `Any` | `None` | Parent window or frame (e.g. `ctk.CTk` or `ctk.CTkToplevel`). If `None`, centers directly on the user's primary monitor. |
| `width` | `int` | `478` | Minimum width of the popup window in logical pixels. |
| `height` | `int \| None` | `None` | Optional explicit fixed height in logical pixels. Defaults to natural content height. |
| `wraplength` | `int` | `340` | Text width in logical pixels before auto-wrapping lines. |
| `max_label_height` | `int` | `300` | Height threshold in logical pixels. Messages exceeding this switch to a copyable `CTkTextbox` (fixed `220` px height). |

### Content & Presets

| Parameter | Type | Default | Description |
| :--- | :--- | :--- | :--- |
| `title` | `str \| None` | `None` | Window title bar text. If omitted, uses the preset title (e.g. `"Warning"` or `"Confirm"`), or `"Alert"`. |
| `text` | `str` | `""` | The primary prompt or message to display. |
| `icon` | `ctk.CTkImage \| str \| Path \| None` | `None` | Stock icon name (`"info"`, `"warning"`, `"error"`, `"question"`, `"success"`), custom image file path, or pre-configured `ctk.CTkImage`. Only sets the icon — pass `preset=...` separately to apply a preset's title, buttons, and keyboard defaults. |
| `preset` | `str \| None` | `None` | Preset template name (`"info"`, `"warning"`, `"error"`, `"question"`, `"success"`). Preconfigures stock icon, default title, semantic button roles, and Enter/Escape return values. Raises `ValueError` for unknown preset names. |

### Button Configuration

| Parameter | Type | Default | Description |
| :--- | :--- | :--- | :--- |
| `buttons` | `list \| None` | `None` | Custom button definitions. Accepts strings (`["OK"]`), tuples (`[("Yes", True)]` or `[("Yes", True, "primary")]`), or dicts (`[{"text": "Proceed", "role": "primary"}]`). For 2-element string or tuple lists, the first button defaults to `"primary"` and the second to `"cancel"`; for 3+, first is `"primary"`, last is `"cancel"`, middle are `"normal"`. Unknown roles raise `ValueError`. If omitted, uses preset buttons, or a single `[ OK ]` button (`value="ok"`, `role="primary"`) when `preset` is also `None`. |
| `default_value` | `Any` | Auto | **Return value** triggered by `<Return>` (Enter) — must match the button's `"value"`, not its label text. Defaults to the preset's `default_value`, the first `primary` button value, or the first button's value if none is `primary`. |
| `cancel_value` | `Any` | Auto | **Return value** triggered by `<Escape>` or the window close (`X`) button — must match the button's `"value"`, not its label text. Defaults to the preset's `cancel_value`, the first `cancel` role button value, the sole button's value for single-button dialogs, or `None` when 2+ buttons have no `cancel` role. |

#### Button Dictionary Specification

When configuring buttons via full dictionaries (`buttons=[{...}]`), the following keys are supported:

| Key | Type | Default | Description | Sample |
| :--- | :--- | :--- | :--- | :--- |
| `text` | `str` | `"OK"` | Label text displayed on the button surface. | `"text": "Proceed"` |
| `value` | `Any` | Same as `text` | Semantic value returned by `popup.wait()` when clicked. | `"value": "proceed"` |
| `role` | `str` | `"normal"` | Semantic styling role (`"primary"`, `"cancel"`, `"destructive"`, `"normal"`). Raises `ValueError` for unknown roles. | `"role": "primary"` |
| `fg_color` | `str \| tuple` | Role default | Optional custom button surface color (hex string or `(light, dark)` theme tuple). | `"fg_color": "#2FA572"` |
| `hover_color` | `str \| tuple` | Role default | Optional custom mouse-hover color. | `"hover_color": "#107C41"` |
| `text_color` | `str \| tuple` | Role default | Optional custom button text color. | `"text_color": "#FFFFFF"` |

### Appearance & Typography

| Parameter | Type | Default | Description |
| :--- | :--- | :--- | :--- |
| `corner_radius` | `int` | `12` | Corner roundness of the inner popup frame (inside `8` px outer padding) in logical pixels. |
| `border_width` | `int` | `1` | Outline border thickness of the inner popup frame in logical pixels. |
| `border_color` | `str \| tuple[str, str]` | `("gray80", "gray25")` | Outline border color of the inner popup frame (single hex or `(light, dark)` theme tuple). |
| `fg_color` | `str \| tuple[str, str] \| None` | `None` | Inner frame background fill color (hex string or `(light, dark)` theme tuple). |
| `text_color` | `str \| tuple[str, str] \| None` | `None` | Message text color (hex string or `(light, dark)` theme tuple). |
| `font` | `tuple[str, int] \| ctk.CTkFont \| None` | `None` | Optional custom font for body text. Defaults to size 13 for labels and `("Segoe UI", 12)` for scrollable textboxes. Messages exceeding `max_label_height` that contain `"Traceback"` use `("Consolas", 12)`, overriding `font`. |

### Interaction & Lifecycle

| Parameter | Type | Default | Description |
| :--- | :--- | :--- | :--- |
| `on_close` | `Callable[[Any], None] \| None` | `None` | Optional callback executed with the user's choice on the main Tk event loop after the dialog closes: `on_close(result)`. Skips `wait_window()` so caller code keeps running, while still calling `grab_set()` immediately (modal to the parent window). |
| `sound` | `bool` | `False` | When `True`, plays operating system alert bell once upon appearing (init only). |

---

## 3. Methods

All options can be updated dynamically via `.configure()` and queried via `.cget()`.

### Configuration & Inspection

#### `.configure(**kwargs) -> None`
Dynamically updates popup options (`text`, `title`, `preset`, `icon`, `buttons`, colors, dimensions). 
```python
popup.configure(text="Operation succeeded!", preset="success", border_color="#10B981")
```

#### `.cget(attribute_name: str) -> Any`
Reads an active popup configuration option (`"text"`, `"title"`, `"icon"`, `"preset"`, `"buttons"`, `"default_value"`, `"cancel_value"`, `"on_close"`, `"width"`, `"height"`, `"border_width"`, `"result"`, etc.). Note: `"buttons"` returns the raw input passed by the caller, and `"title"` includes the debug banner when debug mode is enabled.
```python
current_text = popup.cget("text")
current_preset = popup.cget("preset")
```

---

### Dialog Lifecycle & Retrieval

#### `.wait() -> Any`
Blocks execution modally (`grab_set()` + `wait_window()`) until the user dismisses the dialog, then returns the selected value. Grab release and window destruction happen when the dialog closes. Calling `.wait()` on an already-closed popup returns the stored result immediately.
```python
choice = popup.wait()
```

---

## 4. Class Attributes

Master templates and role palettes are exposed on the class for app-wide localization or theme overrides. Mutate keys in place rather than reassigning the dict attribute, so icon resolution continues to read the updated mapping:

```python
# Standard preset templates (title, icon, buttons, keyboard defaults):
presets = CTkPopup.PRESETS

# Semantic button role color palettes ('primary', 'destructive', 'cancel', 'normal'):
role_colors = CTkPopup.ROLE_COLORS
```
