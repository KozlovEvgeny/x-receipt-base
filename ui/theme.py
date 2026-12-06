"""Настройка светлой и тёмной визуальных тем и стилей ttk для X Receipt Base."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk
import tkinter.font as tkfont

THEME_NAMES = ("light", "dark")

THEME_LABELS = {
    "light": "Светлая",
    "dark": "Тёмная",
}

THEMES: dict[str, dict[str, str]] = {
    "light": {
        "bg": "#F4F5F7",
        "surface": "#FFFFFF",
        "surface_alt": "#F9FAFB",
        "input_bg": "#FFFFFF",
        "border": "#D8DDE6",
        "text": "#1C2128",
        "text_muted": "#5E6775",
        "accent": "#1B6B5A",
        "accent_hover": "#155447",
        "accent_soft": "#E3F1ED",
        "badge_sensor_bg": "#ECEFF4",
        "badge_sensor_fg": "#3B4453",
        "danger": "#B83A3A",
        "danger_hover": "#FBECEC",
        "danger_pressed": "#F5D6D6",
        "select_bg": "#DCEEE9",
        "select_fg": "#11221E",
        "group_fg": "#1B6B5A",
        "scrollbar_bg": "#C7CED9",
        "scrollbar_trough": "#EDF0F4",
    },
    "dark": {
        "bg": "#16191E",
        "surface": "#1F242B",
        "surface_alt": "#262C35",
        "input_bg": "#191D23",
        "border": "#363E4A",
        "text": "#E6EAF0",
        "text_muted": "#9AA4B2",
        "accent": "#2E9A82",
        "accent_hover": "#25826D",
        "accent_soft": "#1C3B34",
        "badge_sensor_bg": "#2D3440",
        "badge_sensor_fg": "#CBD3DF",
        "danger": "#E06C6C",
        "danger_hover": "#3A2326",
        "danger_pressed": "#4A2A2E",
        "select_bg": "#23473F",
        "select_fg": "#F0F5F3",
        "group_fg": "#5CC4AC",
        "scrollbar_bg": "#3D4654",
        "scrollbar_trough": "#191D23",
    },
}

PALETTE: dict[str, str] = dict(THEMES["light"])


def normalize_theme_name(name: str | None) -> str:
    """Возвращает корректное имя темы ('light' или 'dark')."""
    if name in THEMES:
        return name
    return "light"


def apply_theme(root: tk.Misc, theme_name: str = "light") -> ttk.Style:
    """Применяет светлую или тёмную тему на базе clam."""
    resolved = normalize_theme_name(theme_name)
    PALETTE.clear()
    PALETTE.update(THEMES[resolved])

    style = ttk.Style(root)
    if "clam" in style.theme_names():
        style.theme_use("clam")

    default_font = tkfont.nametofont("TkDefaultFont")
    family = default_font.actual("family")
    default_font.configure(size=10)
    tkfont.nametofont("TkTextFont").configure(family=family, size=10)

    root.configure(bg=PALETTE["bg"])

    # Стилизация выпадающего списка Combobox
    root.option_add("*TCombobox*Listbox.background", PALETTE["surface"])
    root.option_add("*TCombobox*Listbox.foreground", PALETTE["text"])
    root.option_add("*TCombobox*Listbox.selectBackground", PALETTE["select_bg"])
    root.option_add("*TCombobox*Listbox.selectForeground", PALETTE["select_fg"])

    style.configure(".", background=PALETTE["bg"], foreground=PALETTE["text"])
    style.configure("TFrame", background=PALETTE["bg"])
    style.configure("Card.TFrame", background=PALETTE["surface"])
    style.configure("Header.TFrame", background=PALETTE["surface"])

    style.configure("TSeparator", background=PALETTE["border"])

    style.configure(
        "TLabel",
        background=PALETTE["bg"],
        foreground=PALETTE["text"],
    )
    style.configure(
        "Card.TLabel",
        background=PALETTE["surface"],
        foreground=PALETTE["text"],
    )
    style.configure(
        "Muted.TLabel",
        background=PALETTE["bg"],
        foreground=PALETTE["text_muted"],
        font=(family, 9),
    )
    style.configure(
        "CardMuted.TLabel",
        background=PALETTE["surface"],
        foreground=PALETTE["text_muted"],
        font=(family, 9),
    )
    style.configure(
        "Title.TLabel",
        background=PALETTE["surface"],
        foreground=PALETTE["text"],
        font=(family, 15, "bold"),
    )
    style.configure(
        "SectionTitle.TLabel",
        background=PALETTE["surface"],
        foreground=PALETTE["text"],
        font=(family, 10, "bold"),
    )
    style.configure(
        "ParamName.TLabel",
        background=PALETTE["surface_alt"],
        foreground=PALETTE["text_muted"],
        font=(family, 9),
    )
    style.configure(
        "ParamValue.TLabel",
        background=PALETTE["surface_alt"],
        foreground=PALETTE["text"],
        font=(family, 10, "bold"),
    )
    style.configure(
        "BadgeSim.TLabel",
        background=PALETTE["accent_soft"],
        foreground=PALETTE["accent"],
        font=(family, 9, "bold"),
        padding=(8, 3),
    )
    style.configure(
        "BadgeSensor.TLabel",
        background=PALETTE["badge_sensor_bg"],
        foreground=PALETTE["badge_sensor_fg"],
        font=(family, 9, "bold"),
        padding=(8, 3),
    )

    style.configure(
        "TButton",
        background=PALETTE["surface_alt"],
        foreground=PALETTE["text"],
        bordercolor=PALETTE["border"],
        lightcolor=PALETTE["surface_alt"],
        darkcolor=PALETTE["border"],
        padding=(10, 5),
        focusthickness=1,
    )
    style.map(
        "TButton",
        background=[("active", PALETTE["surface"]), ("pressed", PALETTE["border"])],
        foreground=[("disabled", PALETTE["text_muted"])],
    )

    style.configure(
        "Accent.TButton",
        background=PALETTE["accent"],
        foreground="#FFFFFF",
        bordercolor=PALETTE["accent"],
        lightcolor=PALETTE["accent"],
        darkcolor=PALETTE["accent_hover"],
        font=(family, 10, "bold"),
        padding=(12, 5),
    )
    style.map(
        "Accent.TButton",
        background=[
            ("disabled", PALETTE["border"]),
            ("active", PALETTE["accent_hover"]),
            ("pressed", PALETTE["accent_hover"]),
        ],
        foreground=[("disabled", PALETTE["text_muted"])],
    )

    style.configure(
        "Danger.TButton",
        background=PALETTE["surface"],
        foreground=PALETTE["danger"],
        bordercolor=PALETTE["danger"],
        lightcolor=PALETTE["surface"],
        darkcolor=PALETTE["danger"],
        padding=(10, 5),
    )
    style.map(
        "Danger.TButton",
        background=[
            ("active", PALETTE["danger_hover"]),
            ("pressed", PALETTE["danger_pressed"]),
        ],
        foreground=[("disabled", PALETTE["text_muted"])],
    )

    style.configure(
        "TNotebook",
        background=PALETTE["bg"],
        borderwidth=0,
        tabmargins=(0, 4, 0, 0),
    )
    style.configure(
        "TNotebook.Tab",
        background=PALETTE["surface_alt"],
        foreground=PALETTE["text_muted"],
        bordercolor=PALETTE["border"],
        padding=(10, 6),
        font=(family, 9, "bold"),
    )
    style.map(
        "TNotebook.Tab",
        background=[("selected", PALETTE["surface"]), ("active", PALETTE["surface"])],
        foreground=[("selected", PALETTE["accent"]), ("active", PALETTE["text"])],
    )

    style.configure(
        "Recipe.Treeview",
        background=PALETTE["surface"],
        fieldbackground=PALETTE["surface"],
        foreground=PALETTE["text"],
        rowheight=27,
        borderwidth=0,
        font=(family, 10),
    )
    style.map(
        "Recipe.Treeview",
        background=[("selected", PALETTE["select_bg"])],
        foreground=[("selected", PALETTE["select_fg"])],
    )

    style.configure(
        "TEntry",
        fieldbackground=PALETTE["input_bg"],
        foreground=PALETTE["text"],
        insertcolor=PALETTE["text"],
        bordercolor=PALETTE["border"],
        lightcolor=PALETTE["border"],
        darkcolor=PALETTE["border"],
        selectbackground=PALETTE["select_bg"],
        selectforeground=PALETTE["select_fg"],
        padding=(6, 4),
    )
    style.configure(
        "TCombobox",
        fieldbackground=PALETTE["input_bg"],
        background=PALETTE["surface_alt"],
        foreground=PALETTE["text"],
        arrowcolor=PALETTE["text"],
        bordercolor=PALETTE["border"],
        lightcolor=PALETTE["border"],
        darkcolor=PALETTE["border"],
        selectbackground=PALETTE["select_bg"],
        selectforeground=PALETTE["select_fg"],
        padding=(5, 4),
    )
    style.map(
        "TCombobox",
        fieldbackground=[("readonly", PALETTE["input_bg"])],
        background=[("readonly", PALETTE["surface_alt"]), ("active", PALETTE["border"])],
        foreground=[("readonly", PALETTE["text"])],
        selectbackground=[("readonly", PALETTE["input_bg"])],
        selectforeground=[("readonly", PALETTE["text"])],
    )
    style.configure(
        "TCheckbutton",
        background=PALETTE["bg"],
        foreground=PALETTE["text"],
        indicatorcolor=PALETTE["input_bg"],
    )
    style.map(
        "TCheckbutton",
        background=[("active", PALETTE["bg"])],
        indicatorcolor=[("selected", PALETTE["accent"])],
    )

    style.configure(
        "TSpinbox",
        fieldbackground=PALETTE["input_bg"],
        background=PALETTE["surface_alt"],
        foreground=PALETTE["text"],
        arrowcolor=PALETTE["text"],
        bordercolor=PALETTE["border"],
        padding=(5, 4),
    )

    style.configure(
        "Vertical.TScrollbar",
        background=PALETTE["scrollbar_bg"],
        troughcolor=PALETTE["scrollbar_trough"],
        bordercolor=PALETTE["border"],
        arrowcolor=PALETTE["text_muted"],
    )
    style.map(
        "Vertical.TScrollbar",
        background=[("active", PALETTE["text_muted"])],
    )

    style.configure(
        "TLabelframe",
        background=PALETTE["surface"],
        bordercolor=PALETTE["border"],
    )
    style.configure(
        "TLabelframe.Label",
        background=PALETTE["surface"],
        foreground=PALETTE["text"],
        font=(family, 10, "bold"),
    )

    style.configure("TPanedwindow", background=PALETTE["bg"])
    style.configure("Sash", sashthickness=5, background=PALETTE["border"])

    return style
