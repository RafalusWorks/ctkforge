"""Comprehensive automated test suite for CTkPopup."""

from __future__ import annotations

import tkinter as tk
from typing import Any

import customtkinter as ctk
import pytest

from ctkforge import CTkPopup


def run_popup_test_suite(root: ctk.CTk) -> None:
    """Execute automated tests verifying CTkPopup CustomTkinter convention compliance."""

    def step() -> None:
        root.update()

    # 1. Verification of CTk Naming Convention: 'text' parameter and .cget()
    step()
    popup = CTkPopup(
        master=root,
        title="Verification Dialog",
        text="Initial text prompt",
        preset="info",
    )
    root.update()
    assert popup.cget("text") == "Initial text prompt", f"[1/10 Failed] text is {popup.cget('text')}"
    with pytest.raises(tk.TclError):
        popup.cget("message")
    assert popup.cget("title") == "Verification Dialog", f"[1/10 Failed] title is {popup.cget('title')}"
    assert popup.cget("preset") == "info", f"[1/10 Failed] preset is {popup.cget('preset')}"
    print("[1/10] CTk Standard 'text' parameter and .cget() inspection: PASSED")

    # 2. No arbitrary property setters / getters on widget
    step()
    assert not hasattr(type(popup), "height") or not isinstance(getattr(type(popup), "height", None), property), (
        "[2/10 Failed] CTkPopup should not expose height property"
    )
    assert not hasattr(type(popup), "text") or not isinstance(getattr(type(popup), "text", None), property), (
        "[2/10 Failed] CTkPopup should not expose text property"
    )
    print("[2/10] Clean CTk encapsulation (no arbitrary property getters/setters): PASSED")

    # 3. Dynamic .configure(text=...) updates
    step()
    popup.configure(text="Updated short prompt text")
    root.update()
    assert popup.cget("text") == "Updated short prompt text", "[3/10 Failed] .configure(text=...) failed"
    print("[3/10] Dynamic .configure(text=...): PASSED")

    # 4. Dynamic .configure(title=...) updates
    step()
    popup.configure(title="New Title Header")
    root.update()
    assert "New Title Header" in popup.cget("title"), "[4/10 Failed] .configure(title=...) failed"
    print("[4/10] Dynamic .configure(title=...): PASSED")

    # 5. Styling options via .configure() (border_width, border_color, fg_color)
    step()
    popup.configure(border_width=3, border_color="#10B981", fg_color="#1E293B")
    root.update()
    assert popup.cget("border_width") == 3, "[5/10 Failed] border_width not updated"
    assert popup.cget("border_color") == "#10B981", "[5/10 Failed] border_color not updated"
    assert popup.cget("fg_color") == "#1E293B", "[5/10 Failed] fg_color not updated"
    print("[5/10] Styling options via .configure(): PASSED")

    # 6. Automatic upgrade from CTkLabel to CTkTextbox on long text
    step()
    long_traceback = "Traceback (most recent call last):\n" + "\n".join(
        [f"  File 'module_{i}.py', line {i * 10}, in func_{i}" for i in range(25)]
    )
    popup.configure(text=long_traceback)
    root.update()
    assert popup._message_textbox is not None, "[6/10 Failed] Expected switch to CTkTextbox for long text"
    assert popup._message_label is None, "[6/10 Failed] Expected CTkLabel to be destroyed"
    print("[6/10] Dynamic transition to CTkTextbox for tall text: PASSED")

    # 7. Automatic downgrade from CTkTextbox back to CTkLabel on short text
    step()
    popup.configure(text="Back to brief message")
    root.update()
    assert popup._message_label is not None, "[7/10 Failed] Expected switch back to CTkLabel for short text"
    assert popup._message_textbox is None, "[7/10 Failed] Expected CTkTextbox to be destroyed"
    print("[7/10] Dynamic transition back to CTkLabel for brief text: PASSED")

    # 8. Dynamic reconfiguration of action buttons
    step()
    popup.configure(
        buttons=[
            {"text": "Confirm", "value": "confirmed", "role": "primary"},
            {"text": "Abort", "value": "aborted", "role": "cancel"},
        ]
    )
    root.update()
    assert len(popup._action_buttons) == 2, f"[8/10 Failed] Expected 2 action buttons, got {len(popup._action_buttons)}"
    print("[8/10] Dynamic button reconfiguration via .configure(buttons=...): PASSED")

    # 9. Button click execution and Courier Rule cleanup
    step()
    popup._on_button_click("confirmed")
    root.update()
    assert popup.wait() == "confirmed", f"[9/10 Failed] Expected 'confirmed', got {popup.wait()}"
    print("[9/10] Button execution and .wait() result retrieval: PASSED")

    # 10. on_close callback lifecycle and keyboard escape
    step()
    callback_result: list[Any] = []
    cb_popup = CTkPopup(
        master=root,
        title="Callback Test",
        text="Pressing escape should trigger cancel",
        buttons=["OK", "Cancel"],
        on_close=lambda res: callback_result.append(res),
    )
    root.update()
    cb_popup._on_cancel()
    root.update()
    assert callback_result == [cb_popup.cget("cancel_value")], f"[10/11 Failed] Callback received {callback_result}"
    print("[10/11] on_close callback and cancel protocol: PASSED")

    # 11. Presets return values use standardized lowercase tokens
    step()
    expected_presets = {
        "info": {"buttons": [("OK", "ok")], "default": "ok", "cancel": "ok"},
        "warning": {"buttons": [("OK", "ok"), ("Cancel", "cancel")], "default": "ok", "cancel": "cancel"},
        "error": {"buttons": [("OK", "ok")], "default": "ok", "cancel": "ok"},
        "question": {"buttons": [("Yes", "yes"), ("No", "no")], "default": "yes", "cancel": "no"},
        "success": {"buttons": [("OK", "ok")], "default": "ok", "cancel": "ok"},
    }
    for preset_name, spec in expected_presets.items():
        preset_cfg = CTkPopup.PRESETS[preset_name]
        actual_buttons = [(b["text"], b["value"]) for b in preset_cfg["buttons"]]
        assert actual_buttons == spec["buttons"], (
            f"[11/11 Failed] {preset_name} buttons expected {spec['buttons']}, got {actual_buttons}"
        )
        assert preset_cfg["default_value"] == spec["default"], (
            f"[11/11 Failed] {preset_name} default_value expected {spec['default']}, got {preset_cfg['default_value']}"
        )
        assert preset_cfg["cancel_value"] == spec["cancel"], (
            f"[11/11 Failed] {preset_name} cancel_value expected {spec['cancel']}, got {preset_cfg['cancel_value']}"
        )
        # Verify live Escape / window 'X' cancellation behavior
        live_popup = CTkPopup(master=root, text=f"Testing {preset_name}", preset=preset_name)
        root.update()
        live_popup._on_cancel()
        root.update()
        assert live_popup.wait() == spec["cancel"], (
            f"[11/11 Failed] {preset_name} _on_cancel expected {spec['cancel']}, got {live_popup.wait()}"
        )
    print("[11/11] Standardized lowercase preset return tokens & defaults (including Escape/X dismissal): PASSED")

    # 12. .configure(preset=...) preserves explicit sibling overrides (title, buttons)
    step()
    override_popup = CTkPopup(master=root, title="Initial", text="Uploading...", preset="info")
    root.update()
    override_popup.configure(
        text="Upload complete!",
        title="Finished",
        preset="success",
        buttons=["OK"],
    )
    root.update()
    assert override_popup.cget("title") == "Finished", (
        f"[12/13 Failed] Expected title 'Finished', got {override_popup.cget('title')}"
    )
    assert override_popup.cget("buttons") == ["OK"], (
        f"[12/13 Failed] Expected buttons ['OK'], got {override_popup.cget('buttons')}"
    )
    assert override_popup.cget("default_value") == "OK", (
        f"[12/13 Failed] Expected default_value 'OK', got {override_popup.cget('default_value')}"
    )
    assert override_popup.cget("cancel_value") == "OK", (
        f"[12/13 Failed] Expected cancel_value 'OK', got {override_popup.cget('cancel_value')}"
    )
    override_popup._on_cancel()
    print("[12/13] .configure(preset=...) preserves explicit overrides: PASSED")

    # 13. .configure(buttons=...) re-resolves default_value and cancel_value
    step()
    rebind_popup = CTkPopup(master=root, text="Choose action", preset="info")
    root.update()
    rebind_popup.configure(buttons=["Save", "Discard"])
    root.update()
    assert rebind_popup.cget("default_value") == "Save", (
        f"[13/13 Failed] Expected default_value 'Save', got {rebind_popup.cget('default_value')}"
    )
    assert rebind_popup.cget("cancel_value") == "Discard", (
        f"[13/13 Failed] Expected cancel_value 'Discard', got {rebind_popup.cget('cancel_value')}"
    )
    rebind_popup._on_cancel()
    print("[13/13] .configure(buttons=...) re-resolves keyboard defaults: PASSED")

    # 14. Explicit preset separation, validation, and 2-tuple role parity
    icon_only = CTkPopup(master=root, text="Icon only", icon="warning")
    root.update()
    assert icon_only.cget("preset") is None
    assert icon_only.cget("title") == "Alert"
    assert icon_only.cget("default_value") == "ok"
    icon_only.configure(icon="error")
    root.update()
    assert icon_only.cget("preset") is None
    assert icon_only.cget("title") == "Alert"
    assert icon_only.cget("buttons") is None
    with pytest.raises(ValueError, match="Unknown preset"):
        icon_only.configure(preset="bogus")
    icon_only._on_cancel()

    tuple_popup = CTkPopup(master=root, text="Yes or No?", buttons=[("Yes", True), ("No", False)])
    root.update()
    assert tuple_popup.cget("default_value") is True
    assert tuple_popup.cget("cancel_value") is False
    tuple_popup._on_cancel()

    with pytest.raises(ValueError, match="Unknown preset"):
        CTkPopup(master=root, text="Bad", preset="bogus")

    with pytest.raises(ValueError, match="Invalid button role"):
        CTkPopup(master=root, text="Bad", buttons=[{"text": "Go", "value": 1, "role": "danger"}])


def run_headless_tests() -> None:
    """Run test suite headlessly without opening persistent windows."""
    ctk.set_appearance_mode("Dark")
    root = ctk.CTk()
    root.geometry("400x300")
    root.withdraw()
    root.update()

    print("Running automated sanity tests for CTkPopup (headless)...")
    run_popup_test_suite(root)
    root.destroy()
    print("All automated checks (13/13) passed successfully!")


def test_ctkpopup() -> None:
    """Entry point for automated pytest test runner discovery."""
    run_headless_tests()


if __name__ == "__main__":
    run_headless_tests()
