"""Use TopSpin's application palette for the toolkit's Tk controls."""

from pathlib import Path
import re
from tkinter import ttk


# TopSpin property names, with light and dark defaults for absent values.
PALETTE = {
    "background": ("@background", "#eef1f5", "#25282e"),
    "field": ("@componentBackground", "#fcfdff", "#1d2025"),
    "foreground": ("@foreground", "#263346", "#e5e9ef"),
    "muted": ("@disabledForeground", "#647184", "#a0a9b6"),
    "button": ("@raised", "#e1e7ef", "#2e333b"),
    "edge": ("@edge", "#bec9d6", "#3d4550"),
    "focus": ("@hoverBorderColor", "#47749d", "#8699ae"),
    "selection": ("@selectionBackground", "#d3e3f2", "#344e66"),
    "selected_text": ("@selectionForeground", "#243447", "#e5e9ef"),
}


def load_palette(profile):
    """Read simple colors and aliases from the per-user LookAndFeel properties."""
    try:
        lines = profile.read_text(encoding="utf-8-sig").splitlines()
    except (OSError, UnicodeError):
        lines = []
    properties = {}
    for line in lines:
        key, sep, value = line.partition("=")
        if sep:
            properties[key.strip()] = value.strip().replace(r"\#", "#")

    def color(key, default):
        seen = set()
        while key in properties and key not in seen:
            seen.add(key)
            key = properties[key]
        return key if re.fullmatch(r"#[\da-fA-F]{6}", key, re.ASCII) else default

    dark = properties.get("@baseTheme", "").lower() in {"dark", "darcula"}
    return {name: color(key, dark_value if dark else light_value)
            for name, (key, light_value, dark_value) in PALETTE.items()}


def style_controls(root):
    profile = Path.home() / ".topspin1" / "prop" / "userdefined" / "LookAndFeel.properties"
    colors = load_palette(profile)
    style = ttk.Style(root)
    style.theme_use("clam")
    style.configure(".", background=colors["background"], foreground=colors["foreground"],
                    bordercolor=colors["edge"], lightcolor=colors["edge"], darkcolor=colors["edge"],
                    focuscolor=colors["focus"])
    style.configure("TButton", background=colors["button"], padding=(8, 4))
    style.map("TButton", background=[("disabled", colors["background"]), ("pressed", colors["selection"]),
                                     ("active", colors["selection"])],
              foreground=[("disabled", colors["muted"]), ("pressed", colors["selected_text"]),
                          ("active", colors["selected_text"])],
              bordercolor=[("focus", colors["focus"]), ("active", colors["focus"])])
    style.configure("Primary.TButton", background=colors["selection"], foreground=colors["selected_text"])
    style.configure("TCheckbutton", indicatorbackground=colors["field"], indicatorforeground=colors["foreground"])
    style.map("TCheckbutton", background=[("disabled", colors["background"]), ("active", colors["background"])],
              foreground=[("disabled", colors["muted"])],
              indicatorbackground=[("selected", colors["selection"])])
    for control in ("TEntry", "TCombobox"):
        style.configure(control, fieldbackground=colors["field"], insertcolor=colors["foreground"],
                        selectbackground=colors["selection"], selectforeground=colors["selected_text"],
                        arrowcolor=colors["foreground"])
        style.map(control, fieldbackground=[("readonly", colors["field"])],
                  bordercolor=[("focus", colors["focus"])])
    root.configure(background=colors["background"])
    for option, name in {"background": "field", "foreground": "foreground", "selectBackground": "selection",
                         "selectForeground": "selected_text", "highlightBackground": "edge",
                         "highlightColor": "focus"}.items():
        root.option_add(f"*Listbox.{option}", colors[name])
    # Matplotlib's Tk toolbar uses classic widgets and picks icon colors at creation.
    for control in ("Button", "Checkbutton"):
        for option, name in {"background": "button", "foreground": "foreground", "activeBackground": "selection",
                             "activeForeground": "selected_text", "highlightBackground": "background"}.items():
            root.option_add(f"*{control}.{option}", colors[name])
    root.option_add("*Checkbutton.selectColor", colors["selection"])
    root.option_add("*Frame.background", colors["background"])
    root.option_add("*Label.background", colors["background"])
    root.option_add("*Label.foreground", colors["foreground"])
    return colors["background"]
