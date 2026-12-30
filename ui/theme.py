"""Настройка светлой, тёмной и серой визуальных тем в стиле Just Photo Copier."""

from __future__ import annotations

import io
import itertools
import sys
import tkinter as tk
from tkinter import ttk
import tkinter.font as tkfont

THEME_NAMES = ("light", "dark", "gray")

THEME_LABELS = {
    "light": "Светлая",
    "dark": "Тёмная",
    "gray": "Серая",
}

LIGHT_PALETTE: dict[str, str] = {
    "bg": "#f4f6f9",
    "surface": "#ffffff",
    "surface_alt": "#eef1f6",
    "sidebar": "#eaedf2",
    "input_bg": "#ffffff",
    "entry_bg": "#ffffff",
    "border": "#d6dce6",
    "border_strong": "#bac3d2",
    "text": "#181d27",
    "text_muted": "#5e677a",
    "muted": "#5e677a",
    "accent": "#2563eb",
    "accent_hover": "#1d4ed8",
    "accent_soft": "#e8f0fe",
    "accent_fg": "#ffffff",
    "accent_text": "#1d4ed8",
    "control_bg": "#e6eaf0",
    "control_active": "#d8dee8",
    "disabled_bg": "#cbd5e1",
    "disabled_fg": "#94a3b8",
    "badge_sensor_bg": "#eef1f6",
    "badge_sensor_fg": "#374151",
    "badge_author_bg": "#fef3c7",
    "badge_author_fg": "#92400e",
    "danger": "#dc2626",
    "danger_active": "#b91c1c",
    "danger_hover": "#fee2e2",
    "danger_pressed": "#fecaca",
    "select_bg": "#e8f0fe",
    "select_fg": "#181d27",
    "group_fg": "#1d4ed8",
    "group_bg": "#f1f5fd",
    "curve_grid": "#dfe4ed",
    "curve_line": "#2563eb",
    "scrollbar_bg": "#bac3d2",
    "scrollbar_hover": "#8e99ad",
    "scrollbar_trough": "#ffffff",
}

DARK_PALETTE: dict[str, str] = {
    "bg": "#13161b",
    "surface": "#1c2028",
    "surface_alt": "#242933",
    "sidebar": "#171a21",
    "input_bg": "#15181f",
    "entry_bg": "#15181f",
    "border": "#2d3340",
    "border_strong": "#3e4657",
    "text": "#edf0f5",
    "text_muted": "#929cad",
    "muted": "#929cad",
    "accent": "#3b82f6",
    "accent_hover": "#2563eb",
    "accent_soft": "#1b3152",
    "accent_fg": "#ffffff",
    "accent_text": "#60a5fa",
    "control_bg": "#262b35",
    "control_active": "#323947",
    "disabled_bg": "#323845",
    "disabled_fg": "#6b7382",
    "badge_sensor_bg": "#242933",
    "badge_sensor_fg": "#cbd5e1",
    "badge_author_bg": "#332818",
    "badge_author_fg": "#fbbf24",
    "danger": "#ef4444",
    "danger_active": "#dc2626",
    "danger_hover": "#3b1d20",
    "danger_pressed": "#4f2327",
    "select_bg": "#1b3152",
    "select_fg": "#edf0f5",
    "group_fg": "#60a5fa",
    "group_bg": "#1e2636",
    "curve_grid": "#2d3340",
    "curve_line": "#3b82f6",
    "scrollbar_bg": "#3e4657",
    "scrollbar_hover": "#58637a",
    "scrollbar_trough": "#1c2028",
}

GRAY_PALETTE: dict[str, str] = {
    "bg": "#191919",
    "surface": "#232323",
    "surface_alt": "#2c2c2c",
    "sidebar": "#1e1e1e",
    "input_bg": "#1c1c1c",
    "entry_bg": "#1c1c1c",
    "border": "#363636",
    "border_strong": "#4c4c4c",
    "text": "#ececec",
    "text_muted": "#9e9e9e",
    "muted": "#9e9e9e",
    "accent": "#686868",
    "accent_hover": "#7a7a7a",
    "accent_soft": "#343434",
    "accent_fg": "#ffffff",
    "accent_text": "#f0f0f0",
    "control_bg": "#2f2f2f",
    "control_active": "#3d3d3d",
    "disabled_bg": "#383838",
    "disabled_fg": "#737373",
    "badge_sensor_bg": "#2c2c2c",
    "badge_sensor_fg": "#d4d4d4",
    "badge_author_bg": "#362e22",
    "badge_author_fg": "#e5c07b",
    "danger": "#ef4444",
    "danger_active": "#dc2626",
    "danger_hover": "#3a2020",
    "danger_pressed": "#4d2626",
    "select_bg": "#343434",
    "select_fg": "#ffffff",
    "group_fg": "#f0f0f0",
    "group_bg": "#292929",
    "curve_grid": "#383838",
    "curve_line": "#d4d4d4",
    "scrollbar_bg": "#4c4c4c",
    "scrollbar_hover": "#6b6b6b",
    "scrollbar_trough": "#232323",
}

THEMES: dict[str, dict[str, str]] = {
    "light": LIGHT_PALETTE,
    "dark": DARK_PALETTE,
    "gray": GRAY_PALETTE,
}

PALETTE: dict[str, str] = dict(LIGHT_PALETTE)
_ACTIVE_THEME: str = "light"
_UI_FONT_FAMILY: str | None = None
_MONO_FONT_FAMILY: str | None = None
_TTK_INDICATOR_REFS: dict[tuple[int, str], list[object]] = {}
_INTERP_SEQ = itertools.count(1)


def get_active_theme() -> str:
    """Возвращает текущую активную тему ('light', 'dark' или 'gray')."""
    return _ACTIVE_THEME


def is_dark_theme() -> bool:
    """Возвращает True для тёмной и серой тем."""
    return _ACTIVE_THEME in ("dark", "gray")


def normalize_theme_name(name: str | None) -> str:
    """Возвращает корректное имя темы ('light', 'dark' или 'gray')."""
    if name in THEMES:
        return name
    return "light"


def resolve_font_families(root: tk.Misc | None = None) -> tuple[str, str]:
    """Подбирает чистые современные шрифты интерфейса и моноширинного текста."""
    global _UI_FONT_FAMILY, _MONO_FONT_FAMILY
    if _UI_FONT_FAMILY is not None and _MONO_FONT_FAMILY is not None:
        return _UI_FONT_FAMILY, _MONO_FONT_FAMILY

    if sys.platform == "win32":
        ui_candidates = ("Segoe UI Variable Text", "Segoe UI", "Arial")
        mono_candidates = ("Cascadia Mono", "Consolas", "Courier New")
    elif sys.platform == "darwin":
        ui_candidates = ("SF Pro Text", "Helvetica Neue", "Helvetica")
        mono_candidates = ("SF Mono", "Menlo", "Monaco")
    else:
        ui_candidates = ("Inter", "Cantarell", "Noto Sans", "Ubuntu", "DejaVu Sans", "Sans")
        mono_candidates = ("JetBrains Mono", "Cascadia Mono", "Noto Sans Mono", "DejaVu Sans Mono", "Monospace")

    try:
        available = set(tkfont.families(root))
    except Exception:
        available = set()

    ui_fam = next((f for f in ui_candidates if f in available), ui_candidates[-1])
    mono_fam = next((f for f in mono_candidates if f in available), mono_candidates[-1])
    _UI_FONT_FAMILY = ui_fam
    _MONO_FONT_FAMILY = mono_fam
    return ui_fam, mono_fam


def ui_font(size: int = 10, weight: str = "normal") -> tuple[str, ...]:
    """Возвращает кортеж основного шрифта интерфейса."""
    fam = _UI_FONT_FAMILY or ("Segoe UI" if sys.platform == "win32" else "Sans")
    if weight and weight != "normal":
        return (fam, size, weight)
    return (fam, size)


def mono_font(size: int = 9, weight: str = "normal") -> tuple[str, ...]:
    """Возвращает кортеж моноширинного шрифта."""
    fam = _MONO_FONT_FAMILY or ("Consolas" if sys.platform == "win32" else "Monospace")
    if weight and weight != "normal":
        return (fam, size, weight)
    return (fam, size)


def _interp_token(widget: tk.Misc | None) -> int:
    root = widget._root() if (widget is not None and hasattr(widget, "_root")) else tk._default_root
    if root is None:
        return 0
    tok = getattr(root, "_xrb_interp_token", None)
    if tok is None:
        tok = next(_INTERP_SEQ)
        setattr(root, "_xrb_interp_token", tok)
    return int(tok)


def _hex_rgba(hex_c: str, alpha: int = 255) -> tuple[int, int, int, int]:
    s = hex_c.strip().lstrip("#")
    if len(s) != 6:
        return (128, 128, 128, alpha)
    return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16), alpha)


def _install_modern_ttk_indicators(style: ttk.Style, palette: dict[str, str]) -> None:
    """Заменяет стандартные чекбоксы clam на сглаженные индикаторы Pillow."""
    try:
        from PIL import Image, ImageDraw
    except Exception:
        return

    px = 15
    ss = 4
    s = px * ss
    master = getattr(style, "master", None) or tk._default_root
    interp_id = _interp_token(master)

    def _mk_chk(checked: bool, disabled: bool = False) -> tk.PhotoImage:
        img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        pad = ss
        rad = int(s * 0.24)
        if checked:
            fill = palette["disabled_bg"] if disabled else palette["accent"]
            d.rounded_rectangle((pad, pad, s - pad, s - pad), radius=rad, fill=_hex_rgba(fill))
            ck = palette["disabled_fg"] if disabled else palette["accent_fg"]
            d.line(
                [(int(s * 0.24), int(s * 0.52)), (int(s * 0.43), int(s * 0.72)), (int(s * 0.76), int(s * 0.30))],
                fill=_hex_rgba(ck),
                width=max(ss * 2, int(s * 0.13)),
                joint="curve",
            )
        else:
            fill = palette["surface_alt"] if disabled else palette["entry_bg"]
            bd = palette["border"] if disabled else palette["border_strong"]
            d.rounded_rectangle(
                (pad, pad, s - pad, s - pad),
                radius=rad,
                fill=_hex_rgba(fill),
                outline=_hex_rgba(bd),
                width=max(ss, int(ss * 1.4)),
            )
        buf = io.BytesIO()
        img.resize((px, px), Image.Resampling.LANCZOS).save(buf, format="PNG")
        return tk.PhotoImage(data=buf.getvalue(), master=master)

    cache_key = (interp_id, _ACTIVE_THEME)
    chk_el = f"XRBModernCheck_{_ACTIVE_THEME}"
    if cache_key not in _TTK_INDICATOR_REFS:
        stale = [k for k in _TTK_INDICATOR_REFS if k[0] != interp_id]
        for k in stale:
            _TTK_INDICATOR_REFS.pop(k, None)
        chk_off = _mk_chk(False)
        chk_on = _mk_chk(True)
        chk_off_d = _mk_chk(False, True)
        chk_on_d = _mk_chk(True, True)
        _TTK_INDICATOR_REFS[cache_key] = [chk_off, chk_on, chk_off_d, chk_on_d]
        try:
            style.element_create(
                chk_el,
                "image",
                chk_off,
                ("selected", "disabled", chk_on_d),
                ("disabled", chk_off_d),
                ("selected", chk_on),
                sticky="w",
            )
        except tk.TclError:
            pass

    for st_name in ("TCheckbutton", "Surface.TCheckbutton"):
        try:
            style.layout(
                st_name,
                [
                    (
                        "Checkbutton.padding",
                        {
                            "sticky": "nswe",
                            "children": [
                                (chk_el, {"side": "left", "sticky": ""}),
                                (
                                    "Checkbutton.focus",
                                    {
                                        "side": "left",
                                        "sticky": "w",
                                        "children": [("Checkbutton.label", {"sticky": "nswe"})],
                                    },
                                ),
                            ],
                        },
                    )
                ],
            )
        except tk.TclError:
            pass


def _configure_minimal_layouts(style: ttk.Style) -> None:
    """Убирает устаревшие стрелки скроллбаров и фокусные рамки вкладок."""
    try:
        style.layout(
            "Vertical.TScrollbar",
            [
                (
                    "Vertical.Scrollbar.trough",
                    {
                        "sticky": "ns",
                        "children": [
                            ("Vertical.Scrollbar.thumb", {"sticky": "nswe", "expand": 1})
                        ],
                    },
                )
            ],
        )
    except tk.TclError:
        pass

    try:
        style.layout(
            "TNotebook.Tab",
            [
                (
                    "Notebook.tab",
                    {
                        "sticky": "nswe",
                        "children": [
                            (
                                "Notebook.padding",
                                {
                                    "side": "top",
                                    "sticky": "nswe",
                                    "children": [
                                        ("Notebook.label", {"side": "top", "sticky": ""})
                                    ],
                                },
                            )
                        ],
                    },
                )
            ],
        )
    except tk.TclError:
        pass

    try:
        style.layout("Recipe.Treeview", [("Treeview.treearea", {"sticky": "nswe"})])
    except tk.TclError:
        pass


def apply_theme(root: tk.Misc, theme_name: str = "light") -> ttk.Style:
    """Применяет светлую, тёмную или серую тему в стиле Just Photo Copier."""
    global _ACTIVE_THEME
    resolved = normalize_theme_name(theme_name)
    _ACTIVE_THEME = resolved
    PALETTE.clear()
    PALETTE.update(THEMES[resolved])

    style = ttk.Style(root)
    if "clam" in style.theme_names():
        style.theme_use("clam")
    _configure_minimal_layouts(style)

    family, mono_fam = resolve_font_families(root)
    tkfont.nametofont("TkDefaultFont").configure(family=family, size=10)
    tkfont.nametofont("TkTextFont").configure(family=family, size=10)
    tkfont.nametofont("TkHeadingFont").configure(family=family, size=10, weight="bold")

    root.configure(bg=PALETTE["bg"])

    # Стилизация выпадающего списка Combobox
    root.option_add("*TCombobox*Listbox.background", PALETTE["surface"])
    root.option_add("*TCombobox*Listbox.foreground", PALETTE["text"])
    root.option_add("*TCombobox*Listbox.selectBackground", PALETTE["accent"])
    root.option_add("*TCombobox*Listbox.selectForeground", PALETTE["accent_fg"])
    root.option_add("*TCombobox*Listbox.font", ui_font(10))
    root.option_add("*TCombobox*Listbox.relief", "flat")
    root.option_add("*TCombobox*Listbox.borderWidth", 1)

    style.configure(
        ".",
        font=ui_font(10),
        background=PALETTE["bg"],
        foreground=PALETTE["text"],
        fieldbackground=PALETTE["entry_bg"],
        bordercolor=PALETTE["border"],
        darkcolor=PALETTE["border"],
        lightcolor=PALETTE["border"],
        troughcolor=PALETTE["bg"],
        focuscolor=PALETTE["accent"],
    )

    style.configure("TFrame", background=PALETTE["bg"])
    style.configure("Sidebar.TFrame", background=PALETTE["sidebar"])
    style.configure("CardBorder.TFrame", background=PALETTE["border"])
    style.configure("Card.TFrame", background=PALETTE["surface"])
    style.configure("Header.TFrame", background=PALETTE["surface"])
    style.configure("Toolbar.TFrame", background=PALETTE["surface"])
    style.configure("SurfaceAlt.TFrame", background=PALETTE["surface_alt"])
    style.configure("StatusBar.TFrame", background=PALETTE["surface_alt"])

    style.configure("TSeparator", background=PALETTE["border"])

    style.configure("TLabel", background=PALETTE["bg"], foreground=PALETTE["text"], font=ui_font(10))
    style.configure("Sidebar.TLabel", background=PALETTE["sidebar"], foreground=PALETTE["text"], font=ui_font(10))
    style.configure("SidebarTitle.TLabel", background=PALETTE["sidebar"], foreground=PALETTE["text"], font=ui_font(12, "bold"))
    style.configure("SidebarMuted.TLabel", background=PALETTE["sidebar"], foreground=PALETTE["muted"], font=ui_font(9))
    style.configure("Section.TLabel", background=PALETTE["sidebar"], foreground=PALETTE["muted"], font=ui_font(8, "bold"))
    style.configure("Card.TLabel", background=PALETTE["surface"], foreground=PALETTE["text"], font=ui_font(10))
    style.configure("Muted.TLabel", background=PALETTE["bg"], foreground=PALETTE["muted"], font=ui_font(9))
    style.configure("CardMuted.TLabel", background=PALETTE["surface"], foreground=PALETTE["muted"], font=ui_font(9))
    style.configure("StatusMuted.TLabel", background=PALETTE["surface_alt"], foreground=PALETTE["muted"], font=ui_font(9))
    style.configure("Title.TLabel", background=PALETTE["surface"], foreground=PALETTE["text"], font=ui_font(16, "bold"))
    style.configure("EmptyIcon.TLabel", background=PALETTE["surface"], foreground=PALETTE["accent_text"], font=ui_font(28))
    style.configure("SectionTitle.TLabel", background=PALETTE["surface"], foreground=PALETTE["text"], font=ui_font(10, "bold"))
    style.configure("Eyebrow.TLabel", background=PALETTE["surface"], foreground=PALETTE["muted"], font=ui_font(8, "bold"))
    style.configure("ParamName.TLabel", background=PALETTE["surface_alt"], foreground=PALETTE["muted"], font=ui_font(8))
    style.configure("ParamValue.TLabel", background=PALETTE["surface_alt"], foreground=PALETTE["text"], font=ui_font(10, "bold"))
    style.configure("MonoValue.TLabel", background=PALETTE["surface_alt"], foreground=PALETTE["text"], font=(mono_fam, 9, "bold"))

    style.configure(
        "BadgeSim.TLabel",
        background=PALETTE["accent_soft"],
        foreground=PALETTE["accent_text"],
        font=ui_font(9, "bold"),
        padding=(9, 3),
    )
    style.configure(
        "BadgeSensor.TLabel",
        background=PALETTE["badge_sensor_bg"],
        foreground=PALETTE["badge_sensor_fg"],
        font=ui_font(9, "bold"),
        padding=(9, 3),
    )
    style.configure(
        "BadgeAuthor.TLabel",
        background=PALETTE["badge_author_bg"],
        foreground=PALETTE["badge_author_fg"],
        font=ui_font(9, "bold"),
        padding=(9, 3),
    )

    # Кнопки в духе Just Photo Copier
    style.configure(
        "TButton",
        background=PALETTE["control_bg"],
        foreground=PALETTE["text"],
        bordercolor=PALETTE["border"],
        lightcolor=PALETTE["control_bg"],
        darkcolor=PALETTE["control_bg"],
        borderwidth=1,
        relief="flat",
        padding=(11, 5),
        focusthickness=0,
        font=ui_font(9, "bold"),
    )
    style.map(
        "TButton",
        background=[
            ("disabled", PALETTE["surface_alt"]),
            ("pressed", PALETTE["control_active"]),
            ("active", PALETTE["control_active"]),
        ],
        bordercolor=[("active", PALETTE["border_strong"]), ("disabled", PALETTE["border"])],
        foreground=[("disabled", PALETTE["disabled_fg"])],
    )

    style.configure(
        "Subtle.TButton",
        background=PALETTE["control_bg"],
        foreground=PALETTE["text"],
        bordercolor=PALETTE["border"],
        lightcolor=PALETTE["control_bg"],
        darkcolor=PALETTE["control_bg"],
        borderwidth=1,
        relief="flat",
        padding=(10, 5),
        focusthickness=0,
        font=ui_font(9),
    )
    style.map(
        "Subtle.TButton",
        background=[
            ("disabled", PALETTE["surface_alt"]),
            ("pressed", PALETTE["control_active"]),
            ("active", PALETTE["control_active"]),
        ],
        bordercolor=[("active", PALETTE["border_strong"]), ("disabled", PALETTE["border"])],
        foreground=[("disabled", PALETTE["disabled_fg"])],
    )

    style.configure(
        "Clear.TButton",
        background=PALETTE["control_bg"],
        foreground=PALETTE["muted"],
        bordercolor=PALETTE["border"],
        lightcolor=PALETTE["control_bg"],
        darkcolor=PALETTE["control_bg"],
        borderwidth=1,
        relief="flat",
        padding=(6, 4),
        focusthickness=0,
        font=ui_font(9),
    )
    style.map(
        "Clear.TButton",
        background=[("active", PALETTE["control_active"]), ("pressed", PALETTE["border_strong"])],
        foreground=[("disabled", PALETTE["disabled_fg"]), ("active", PALETTE["text"])],
    )

    style.configure(
        "Accent.TButton",
        background=PALETTE["accent"],
        foreground=PALETTE["accent_fg"],
        bordercolor=PALETTE["accent"],
        lightcolor=PALETTE["accent"],
        darkcolor=PALETTE["accent"],
        borderwidth=0,
        relief="flat",
        font=ui_font(9, "bold"),
        padding=(13, 6),
        focusthickness=0,
    )
    style.map(
        "Accent.TButton",
        background=[
            ("disabled", PALETTE["disabled_bg"]),
            ("pressed", PALETTE["accent_hover"]),
            ("active", PALETTE["accent_hover"]),
        ],
        foreground=[("disabled", PALETTE["disabled_fg"]), ("active", PALETTE["accent_fg"])],
    )

    style.configure(
        "Danger.TButton",
        background=PALETTE["danger_hover"],
        foreground=PALETTE["danger"],
        bordercolor=PALETTE["border"],
        lightcolor=PALETTE["danger_hover"],
        darkcolor=PALETTE["danger_hover"],
        borderwidth=1,
        relief="flat",
        padding=(10, 5),
        focusthickness=0,
        font=ui_font(9, "bold"),
    )
    style.map(
        "Danger.TButton",
        background=[
            ("active", PALETTE["danger"]),
            ("pressed", PALETTE["danger_active"]),
        ],
        bordercolor=[("active", PALETTE["danger"]), ("pressed", PALETTE["danger_active"])],
        foreground=[
            ("disabled", PALETTE["disabled_fg"]),
            ("active", "#ffffff"),
            ("pressed", "#ffffff"),
        ],
    )

    style.configure(
        "TNotebook",
        background=PALETTE["sidebar"],
        bordercolor=PALETTE["border"],
        lightcolor=PALETTE["border"],
        darkcolor=PALETTE["border"],
        borderwidth=0,
        tabmargins=(0, 2, 0, 0),
    )
    style.configure(
        "TNotebook.Tab",
        background=PALETTE["sidebar"],
        foreground=PALETTE["muted"],
        bordercolor=PALETTE["sidebar"],
        lightcolor=PALETTE["sidebar"],
        darkcolor=PALETTE["sidebar"],
        borderwidth=0,
        padding=(12, 7),
        font=ui_font(9),
    )
    style.map(
        "TNotebook.Tab",
        padding=[("selected", (12, 7))],
        expand=[("selected", (0, 0, 0, 0))],
        background=[("selected", PALETTE["surface"]), ("active", PALETTE["control_bg"])],
        foreground=[("selected", PALETTE["text"]), ("active", PALETTE["text"])],
        font=[("selected", ui_font(9, "bold"))],
    )

    style.configure(
        "Recipe.Treeview",
        background=PALETTE["surface"],
        fieldbackground=PALETTE["surface"],
        foreground=PALETTE["text"],
        rowheight=29,
        indent=14,
        borderwidth=0,
        font=ui_font(10),
    )
    style.map(
        "Recipe.Treeview",
        background=[("selected", PALETTE["select_bg"])],
        foreground=[("selected", PALETTE["select_fg"])],
    )
    style.configure(
        "Recipe.Treeview.Heading",
        background=PALETTE["surface_alt"],
        foreground=PALETTE["muted"],
        bordercolor=PALETTE["border"],
        relief="flat",
        font=ui_font(9, "bold"),
        padding=(8, 6),
    )

    style.configure(
        "TEntry",
        fieldbackground=PALETTE["entry_bg"],
        foreground=PALETTE["text"],
        insertcolor=PALETTE["text"],
        bordercolor=PALETTE["border"],
        lightcolor=PALETTE["border"],
        darkcolor=PALETTE["border"],
        focuscolor=PALETTE["accent"],
        selectbackground=PALETTE["accent"],
        selectforeground=PALETTE["accent_fg"],
        padding=(8, 5),
        font=ui_font(10),
    )
    style.map(
        "TEntry",
        bordercolor=[("focus", PALETTE["accent"])],
        lightcolor=[("focus", PALETTE["accent"])],
        darkcolor=[("focus", PALETTE["accent"])],
        fieldbackground=[("readonly", PALETTE["surface_alt"]), ("disabled", PALETTE["surface_alt"])],
        foreground=[("disabled", PALETTE["muted"])],
    )

    style.configure(
        "TCombobox",
        fieldbackground=PALETTE["entry_bg"],
        background=PALETTE["control_bg"],
        foreground=PALETTE["text"],
        arrowcolor=PALETTE["muted"],
        bordercolor=PALETTE["border"],
        lightcolor=PALETTE["border"],
        darkcolor=PALETTE["border"],
        selectbackground=PALETTE["select_bg"],
        selectforeground=PALETTE["select_fg"],
        padding=(8, 4),
        font=ui_font(10),
    )
    style.map(
        "TCombobox",
        bordercolor=[("focus", PALETTE["accent"]), ("active", PALETTE["border_strong"])],
        lightcolor=[("focus", PALETTE["accent"])],
        darkcolor=[("focus", PALETTE["accent"])],
        fieldbackground=[("readonly", PALETTE["entry_bg"]), ("disabled", PALETTE["surface_alt"])],
        foreground=[("readonly", PALETTE["text"]), ("disabled", PALETTE["muted"])],
        background=[("active", PALETTE["control_active"])],
        arrowcolor=[("active", PALETTE["text"]), ("disabled", PALETTE["disabled_fg"])],
        selectbackground=[("readonly", PALETTE["entry_bg"])],
        selectforeground=[("readonly", PALETTE["text"])],
    )

    style.configure(
        "TCheckbutton",
        background=PALETTE["bg"],
        foreground=PALETTE["text"],
        font=ui_font(9),
        padding=(2, 2),
        focusthickness=0,
    )
    style.map("TCheckbutton", background=[("active", PALETTE["bg"])])
    style.configure(
        "Surface.TCheckbutton",
        background=PALETTE["surface"],
        foreground=PALETTE["text"],
        font=ui_font(9),
        padding=(2, 2),
        focusthickness=0,
    )
    style.map("Surface.TCheckbutton", background=[("active", PALETTE["surface"])])
    _install_modern_ttk_indicators(style, PALETTE)

    style.configure(
        "TSpinbox",
        fieldbackground=PALETTE["entry_bg"],
        background=PALETTE["control_bg"],
        foreground=PALETTE["text"],
        arrowcolor=PALETTE["muted"],
        bordercolor=PALETTE["border"],
        padding=(6, 5),
    )

    style.configure(
        "Vertical.TScrollbar",
        background=PALETTE["scrollbar_bg"],
        troughcolor=PALETTE["scrollbar_trough"],
        bordercolor=PALETTE["scrollbar_trough"],
        lightcolor=PALETTE["scrollbar_bg"],
        darkcolor=PALETTE["scrollbar_bg"],
        gripcount=0,
        borderwidth=0,
        troughborderwidth=0,
        width=9,
    )
    style.map(
        "Vertical.TScrollbar",
        background=[("active", PALETTE["scrollbar_hover"]), ("pressed", PALETTE["muted"])],
    )

    style.configure(
        "TLabelframe",
        background=PALETTE["surface"],
        bordercolor=PALETTE["border"],
        relief="solid",
    )
    style.configure(
        "TLabelframe.Label",
        background=PALETTE["surface"],
        foreground=PALETTE["text"],
        font=ui_font(9, "bold"),
    )

    style.configure("TPanedwindow", background=PALETTE["border"])
    style.configure(
        "Sash",
        sashthickness=4,
        gripcount=0,
        background=PALETTE["border"],
        bordercolor=PALETTE["border"],
        lightcolor=PALETTE["border"],
        darkcolor=PALETTE["border"],
    )

    return style


class ToolTip:
    """Лёгкая всплывающая подсказка при наведении на виджет с надёжным скрытием."""

    _DELAY_MS = 750
    _WATCH_MS = 120
    _active_tip: "ToolTip | None" = None

    def __init__(self, widget: tk.Widget, text: str, *, delay_ms: int | None = None) -> None:
        self._widget = widget
        self._text = text
        self._delay_ms = self._DELAY_MS if delay_ms is None else max(0, int(delay_ms))
        self._tip_win: tk.Toplevel | None = None
        self._after_id: str | None = None
        self._watch_after_id: str | None = None
        widget.bind("<Enter>", self._schedule, add="+")
        widget.bind("<Leave>", self._hide, add="+")
        widget.bind("<ButtonPress>", self._hide, add="+")
        widget.bind("<Unmap>", self._hide, add="+")
        widget.bind("<Destroy>", self._hide, add="+")
        try:
            top = widget.winfo_toplevel()
            if not getattr(top, "_xrb_tip_focus_bound", False):
                setattr(top, "_xrb_tip_focus_bound", True)
                top.bind("<FocusOut>", lambda _e, t=top: ToolTip._on_toplevel_focus_out(t), add="+")
        except tk.TclError:
            pass

    @classmethod
    def _on_toplevel_focus_out(cls, top: tk.Misc) -> None:
        active = cls._active_tip
        if active is None:
            return
        try:
            if not top.winfo_exists() or top.focus_displayof() is None:
                active._hide()
        except tk.TclError:
            active._hide()

    def _pointer_inside_owner(self) -> bool:
        try:
            if not self._widget.winfo_exists() or not self._widget.winfo_viewable():
                return False
            px, py = self._widget.winfo_pointerxy()
            under = self._widget.winfo_containing(px, py)
        except tk.TclError:
            return False
        while under is not None:
            if under is self._tip_win or isinstance(under, tk.Toplevel):
                return False
            if under is self._widget:
                return True
            under = under.master  # type: ignore[assignment]
        return False

    def _schedule(self, _event: tk.Event[tk.Misc]) -> None:
        if ToolTip._active_tip is not None and ToolTip._active_tip is not self:
            ToolTip._active_tip._hide()
        self._cancel()
        if self._text:
            self._after_id = self._widget.after(self._delay_ms, self._on_delay_show)

    def _on_delay_show(self) -> None:
        self._after_id = None
        if self._pointer_inside_owner():
            self._show()

    def _cancel(self) -> None:
        if self._after_id is not None:
            try:
                self._widget.after_cancel(self._after_id)
            except tk.TclError:
                pass
            self._after_id = None

    def _cancel_watch(self) -> None:
        if self._watch_after_id is not None:
            try:
                self._widget.after_cancel(self._watch_after_id)
            except tk.TclError:
                pass
            self._watch_after_id = None

    def _schedule_watch(self) -> None:
        self._cancel_watch()
        try:
            if self._widget.winfo_exists() and self._tip_win is not None:
                self._watch_after_id = self._widget.after(self._WATCH_MS, self._watch_pointer)
        except tk.TclError:
            self._hide()

    def _watch_pointer(self) -> None:
        self._watch_after_id = None
        if self._tip_win is None:
            return
        if not self._pointer_inside_owner():
            self._hide()
            return
        self._schedule_watch()

    def _show(self) -> None:
        self._after_id = None
        if self._tip_win is not None or not self._widget.winfo_exists():
            return
        win = tk.Toplevel(self._widget)
        win.withdraw()
        win.wm_overrideredirect(True)
        lbl = tk.Label(
            win,
            text=self._text,
            background="#1e2430" if _ACTIVE_THEME == "light" else "#2b303b",
            foreground="#f5f7fa",
            relief="solid",
            borderwidth=1,
            padx=9,
            pady=5,
            font=ui_font(8),
            justify="left",
            wraplength=320,
        )
        lbl.pack()
        win.update_idletasks()
        tw = max(int(win.winfo_reqwidth()), 1)
        th = max(int(win.winfo_reqheight()), 1)
        scr_w = max(int(self._widget.winfo_screenwidth()), int(self._widget.winfo_vrootwidth()))
        scr_h = max(int(self._widget.winfo_screenheight()), int(self._widget.winfo_vrootheight()))

        x = self._widget.winfo_rootx() + 4
        y = self._widget.winfo_rooty() + self._widget.winfo_height() + 5
        if x + tw + 8 > scr_w:
            x = max(8, scr_w - tw - 8)
        if y + th + 8 > scr_h:
            y = max(8, self._widget.winfo_rooty() - th - 5)

        win.wm_geometry(f"+{x}+{y}")
        win.deiconify()
        self._tip_win = win
        ToolTip._active_tip = self
        self._schedule_watch()

    def _hide(self, _event: tk.Event[tk.Misc] | None = None) -> None:
        self._cancel()
        self._cancel_watch()
        if ToolTip._active_tip is self:
            ToolTip._active_tip = None
        if self._tip_win is not None:
            try:
                self._tip_win.destroy()
            except tk.TclError:
                pass
            self._tip_win = None
