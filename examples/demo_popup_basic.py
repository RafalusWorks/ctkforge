"""Basic demo for CTkPopup. Just a simple window, a button, and a popup.


Author: Rafalus
Repository: https://github.com/RafalusWorks/ctkforge

"""

from __future__ import annotations

import customtkinter as ctk

from ctkforge import CTkPopup


def show_popup(parent: ctk.CTk) -> bool:
    """Open a modal confirmation popup and return user choice."""
    popup = CTkPopup(
        master=parent,
        title="Curiosity Alert",
        text="You clicked the button!\n\nDo you want to proceed with this action?",
        preset="question",
        sound=True,
    )
    # .wait() blocks until the user clicks a button or dismisses the window
    return popup.wait() == "yes"


def main() -> None:
    """Launch the basic CTkPopup demo window."""
    # --- 1. Window & State ---
    # Set up the main window, starting dimensions, and theme.
    ctk.set_appearance_mode("Dark")
    ctk.set_default_color_theme("blue")

    app = ctk.CTk()
    app.title("CTkPopup - Basic Demo")
    app.geometry("440x220")
    app.minsize(380, 180)

    # --- 2. Callbacks & Helpers ---
    # Functions triggered by the popup button and window close button.
    def on_button_click() -> None:
        """Open the confirmation popup and display the chosen result."""
        user_agreed = show_popup(parent=app)

        if user_agreed:
            status_label.configure(
                text="Result: You clicked Yes!",
                text_color="#34D399",
            )
        else:
            status_label.configure(
                text="Result: You clicked No or closed the dialog.",
                text_color="#F87171",
            )

    def on_closing() -> None:
        """Stop the event loop immediately and destroy window resources."""
        app.quit()
        app.destroy()

    # --- 3. Main Content Area (Title, Button & Status Readout) ---
    # Widgets listed in exact top-to-bottom screen order.
    title_label = ctk.CTkLabel(
        app,
        text="CTkPopup Basic Demo",
        font=ctk.CTkFont(size=18, weight="bold"),
    )
    title_label.pack(pady=(24, 8))

    btn = ctk.CTkButton(
        app,
        text="Open Popup",
        font=ctk.CTkFont(size=14, weight="bold"),
        height=40,
        command=on_button_click,
    )
    btn.pack(pady=10, padx=40, fill="x")

    status_label = ctk.CTkLabel(
        app,
        text="Click the button to open the popup",
        font=ctk.CTkFont(size=12),
        text_color="gray70",
    )
    status_label.pack(pady=(4, 20))

    # --- 4. Initial State & Event Loop ---
    app.protocol("WM_DELETE_WINDOW", on_closing)
    app.mainloop()


if __name__ == "__main__":
    main()
