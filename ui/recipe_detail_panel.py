"""Правая панель: просмотр, создание и редактирование рецепта и заметок по применению."""

from __future__ import annotations

import re
import tkinter as tk
from tkinter import messagebox, ttk
import tkinter.font as tkfont
from typing import Any, Callable

from models import (
    CLARITY_VALUES,
    COLOR_CHROME_OPTIONS,
    DYNAMIC_RANGES,
    EXPOSURE_COMP_PRESETS,
    FILM_SIMULATIONS,
    GRAIN_EFFECTS,
    INT_4_VALUES,
    ISO_PRESETS,
    SENSORS,
    TONE_VALUES,
    USAGE_GENRE_OPTIONS,
    USAGE_LIGHTING_OPTIONS,
    USAGE_MOOD_OPTIONS,
    USAGE_PACE_OPTIONS,
    USAGE_SEASON_OPTIONS,
    WB_SHIFT_VALUES,
    WHITE_BALANCES,
    Recipe,
    format_signed_int,
    format_tone_value,
)
from .theme import PALETTE, ToolTip, get_active_theme, is_dark_theme, ui_font
from .usage_icons import get_usage_icon


class RecipeDetailPanel(ttk.Frame):
    """Панель просмотра и редактирования выбранного рецепта."""

    def __init__(
        self,
        parent: tk.Misc,
        on_save: Callable[[Recipe, bool], None],
        on_delete: Callable[[], None],
        on_duplicate: Callable[[Recipe], None],
        on_new: Callable[[], None],
        on_cancel_edit: Callable[[], None],
        on_web_search: Callable[[], None] | None = None,
        get_authors: Callable[[], list[str]] | None = None,
    ) -> None:
        super().__init__(parent, padding=(12, 12, 12, 12))
        self.on_save = on_save
        self.on_delete = on_delete
        self.on_duplicate = on_duplicate
        self.on_new = on_new
        self.on_cancel_edit = on_cancel_edit
        self.on_web_search = on_web_search
        self.get_authors = get_authors

        self._mode: str = "empty"  # "empty" | "view" | "edit" | "create"
        self._current_recipe: Recipe | None = None
        self._initial_snapshot: dict[str, str] = {}
        self._title_label: ttk.Label | None = None
        self.usage_icons_frame: ttk.Frame | None = None
        self._usage_tooltips: list[ToolTip] = []
        self._usage_edited = False
        self._grad_cache: dict[tuple[Any, ...], tk.PhotoImage] = {}

        self.columnconfigure(0, weight=1)
        self.rowconfigure(0, weight=1)

        # Карточка-контейнер с тонкой внешней рамкой
        self.card_border = ttk.Frame(self, style="CardBorder.TFrame", padding=1)
        self.card_border.grid(row=0, column=0, sticky="nsew")
        self.card_border.columnconfigure(0, weight=1)
        self.card_border.rowconfigure(0, weight=1)

        self.card = ttk.Frame(self.card_border, style="Card.TFrame")
        self.card.grid(row=0, column=0, sticky="nsew")
        self.card.columnconfigure(0, weight=1)
        self.card.rowconfigure(4, weight=1)

        # Единая верхняя панель кнопок действий
        self.toolbar_frame = ttk.Frame(self.card, style="Header.TFrame", padding=(20, 9, 20, 9))
        self.toolbar_frame.grid(row=0, column=0, sticky="ew")
        self.toolbar_frame.columnconfigure(1, weight=1)

        left_actions = ttk.Frame(self.toolbar_frame, style="Header.TFrame")
        left_actions.grid(row=0, column=0, sticky="w")

        self.new_recipe_btn = ttk.Button(
            left_actions,
            text="+ Новый рецепт",
            style="Accent.TButton",
            command=self.on_new,
        )
        self.new_recipe_btn.pack(side="left", padx=(0, 8))

        if self.on_web_search is not None:
            self.web_search_btn = ttk.Button(
                left_actions,
                text="⌕ Поиск в сети",
                style="Subtle.TButton",
                command=self.on_web_search,
            )
            self.web_search_btn.pack(side="left")
            ToolTip(self.web_search_btn, "Найти рецепт в базах Fuji X Weekly и Film.Recipes")

        ToolTip(self.new_recipe_btn, "Создать новый рецепт (Ctrl+N)")

        self.context_actions_frame = ttk.Frame(self.toolbar_frame, style="Header.TFrame")
        self.context_actions_frame.grid(row=0, column=2, sticky="e", padx=(12, 0))

        ttk.Separator(self.card, orient="horizontal").grid(row=1, column=0, sticky="ew")

        # Шапка карточки выбранного рецепта (фиксирована сверху)
        self.header_frame = ttk.Frame(self.card, style="Header.TFrame", padding=(20, 12, 20, 11))
        self.header_frame.grid(row=2, column=0, sticky="ew")
        ttk.Separator(self.card, orient="horizontal").grid(row=3, column=0, sticky="ew")

        # Прокручиваемая область содержимого
        body_container = ttk.Frame(self.card, style="Card.TFrame")
        body_container.grid(row=4, column=0, sticky="nsew")
        body_container.columnconfigure(0, weight=1)
        body_container.rowconfigure(0, weight=1)

        self.canvas = tk.Canvas(
            body_container,
            bg=PALETTE["surface"],
            highlightthickness=0,
            bd=0,
        )
        self.v_scroll = ttk.Scrollbar(body_container, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=self.v_scroll.set)

        self.canvas.grid(row=0, column=0, sticky="nsew")
        self.v_scroll.grid(row=0, column=1, sticky="ns")

        self.content_frame = ttk.Frame(self.canvas, style="Card.TFrame", padding=(20, 12, 20, 14))
        self._canvas_window = self.canvas.create_window(
            (0, 0), window=self.content_frame, anchor="nw"
        )

        self.content_frame.bind("<Configure>", self._on_content_configure)
        self.canvas.bind("<Configure>", self._on_canvas_configure)
        self._bind_mousewheel(self.canvas)

        # Переменные формы редактирования
        self._init_form_vars()
        self.notes_text_widget: tk.Text | None = None

        self.show_empty()

    def _init_form_vars(self) -> None:
        self.var_name = tk.StringVar()
        self.var_film_sim = tk.StringVar()
        self.var_sensor = tk.StringVar()
        self.var_dr = tk.StringVar()
        self.var_grain = tk.StringVar()
        self.var_cc = tk.StringVar()
        self.var_cc_blue = tk.StringVar()
        self.var_wb = tk.StringVar()
        self.var_wb_kelvin = tk.StringVar()
        self.var_wb_r = tk.StringVar()
        self.var_wb_b = tk.StringVar()
        self.var_highlights = tk.StringVar()
        self.var_shadows = tk.StringVar()
        self.var_color = tk.StringVar()
        self.var_sharpness = tk.StringVar()
        self.var_nr = tk.StringVar()
        self.var_clarity = tk.StringVar()
        self.var_iso = tk.StringVar()
        self.var_exp_comp = tk.StringVar()
        self.var_author = tk.StringVar()
        self.var_usage_lighting: dict[str, tk.BooleanVar] = {
            code: tk.BooleanVar(value=False) for code in USAGE_LIGHTING_OPTIONS
        }
        self.var_usage_genres: dict[str, tk.BooleanVar] = {
            code: tk.BooleanVar(value=False) for code in USAGE_GENRE_OPTIONS
        }
        self.var_usage_mood = tk.StringVar()
        self.var_usage_pace = tk.StringVar()
        self.var_usage_season = tk.StringVar()

    def _on_content_configure(self, _event: tk.Event[ttk.Frame]) -> None:
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))

    def _on_canvas_configure(self, event: tk.Event[tk.Canvas]) -> None:
        self.canvas.itemconfigure(self._canvas_window, width=event.width)
        if self._title_label is not None and self._title_label.winfo_exists():
            icon_count = len(self.usage_icons_frame.winfo_children()) if self.usage_icons_frame is not None else 0
            icons_w = icon_count * 27 + 16
            self._title_label.configure(wraplength=max(140, event.width - 320 - icons_w))

    def _bind_mousewheel(self, widget: tk.Misc) -> None:
        widget.bind_all("<Button-4>", self._on_mousewheel_linux, add="+")
        widget.bind_all("<Button-5>", self._on_mousewheel_linux, add="+")
        widget.bind_all("<MouseWheel>", self._on_mousewheel, add="+")

    def _pointer_inside_notes(self, event: tk.Event[tk.Misc]) -> bool:
        if self.notes_text_widget is None:
            return False
        return event.widget == self.notes_text_widget

    def _pointer_over_detail(self, event: tk.Event[tk.Misc]) -> bool:
        widget: tk.Misc | None = event.widget
        while widget is not None:
            if widget == self.card:
                return True
            parent_name = widget.winfo_parent()
            if not parent_name:
                break
            widget = widget.nametowidget(parent_name)
        return False

    def _on_mousewheel_linux(self, event: tk.Event[tk.Misc]) -> None:
        if not self._pointer_over_detail(event) or self._pointer_inside_notes(event):
            return
        direction = -1 if event.num == 4 else 1
        self.canvas.yview_scroll(direction, "units")

    def _on_mousewheel(self, event: tk.Event[tk.Misc]) -> None:
        if not self._pointer_over_detail(event) or self._pointer_inside_notes(event):
            return
        if event.delta:
            self.canvas.yview_scroll(int(-event.delta / 120), "units")

    @property
    def mode(self) -> str:
        return self._mode

    @property
    def current_recipe(self) -> Recipe | None:
        return self._current_recipe

    def is_editing(self) -> bool:
        return self._mode in ("edit", "create")

    def is_dirty(self) -> bool:
        """Возвращает True, если в режиме редактирования/создания есть несохранённые изменения."""
        if not self.is_editing():
            return False
        return self._collect_form_snapshot() != self._initial_snapshot

    def update_theme(self) -> None:
        """Обновляет цвета панели и её виджетов при переключении темы."""
        self.canvas.configure(bg=PALETTE["surface"])
        if self._mode == "view" and self._current_recipe is not None:
            top = self.canvas.yview()[0]
            self.show_recipe(self._current_recipe)
            self.canvas.yview_moveto(top)
        elif self._mode == "empty":
            self.show_empty()
        elif self.is_editing() and self.notes_text_widget is not None:
            self.notes_text_widget.configure(
                bg=PALETTE["input_bg"],
                fg=PALETTE["text"],
                insertbackground=PALETTE["text"],
                selectbackground=PALETTE["select_bg"],
                selectforeground=PALETTE["select_fg"],
                highlightbackground=PALETTE["border_strong"],
                highlightcolor=PALETTE["accent"],
            )

    def _clear_containers(self) -> None:
        for tip in self._usage_tooltips:
            tip._hide()
        self._usage_tooltips.clear()
        for child in self.context_actions_frame.winfo_children():
            child.destroy()
        for child in self.header_frame.winfo_children():
            child.destroy()
        for child in self.content_frame.winfo_children():
            child.destroy()
        self.notes_text_widget = None
        self._title_label = None
        self.usage_icons_frame = None
        self.canvas.yview_moveto(0.0)

    def show_empty(self) -> None:
        """Отображает пустое состояние, когда рецепт не выбран."""
        self._mode = "empty"
        self._current_recipe = None
        self._initial_snapshot = {}
        self._clear_containers()
        self.new_recipe_btn.configure(style="Accent.TButton")

        self.header_frame.columnconfigure(0, weight=1)
        ttk.Label(
            self.header_frame,
            text="Рецепт не выбран",
            style="Title.TLabel",
        ).grid(row=0, column=0, sticky="w")

        self.content_frame.columnconfigure(0, weight=1)
        empty_box = ttk.Frame(self.content_frame, style="Card.TFrame", padding=(24, 56))
        empty_box.grid(row=0, column=0, sticky="n")

        ttk.Label(empty_box, text="◐", style="EmptyIcon.TLabel").pack(pady=(0, 8))
        ttk.Label(
            empty_box,
            text="Выберите рецепт для просмотра",
            style="SectionTitle.TLabel",
        ).pack(pady=(0, 6))
        ttk.Label(
            empty_box,
            text="Откройте нужный рецепт в списке слева, создайте свой профиль или найдите его в сети.",
            style="CardMuted.TLabel",
        ).pack()

    @staticmethod
    def _create_header_graph_tile(
        parent: tk.Misc,
        caption: str,
        width: int = 112,
        height: int = 78,
    ) -> tuple[tk.Frame, tk.Canvas]:
        """Создаёт общую мини-карточку графика для шапки рецепта."""
        wrap = tk.Frame(
            parent,
            bg=PALETTE["surface_alt"],
            highlightbackground=PALETTE["border"],
            highlightthickness=1,
            padx=6,
            pady=5,
        )
        cv = tk.Canvas(
            wrap,
            width=width,
            height=height,
            bg=PALETTE["surface_alt"],
            highlightthickness=0,
            bd=0,
        )
        cv.pack()
        ttk.Label(wrap, text=caption, style="ParamName.TLabel").pack(pady=(2, 0))
        return wrap, cv

    def _get_wb_shift_gradient(self, side: int) -> tk.PhotoImage:
        """Создаёт и кэширует 2D-градиент для квадрата сдвига ББ."""
        dark = is_dark_theme()
        key = ("wb2d", side, get_active_theme())
        cached = self._grad_cache.get(key)
        if cached is not None:
            return cached

        if dark:
            base = (44, 50, 60) if get_active_theme() == "dark" else (48, 48, 48)
            c_left = (48, 162, 184)    # Cyan (-R)
            c_right = (196, 76, 70)    # Red (+R)
            c_top = (66, 118, 206)     # Blue (+B)
            c_bottom = (196, 150, 50)  # Yellow (-B)
        else:
            base = (246, 245, 242)
            c_left = (68, 194, 216)
            c_right = (232, 94, 86)
            c_top = (82, 138, 236)
            c_bottom = (234, 184, 66)

        rows: list[str] = []
        denom = max(1, side - 1)
        for y in range(side):
            ny = (0.5 - y / denom) * 2.0
            wy = abs(ny)
            cy_rgb = c_top if ny >= 0 else c_bottom
            row_cols: list[str] = []
            for x in range(side):
                nx = (x / denom - 0.5) * 2.0
                wx = abs(nx)
                cx_rgb = c_right if nx >= 0 else c_left
                w_sum = wx + wy
                if w_sum == 0:
                    r, g, b = base
                else:
                    tx = (cx_rgb[0] * wx + cy_rgb[0] * wy) / w_sum
                    ty = (cx_rgb[1] * wx + cy_rgb[1] * wy) / w_sum
                    tz = (cx_rgb[2] * wx + cy_rgb[2] * wy) / w_sum
                    strength = min(0.86, w_sum * 0.45)
                    r = int(base[0] + (tx - base[0]) * strength)
                    g = int(base[1] + (ty - base[1]) * strength)
                    b = int(base[2] + (tz - base[2]) * strength)
                row_cols.append(f"#{r:02x}{g:02x}{b:02x}")
            rows.append("{" + " ".join(row_cols) + "}")

        img = tk.PhotoImage(master=self, width=side, height=side)
        img.put(" ".join(rows))
        self._grad_cache[key] = img
        return img

    def _get_temp_bar_gradient(self, width: int, height: int) -> tk.PhotoImage:
        """Создаёт и кэширует горизонтальный градиент шкалы Кельвинов (2500K..10000K)."""
        key = ("kelvin", width, height)
        cached = self._grad_cache.get(key)
        if cached is not None:
            return cached

        stops = (
            (0.00, (238, 140, 56)),   # 2500K — тёплый янтарный
            (0.18, (246, 188, 102)),  # 3850K — мягкий тёплый
            (0.40, (248, 245, 236)),  # 5500K — дневной нейтральный
            (0.68, (132, 180, 238)),  # 7600K — прохладный голубой
            (1.00, (54, 110, 212)),   # 10000K — холодный синий
        )

        row_cols: list[str] = []
        denom = max(1, width - 1)
        for x in range(width):
            t = x / denom
            r, g, b = stops[-1][1]
            for idx in range(len(stops) - 1):
                t0, c0 = stops[idx]
                t1, c1 = stops[idx + 1]
                if t <= t1:
                    f = (t - t0) / max(1e-6, t1 - t0)
                    r = int(c0[0] + (c1[0] - c0[0]) * f)
                    g = int(c0[1] + (c1[1] - c0[1]) * f)
                    b = int(c0[2] + (c1[2] - c0[2]) * f)
                    break
            row_cols.append(f"#{r:02x}{g:02x}{b:02x}")

        row_str = "{" + " ".join(row_cols) + "}"
        img = tk.PhotoImage(master=self, width=width, height=height)
        img.put(" ".join([row_str] * height))
        self._grad_cache[key] = img
        return img

    @staticmethod
    def _resolve_wb_kelvin(white_balance: str, wb_kelvin: str) -> tuple[int | None, str]:
        """Возвращает (температура K или None для Auto, подпись для шкалы ББ)."""
        wb = (white_balance or "").strip()
        wb_low = wb.casefold()
        if not wb or wb_low.startswith("auto"):
            return None, wb or "Auto"

        if wb_low == "kelvin":
            match = re.search(r"(\d{4,5})", wb_kelvin or "")
            if match:
                k_val = int(match.group(1))
                return k_val, f"Kelvin · {k_val}K"
            return None, "Kelvin (не задан)"

        preset_kelvins = {
            "incandescent": (3200, "Incandescent · ~3200K"),
            "fluorescent 2": (3700, "Fluorescent 2 · ~3700K"),
            "fluorescent 3": (4200, "Fluorescent 3 · ~4200K"),
            "underwater": (5000, "Underwater · ~5000K"),
            "daylight": (5500, "Daylight · ~5500K"),
            "fluorescent 1": (6500, "Fluorescent 1 · ~6500K"),
            "shade": (7500, "Shade · ~7500K"),
        }
        if wb_low in preset_kelvins:
            return preset_kelvins[wb_low]

        match = re.search(r"(\d{4,5})", wb)
        if match:
            k_val = int(match.group(1))
            return k_val, f"{k_val}K"
        return None, wb

    def _draw_wb_temp_scale(
        self,
        parent: tk.Misc,
        white_balance: str,
        wb_kelvin: str,
    ) -> ttk.Frame:
        """Строит высокую градиентную шкалу цветовых температур со всеми подписями внутри."""
        kelvin, label_text = self._resolve_wb_kelvin(white_balance, wb_kelvin)

        outer = ttk.Frame(parent, style="Header.TFrame")
        outer.columnconfigure(0, weight=1)

        cv = tk.Canvas(
            outer,
            height=36,
            bg=PALETTE["surface"],
            highlightthickness=0,
            bd=0,
        )
        cv.grid(row=0, column=0, sticky="ew")

        def render_scale(_event: tk.Event[tk.Canvas] | None = None) -> None:
            cv.delete("all")
            total_w = cv.winfo_width()
            if total_w < 80:
                total_w = 340
            pad_x = 0
            track_w = max(80, total_w - 1)
            track_h = 35
            y_top = 0
            y_bot = y_top + track_h

            img = self._get_temp_bar_gradient(track_w, track_h)
            cv._temp_img = img  # type: ignore[attr-defined]
            cv.create_image(pad_x, y_top, image=img, anchor="nw")
            cv.create_rectangle(
                pad_x,
                y_top,
                pad_x + track_w,
                y_bot,
                outline=PALETTE["border_strong"],
                width=1,
            )

            # Тонкая центральная риска 5500K
            x_5500 = pad_x + ((5500 - 2500) / 7500.0) * track_w
            cv.create_line(x_5500, y_top + 1, x_5500, y_bot - 1, fill="#c4c9d4", dash=(2, 2), width=1)

            # Маркер активного значения (только если ББ не Auto и температура известна)
            marker_x: float | None = None
            if kelvin is not None:
                clamped = max(2500, min(10000, kelvin))
                marker_x = pad_x + ((clamped - 2500) / 7500.0) * track_w
                # Контрастная двойная линия (светлая обводка + тёмный стержень)
                cv.create_line(marker_x + 1, y_top + 1, marker_x + 1, y_bot - 1, fill="#ffffff", width=1.5)
                cv.create_line(marker_x - 1, y_top + 1, marker_x - 1, y_bot - 1, fill="#ffffff", width=1.5)
                cv.create_line(marker_x, y_top + 1, marker_x, y_bot - 1, fill="#181d27", width=2)
                # Указатели сверху и снизу внутри границ шкалы
                cv.create_polygon(
                    marker_x - 4,
                    y_top + 1,
                    marker_x + 4,
                    y_top + 1,
                    marker_x,
                    y_top + 6,
                    fill="#181d27",
                    outline="#ffffff",
                    width=1,
                )
                cv.create_polygon(
                    marker_x - 4,
                    y_bot - 1,
                    marker_x + 4,
                    y_bot - 1,
                    marker_x,
                    y_bot - 6,
                    fill="#181d27",
                    outline="#ffffff",
                    width=1,
                )

            # Все подписи внутри градиента
            title_font = ui_font(8, "bold")
            tick_font = ui_font(7, "bold")

            # Левый верх: заголовок шкалы
            cv.create_text(
                pad_x + 8,
                y_top + 10,
                text="Цветовая температура",
                anchor="w",
                fill="#2c1d0e",
                font=title_font,
            )

            # Правый верх: компактная плашка с текущим значением ББ внутри градиента
            val_id = cv.create_text(
                pad_x + track_w - 10,
                y_top + 10,
                text=label_text,
                anchor="e",
                fill=PALETTE["text"] if kelvin is not None else PALETTE["muted"],
                font=title_font,
            )
            bbox = cv.bbox(val_id)
            if bbox is not None:
                bx0, by0, bx1, by1 = bbox
                pill = cv.create_rectangle(
                    bx0 - 6,
                    by0 - 1,
                    bx1 + 6,
                    by1 + 1,
                    fill=PALETTE["surface"],
                    outline=PALETTE["border_strong"],
                    width=1,
                )
                cv.tag_lower(pill, val_id)

            # Нижняя строка внутри градиента: 2500K · 5500K · 10000K
            y_ticks = y_bot - 7
            cv.create_text(
                pad_x + 8,
                y_ticks,
                text="2500K",
                anchor="w",
                fill="#3d2712",
                font=tick_font,
            )

            if marker_x is not None and abs(marker_x - x_5500) < 22:
                # Смещаем подпись 5500K вправо от линии маркера, чтобы линия её не перечёркивала
                cv.create_text(
                    marker_x + 5,
                    y_ticks,
                    text="5500K",
                    anchor="w",
                    fill="#374151",
                    font=tick_font,
                )
            else:
                cv.create_text(
                    x_5500,
                    y_ticks,
                    text="5500K",
                    anchor="center",
                    fill="#374151",
                    font=tick_font,
                )

            cv.create_text(
                pad_x + track_w - 8,
                y_ticks,
                text="10000K",
                anchor="e",
                fill="#f0f6ff",
                font=tick_font,
            )

        cv.bind("<Configure>", render_scale)
        render_scale()
        return outer

    @staticmethod
    def _hex_to_rgb(hex_color: str) -> tuple[int, int, int]:
        s = hex_color.strip().lstrip("#")
        if len(s) != 6:
            return (128, 128, 128)
        return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16))

    @staticmethod
    def _sample_tone_curve_by_col(highlights: float, shadows: float, width: int) -> list[float]:
        """Возвращает нормализованные значения y(x) ∈ [0..1] для каждого пикселя по ширине."""
        y_sh = max(0.06, min(0.45, 0.25 - shadows * 0.035))
        y_hi = max(0.55, min(0.94, 0.75 + highlights * 0.035))
        knots = [(0.0, 0.0), (0.25, y_sh), (0.5, 0.5), (0.75, y_hi), (1.0, 1.0)]

        # Параметрический Catmull-Rom сплайн с последующей линейной интерполяцией на регулярную сетку x
        raw_x: list[float] = []
        raw_y: list[float] = []
        steps = 16
        for i in range(len(knots) - 1):
            p0 = knots[max(0, i - 1)]
            p1 = knots[i]
            p2 = knots[i + 1]
            p3 = knots[min(len(knots) - 1, i + 2)]
            for s in range(steps + (1 if i == len(knots) - 2 else 0)):
                t = s / steps
                t2 = t * t
                t3 = t2 * t
                vx = 0.5 * (
                    2 * p1[0]
                    + (-p0[0] + p2[0]) * t
                    + (2 * p0[0] - 5 * p1[0] + 4 * p2[0] - p3[0]) * t2
                    + (-p0[0] + 3 * p1[0] - 3 * p2[0] + p3[0]) * t3
                )
                vy = 0.5 * (
                    2 * p1[1]
                    + (-p0[1] + p2[1]) * t
                    + (2 * p0[1] - 5 * p1[1] + 4 * p2[1] - p3[1]) * t2
                    + (-p0[1] + 3 * p1[1] - 3 * p2[1] + p3[1]) * t3
                )
                raw_x.append(max(0.0, min(1.0, vx)))
                raw_y.append(max(0.02, min(0.98, vy)))

        denom = max(1, width - 1)
        result: list[float] = []
        seg = 0
        last = len(raw_x) - 1
        for ix in range(width):
            target_x = ix / denom
            while seg < last - 1 and raw_x[seg + 1] < target_x:
                seg += 1
            x0, x1 = raw_x[seg], raw_x[seg + 1]
            y0, y1 = raw_y[seg], raw_y[seg + 1]
            frac = (target_x - x0) / max(1e-6, x1 - x0)
            frac = max(0.0, min(1.0, frac))
            result.append(y0 + (y1 - y0) * frac)
        return result

    def _get_tone_curve_bg(self, width: int, height: int) -> tk.PhotoImage:
        """Создаёт и кэширует ч/б градиент распределения света на всю площадь тоновой кривой."""
        theme = get_active_theme()
        key = ("tone_bg", theme, width, height)
        cached = self._grad_cache.get(key)
        if cached is not None:
            return cached

        bg_r, bg_g, bg_b = self._hex_to_rgb(PALETTE["surface_alt"])
        # Плавный градиент от чёрного слева к белому справа с мягким балансом под тему
        alpha = 0.78 if not is_dark_theme() else 0.72
        denom_x = max(1, width - 1)

        row_cols: list[str] = []
        for ix in range(width):
            lum = 12 + (ix / denom_x) * 240
            r = int(bg_r + (lum - bg_r) * alpha)
            g = int(bg_g + (lum - bg_g) * alpha)
            b = int(bg_b + (lum - bg_b) * alpha)
            row_cols.append(f"#{r:02x}{g:02x}{b:02x}")

        row_str = "{" + " ".join(row_cols) + "}"
        img = tk.PhotoImage(master=self, width=width, height=height)
        img.put(" ".join([row_str] * height))
        self._grad_cache[key] = img
        return img

    def _draw_tone_curve(self, parent: tk.Misc, highlights: float, shadows: float) -> tk.Frame:
        """Строит компактный индикатор тоновой кривой на фоне ч/б градиента."""
        w, h = 112, 78
        wrap, cv = self._create_header_graph_tile(
            parent,
            caption=f"Тон  H {format_tone_value(highlights)} / S {format_tone_value(shadows)}",
            width=w,
            height=h,
        )

        pad_x = 9
        plot_y0 = 10
        plot_y1 = 66
        pw = w - 2 * pad_x
        ph = plot_y1 - plot_y0

        y_by_col = self._sample_tone_curve_by_col(highlights, shadows, pw)

        # Градиент от чёрного к белому на всю площадь графика (выше и ниже кривой)
        bg_img = self._get_tone_curve_bg(pw, ph)
        cv._tone_bg_img = bg_img  # type: ignore[attr-defined]
        cv.create_image(pad_x, plot_y0, image=bg_img, anchor="nw")

        # Сетка, диагональная опорная линия и рамка
        grid_color = "#7d8592" if is_dark_theme() else "#969eab"
        for frac in (0.25, 0.5, 0.75):
            gx = pad_x + pw * frac
            gy = plot_y0 + ph * frac
            cv.create_line(gx, plot_y0, gx, plot_y1, fill=grid_color, dash=(2, 2), width=1)
            cv.create_line(pad_x, gy, pad_x + pw, gy, fill=grid_color, dash=(2, 2), width=1)
        cv.create_line(
            pad_x,
            plot_y1,
            pad_x + pw,
            plot_y0,
            fill=grid_color,
            dash=(2, 2),
            width=1,
        )
        cv.create_rectangle(pad_x, plot_y0, pad_x + pw, plot_y1, outline=PALETTE["border_strong"], width=1)

        # Линия тоновой кривой поверх градиента
        pts: list[float] = []
        denom_x = max(1, pw - 1)
        for ix in range(0, pw, 2):
            pts.extend([pad_x + ix, plot_y1 - y_by_col[ix] * ph])
        if (pw - 1) % 2 != 0:
            pts.extend([pad_x + denom_x, plot_y1 - y_by_col[-1] * ph])

        if get_active_theme() == "gray":
            cv.create_line(*pts, fill="#191919", width=3.8, smooth=True)
            cv.create_line(*pts, fill="#ffffff", width=2.0, smooth=True)
        else:
            cv.create_line(*pts, fill="#ffffff", width=3.6, smooth=True)
            cv.create_line(*pts, fill=PALETTE["curve_line"], width=2.2, smooth=True)
        return wrap

    def _draw_wb_shift(self, parent: tk.Misc, shift_red: int, shift_blue: int) -> tk.Frame:
        """Строит 2D-квадрат сдвига баланса белого с цветным градиентом (R / Cy, B / Ye)."""
        w, h = 112, 78
        wrap, cv = self._create_header_graph_tile(
            parent,
            caption=f"ББ  R {format_signed_int(shift_red)} / B {format_signed_int(shift_blue)}",
            width=w,
            height=h,
        )

        cx, cy = w / 2, h / 2
        side = 56
        half = side / 2
        x0, x1 = cx - half, cx + half
        y0, y1 = cy - half, cy + half

        # Цветной градиентный фон квадрата
        grad_img = self._get_wb_shift_gradient(side)
        cv._wb_img = grad_img  # type: ignore[attr-defined]
        cv.create_image(cx, cy, image=grad_img, anchor="center")

        # Внутренняя сетка (-9 .. +9) и рамка
        grid_color = "#7D8592" if is_dark_theme() else "#9FA6B2"
        for frac in (-0.5, 0.0, 0.5):
            gx = cx + half * frac
            gy = cy + half * frac
            cv.create_line(gx, y0, gx, y1, fill=grid_color, width=1, dash=() if frac == 0.0 else (2, 2))
            cv.create_line(x0, gy, x1, gy, fill=grid_color, width=1, dash=() if frac == 0.0 else (2, 2))

        cv.create_rectangle(x0, y0, x1, y1, outline=PALETTE["border_strong"], width=1)

        axis_font = ui_font(7, "bold")
        cv.create_text(x0 - 10, cy, text="Cy", fill="#38ADC4", font=axis_font)
        cv.create_text(x1 + 9, cy, text="R", fill="#DC584E", font=axis_font)
        cv.create_text(cx, y0 - 6, text="B", fill="#4E83E3", font=axis_font)
        cv.create_text(cx, y1 + 6, text="Ye", fill="#D9A338", font=axis_font)

        # Позиция сдвига (R: -9..+9 по X, B: -9..+9 вверх по Y)
        r_clamped = max(-9, min(9, shift_red))
        b_clamped = max(-9, min(9, shift_blue))
        px = cx + (r_clamped / 9.0) * half
        py = cy - (b_clamped / 9.0) * half

        marker_fg = PALETTE["text"]
        if r_clamped != 0 or b_clamped != 0:
            cv.create_line(cx, cy, px, py, fill=marker_fg, width=1.6)

        dot_r = 4.2
        cv.create_oval(
            px - dot_r,
            py - dot_r,
            px + dot_r,
            py + dot_r,
            fill="#FFFFFF",
            outline=marker_fg,
            width=1.8,
        )
        return wrap

    def _render_param_section(
        self,
        row: int,
        title: str,
        items: list[tuple[str, str]],
        cols: int = 2,
    ) -> None:
        ttk.Label(
            self.content_frame,
            text=title,
            style="Eyebrow.TLabel",
        ).grid(row=row, column=0, sticky="w", pady=(9 if row > 0 else 0, 3))

        grid_frame = ttk.Frame(self.content_frame, style="Card.TFrame")
        grid_frame.grid(row=row + 1, column=0, sticky="ew")
        for c in range(cols):
            grid_frame.columnconfigure(c, weight=1, uniform=f"pcol_{row}")

        for idx, (label, value) in enumerate(items):
            r = idx // cols
            c = idx % cols
            cell = tk.Frame(
                grid_frame,
                bg=PALETTE["surface_alt"],
                highlightbackground=PALETTE["border"],
                highlightthickness=1,
                padx=10,
                pady=5,
            )
            padx_left = 0 if c == 0 else 3
            padx_right = 0 if c == cols - 1 else 3
            cell.grid(row=r, column=c, sticky="ew", padx=(padx_left, padx_right), pady=2)
            ttk.Label(cell, text=label, style="ParamName.TLabel").pack(anchor="w")
            ttk.Label(cell, text=value or "—", style="ParamValue.TLabel").pack(anchor="w", pady=(1, 0))

    def show_recipe(self, recipe: Recipe) -> None:
        """Отображает карточку рецепта в режиме просмотра."""
        self._mode = "view"
        self._current_recipe = recipe
        self._initial_snapshot = {}
        self._clear_containers()
        self.new_recipe_btn.configure(style="Subtle.TButton")

        # Кнопки действий в едином верхнем ряду
        ttk.Button(
            self.context_actions_frame,
            text="Редактировать",
            style="Accent.TButton",
            command=lambda: self.start_edit(recipe),
        ).pack(side="left", padx=(0, 6))

        ttk.Button(
            self.context_actions_frame,
            text="Дублировать",
            style="Subtle.TButton",
            command=lambda: self.on_duplicate(recipe),
        ).pack(side="left", padx=(0, 6))

        ttk.Button(
            self.context_actions_frame,
            text="Удалить",
            style="Danger.TButton",
            command=self.on_delete,
        ).pack(side="left")

        # Шапка с названием, бейджами и мини-графиком тоновой кривой
        self.header_frame.columnconfigure(0, weight=1)
        header_left = ttk.Frame(self.header_frame, style="Header.TFrame")
        header_left.grid(row=0, column=0, sticky="nsew", padx=(0, 14))
        header_left.columnconfigure(0, weight=1)
        header_left.rowconfigure(2, weight=1)

        title_row = ttk.Frame(header_left, style="Header.TFrame")
        title_row.grid(row=0, column=0, sticky="ew")
        title_row.columnconfigure(1, weight=1)

        icon_specs = recipe.usage_icon_specs()
        icons_w = len(icon_specs) * 27 + 16
        canvas_w = self.canvas.winfo_width()
        wrap_w = max(140, canvas_w - 320 - icons_w) if canvas_w > 260 else max(150, 410 - icons_w)
        self._title_label = ttk.Label(
            title_row,
            text=recipe.name,
            style="Title.TLabel",
            wraplength=wrap_w,
        )
        self._title_label.grid(row=0, column=0, sticky="w")

        self.usage_icons_frame = ttk.Frame(title_row, style="Header.TFrame")
        self.usage_icons_frame.grid(row=0, column=1, sticky="w", padx=(10, 0))
        for _category, code, tip_text in icon_specs:
            icon_img = get_usage_icon(code, master=self, size=23)
            icon_lbl = tk.Label(
                self.usage_icons_frame,
                image=icon_img,
                bg=PALETTE["surface"],
                bd=0,
                highlightthickness=0,
                cursor="hand2",
            )
            icon_lbl._icon_ref = icon_img  # type: ignore[attr-defined]
            icon_lbl._usage_code = code  # type: ignore[attr-defined]
            icon_lbl.pack(side="left", padx=(0, 3))
            self._usage_tooltips.append(ToolTip(icon_lbl, tip_text, delay_ms=160))

        badges_row = ttk.Frame(header_left, style="Header.TFrame")
        badges_row.grid(row=1, column=0, sticky="w", pady=(8, 0))

        ttk.Label(
            badges_row,
            text=recipe.film_simulation,
            style="BadgeSim.TLabel",
        ).pack(side="left", padx=(0, 6))

        ttk.Label(
            badges_row,
            text=recipe.sensor,
            style="BadgeSensor.TLabel",
        ).pack(side="left")

        if recipe.author:
            ttk.Label(
                badges_row,
                text=f"Автор: {recipe.author}",
                style="BadgeAuthor.TLabel",
            ).pack(side="left", padx=(6, 0))

        temp_scale = self._draw_wb_temp_scale(
            header_left,
            white_balance=recipe.white_balance,
            wb_kelvin=recipe.wb_kelvin,
        )
        temp_scale.grid(row=2, column=0, sticky="sew", pady=(8, 0))

        indicators_row = ttk.Frame(self.header_frame, style="Header.TFrame")
        indicators_row.grid(row=0, column=1, sticky="se")

        wb_widget = self._draw_wb_shift(
            indicators_row,
            shift_red=recipe.wb_shift_red,
            shift_blue=recipe.wb_shift_blue,
        )
        wb_widget.pack(side="left", padx=(0, 8))

        curve_widget = self._draw_tone_curve(
            indicators_row,
            highlights=recipe.highlights,
            shadows=recipe.shadows,
        )
        curve_widget.pack(side="left")

        # Группированные параметры рецепта
        self.content_frame.columnconfigure(0, weight=1)

        self._render_param_section(
            0,
            "ПЛЁНКА И ЦВЕТ",
            [
                ("Базовая симуляция", recipe.film_simulation),
                ("Баланс белого и сдвиг", recipe.wb_display()),
                ("Цвет (Color)", format_signed_int(recipe.color)),
                ("Color Chrome Effect", recipe.color_chrome_effect),
                ("Color Chrome FX Blue", recipe.color_chrome_fx_blue),
                ("Зернистость (Grain)", recipe.grain_effect),
            ],
            cols=3,
        )

        self._render_param_section(
            2,
            "ТОН И ЭКСПОЗИЦИЯ",
            [
                ("Динамический диапазон", recipe.dynamic_range),
                ("ISO", recipe.iso),
                ("Света (Highlights)", format_tone_value(recipe.highlights)),
                ("Сенсор", recipe.sensor),
                ("Экспокоррекция", recipe.exposure_compensation),
                ("Тени (Shadows)", format_tone_value(recipe.shadows)),
            ],
            cols=3,
        )

        self._render_param_section(
            4,
            "ДЕТАЛИЗАЦИЯ",
            [
                ("Резкость (Sharpness)", format_signed_int(recipe.sharpness)),
                ("Шумоподавление (NR)", format_signed_int(recipe.noise_reduction)),
                ("Чёткость (Clarity)", format_signed_int(recipe.clarity)),
            ],
            cols=3,
        )

        # Блок заметок и рекомендаций
        ttk.Label(
            self.content_frame,
            text="ИНФОРМАЦИЯ, ЗАМЕЧАНИЯ И РЕКОМЕНДАЦИИ",
            style="Eyebrow.TLabel",
        ).grid(row=6, column=0, sticky="w", pady=(10, 4))

        notes_wrap = tk.Frame(
            self.content_frame,
            bg=PALETTE["surface_alt"],
            highlightbackground=PALETTE["border"],
            highlightthickness=1,
            padx=2,
            pady=2,
        )
        notes_wrap.grid(row=7, column=0, sticky="nsew")
        notes_wrap.columnconfigure(0, weight=1)
        notes_wrap.rowconfigure(0, weight=1)

        text_font = tkfont.nametofont("TkTextFont")
        notes_text = tk.Text(
            notes_wrap,
            height=6,
            wrap="word",
            font=text_font,
            bg=PALETTE["surface_alt"],
            fg=PALETTE["text"],
            selectbackground=PALETTE["select_bg"],
            selectforeground=PALETTE["select_fg"],
            relief="flat",
            bd=0,
            highlightthickness=0,
            padx=12,
            pady=10,
            spacing1=3,
            spacing2=4,
            spacing3=3,
        )
        notes_scroll = ttk.Scrollbar(notes_wrap, orient="vertical", command=notes_text.yview)
        notes_text.configure(yscrollcommand=notes_scroll.set)

        content = recipe.notes.strip() or "Замечания и рекомендации не добавлены."
        notes_text.insert("1.0", content)
        if not recipe.notes.strip():
            notes_text.configure(fg=PALETTE["text_muted"])
        notes_text.configure(state="disabled")

        notes_text.grid(row=0, column=0, sticky="nsew")
        notes_scroll.grid(row=0, column=1, sticky="ns")
        self.notes_text_widget = notes_text

    def start_create(self, template: Recipe | None = None) -> None:
        """Открывает форму создания нового рецепта."""
        recipe = template or Recipe(name="")
        self._open_editor(recipe, is_new=True)

    def start_edit(self, recipe: Recipe) -> None:
        """Открывает форму редактирования существующего рецепта."""
        self._open_editor(recipe, is_new=False)

    def _open_editor(self, recipe: Recipe, is_new: bool) -> None:
        self._mode = "create" if is_new else "edit"
        self._current_recipe = recipe
        self._clear_containers()

        # Заполняем переменные формы
        self.var_name.set(recipe.name)
        self.var_film_sim.set(recipe.film_simulation)
        self.var_sensor.set(recipe.sensor)
        self.var_dr.set(recipe.dynamic_range)
        self.var_grain.set(recipe.grain_effect)
        self.var_cc.set(recipe.color_chrome_effect)
        self.var_cc_blue.set(recipe.color_chrome_fx_blue)
        self.var_wb.set(recipe.white_balance)
        self.var_wb_kelvin.set(recipe.wb_kelvin)
        self.var_wb_r.set(format_signed_int(recipe.wb_shift_red))
        self.var_wb_b.set(format_signed_int(recipe.wb_shift_blue))
        self.var_highlights.set(format_tone_value(recipe.highlights))
        self.var_shadows.set(format_tone_value(recipe.shadows))
        self.var_color.set(format_signed_int(recipe.color))
        self.var_sharpness.set(format_signed_int(recipe.sharpness))
        self.var_nr.set(format_signed_int(recipe.noise_reduction))
        self.var_clarity.set(format_signed_int(recipe.clarity))
        self.var_iso.set(recipe.iso)
        self.var_exp_comp.set(recipe.exposure_compensation)
        self.var_author.set(recipe.author)

        self._usage_edited = not is_new
        usage = recipe.usage
        for code, bvar in self.var_usage_lighting.items():
            bvar.set(code in usage.get("lighting", []))
        for code, bvar in self.var_usage_genres.items():
            bvar.set(code in usage.get("genres", []))
        self.var_usage_mood.set(USAGE_MOOD_OPTIONS.get(usage.get("mood", "neutral"), USAGE_MOOD_OPTIONS["neutral"])[0])
        self.var_usage_pace.set(USAGE_PACE_OPTIONS.get(usage.get("pace", "fast"), USAGE_PACE_OPTIONS["fast"])[0])
        self.var_usage_season.set(USAGE_SEASON_OPTIONS.get(usage.get("season", ""), USAGE_SEASON_OPTIONS[""])[0])

        # Кнопки сохранения/отмены в едином верхнем ряду
        self.new_recipe_btn.configure(style="Subtle.TButton")
        ttk.Button(
            self.context_actions_frame,
            text="Сохранить",
            style="Accent.TButton",
            command=self.save_current,
        ).pack(side="left", padx=(0, 6))

        ttk.Button(
            self.context_actions_frame,
            text="Отмена",
            style="Subtle.TButton",
            command=self.on_cancel_edit,
        ).pack(side="left")

        # Шапка редактора
        self.header_frame.columnconfigure(0, weight=1)
        heading = "Новый рецепт" if is_new else f"Редактирование: {recipe.name}"
        ttk.Label(self.header_frame, text=heading, style="Title.TLabel").grid(
            row=0, column=0, sticky="w"
        )

        # Форма параметров
        self.content_frame.columnconfigure(0, weight=1)
        form = ttk.Frame(self.content_frame, style="Card.TFrame")
        form.grid(row=0, column=0, sticky="ew")
        form.columnconfigure(0, weight=1, uniform="fcol")
        form.columnconfigure(1, weight=1, uniform="fcol")

        # Название и автор
        name_box = ttk.Frame(form, style="Card.TFrame")
        name_box.grid(row=0, column=0, sticky="ew", padx=(0, 6), pady=(0, 8))
        name_box.columnconfigure(0, weight=1)
        ttk.Label(name_box, text="Название рецепта *", style="SectionTitle.TLabel").grid(
            row=0, column=0, sticky="w", pady=(0, 4)
        )
        name_entry = ttk.Entry(name_box, textvariable=self.var_name)
        name_entry.grid(row=1, column=0, sticky="ew")

        author_box = ttk.Frame(form, style="Card.TFrame")
        author_box.grid(row=0, column=1, sticky="ew", padx=(6, 0), pady=(0, 8))
        author_box.columnconfigure(0, weight=1)
        ttk.Label(author_box, text="Автор", style="SectionTitle.TLabel").grid(
            row=0, column=0, sticky="w", pady=(0, 4)
        )
        authors_list = self.get_authors() if self.get_authors is not None else []
        ttk.Combobox(
            author_box,
            textvariable=self.var_author,
            values=authors_list,
            state="normal",
        ).grid(row=1, column=0, sticky="ew")

        def add_combo(
            row: int,
            col: int,
            label: str,
            var: tk.StringVar,
            values: list[str] | tuple[str, ...],
            readonly: bool = True,
        ) -> ttk.Combobox:
            box = ttk.Frame(form, style="Card.TFrame")
            box.grid(
                row=row,
                column=col,
                sticky="ew",
                padx=(0 if col == 0 else 6, 6 if col == 0 else 0),
                pady=4,
            )
            box.columnconfigure(0, weight=1)
            ttk.Label(box, text=label, style="CardMuted.TLabel").grid(
                row=0, column=0, sticky="w", pady=(0, 2)
            )
            cb = ttk.Combobox(
                box,
                textvariable=var,
                values=list(values),
                state="readonly" if readonly else "normal",
            )
            cb.grid(row=1, column=0, sticky="ew")
            return cb

        add_combo(1, 0, "Базовый рецепт (Film Simulation)", self.var_film_sim, FILM_SIMULATIONS, readonly=False)
        add_combo(1, 1, "Сенсор", self.var_sensor, SENSORS, readonly=False)

        add_combo(2, 0, "Динамический диапазон (DR)", self.var_dr, DYNAMIC_RANGES, readonly=True)
        add_combo(2, 1, "Зернистость (Grain Effect)", self.var_grain, GRAIN_EFFECTS, readonly=True)

        add_combo(3, 0, "Color Chrome Effect", self.var_cc, COLOR_CHROME_OPTIONS, readonly=True)
        add_combo(3, 1, "Color Chrome FX Blue", self.var_cc_blue, COLOR_CHROME_OPTIONS, readonly=True)

        # Баланс белого + Kelvin + Сдвиг R/B
        wb_box = ttk.Frame(form, style="Card.TFrame")
        wb_box.grid(row=4, column=0, sticky="ew", padx=(0, 6), pady=4)
        wb_box.columnconfigure(0, weight=2)
        wb_box.columnconfigure(1, weight=1)

        ttk.Label(wb_box, text="Баланс белого (White Balance)", style="CardMuted.TLabel").grid(
            row=0, column=0, sticky="w", pady=(0, 2)
        )
        ttk.Label(wb_box, text="Kelvin (если Kelvin)", style="CardMuted.TLabel").grid(
            row=0, column=1, sticky="w", padx=(6, 0), pady=(0, 2)
        )
        wb_combo = ttk.Combobox(
            wb_box,
            textvariable=self.var_wb,
            values=list(WHITE_BALANCES),
            state="normal",
        )
        wb_combo.grid(row=1, column=0, sticky="ew")
        kelvin_entry = ttk.Entry(wb_box, textvariable=self.var_wb_kelvin, width=9)
        kelvin_entry.grid(row=1, column=1, sticky="ew", padx=(6, 0))

        shift_box = ttk.Frame(form, style="Card.TFrame")
        shift_box.grid(row=4, column=1, sticky="ew", padx=(6, 0), pady=4)
        shift_box.columnconfigure(0, weight=1)
        shift_box.columnconfigure(1, weight=1)

        ttk.Label(shift_box, text="Сдвиг ББ: Red (R)", style="CardMuted.TLabel").grid(
            row=0, column=0, sticky="w", pady=(0, 2)
        )
        ttk.Label(shift_box, text="Сдвиг ББ: Blue (B)", style="CardMuted.TLabel").grid(
            row=0, column=1, sticky="w", padx=(6, 0), pady=(0, 2)
        )
        shift_vals = [format_signed_int(v) for v in WB_SHIFT_VALUES]
        ttk.Combobox(
            shift_box, textvariable=self.var_wb_r, values=shift_vals, state="readonly"
        ).grid(row=1, column=0, sticky="ew")
        ttk.Combobox(
            shift_box, textvariable=self.var_wb_b, values=shift_vals, state="readonly"
        ).grid(row=1, column=1, sticky="ew", padx=(6, 0))

        tone_vals = [format_tone_value(v) for v in TONE_VALUES]
        int4_vals = [format_signed_int(v) for v in INT_4_VALUES]
        clarity_vals = [format_signed_int(v) for v in CLARITY_VALUES]

        add_combo(5, 0, "Света (Highlights)", self.var_highlights, tone_vals, readonly=True)
        add_combo(5, 1, "Тени (Shadows)", self.var_shadows, tone_vals, readonly=True)

        add_combo(6, 0, "Цвет (Color)", self.var_color, int4_vals, readonly=True)
        add_combo(6, 1, "Резкость (Sharpness)", self.var_sharpness, int4_vals, readonly=True)

        add_combo(7, 0, "Шумоподавление (High ISO NR)", self.var_nr, int4_vals, readonly=True)
        add_combo(7, 1, "Чёткость (Clarity)", self.var_clarity, clarity_vals, readonly=True)

        add_combo(8, 0, "ISO", self.var_iso, ISO_PRESETS, readonly=False)
        add_combo(8, 1, "Экспокоррекция", self.var_exp_comp, EXPOSURE_COMP_PRESETS, readonly=False)

        # Секция признаков применения (для графических значков)
        ttk.Label(
            self.content_frame,
            text="ПРИЗНАКИ ПРИМЕНЕНИЯ (ЗНАЧКИ В ШАПКЕ)",
            style="Eyebrow.TLabel",
        ).grid(row=1, column=0, sticky="w", pady=(14, 6))

        usage_frame = ttk.Frame(self.content_frame, style="Card.TFrame")
        usage_frame.grid(row=2, column=0, sticky="ew")
        usage_frame.columnconfigure(0, weight=1)

        def _mark_usage_edited(*_args: object) -> None:
            self._usage_edited = True

        ttk.Label(usage_frame, text="Освещение (до 2):", style="CardMuted.TLabel").grid(
            row=0, column=0, sticky="w", pady=(0, 3)
        )
        light_row = ttk.Frame(usage_frame, style="Card.TFrame")
        light_row.grid(row=1, column=0, sticky="ew", pady=(0, 6))
        for idx, (code, (title, _desc)) in enumerate(USAGE_LIGHTING_OPTIONS.items()):
            ttk.Checkbutton(
                light_row,
                text=title,
                variable=self.var_usage_lighting[code],
                style="Surface.TCheckbutton",
                command=_mark_usage_edited,
            ).grid(row=idx // 3, column=idx % 3, sticky="w", padx=(0, 12), pady=2)

        ttk.Label(usage_frame, text="Жанры (до 3):", style="CardMuted.TLabel").grid(
            row=2, column=0, sticky="w", pady=(0, 3)
        )
        genre_row = ttk.Frame(usage_frame, style="Card.TFrame")
        genre_row.grid(row=3, column=0, sticky="ew", pady=(0, 8))
        for idx, (code, (title, _desc)) in enumerate(USAGE_GENRE_OPTIONS.items()):
            ttk.Checkbutton(
                genre_row,
                text=title,
                variable=self.var_usage_genres[code],
                style="Surface.TCheckbutton",
                command=_mark_usage_edited,
            ).grid(row=idx // 3, column=idx % 3, sticky="w", padx=(0, 12), pady=2)

        usage_combos = ttk.Frame(usage_frame, style="Card.TFrame")
        usage_combos.grid(row=4, column=0, sticky="ew")
        for c in range(3):
            usage_combos.columnconfigure(c, weight=1, uniform="ucol")

        for col, (lbl_txt, var, opts) in enumerate(
            (
                ("Палитра", self.var_usage_mood, USAGE_MOOD_OPTIONS),
                ("Темп съёмки", self.var_usage_pace, USAGE_PACE_OPTIONS),
                ("Сезон", self.var_usage_season, USAGE_SEASON_OPTIONS),
            )
        ):
            box = ttk.Frame(usage_combos, style="Card.TFrame")
            box.grid(row=0, column=col, sticky="ew", padx=(0 if col == 0 else 4, 0 if col == 2 else 4))
            box.columnconfigure(0, weight=1)
            ttk.Label(box, text=lbl_txt, style="CardMuted.TLabel").grid(row=0, column=0, sticky="w", pady=(0, 2))
            cb = ttk.Combobox(
                box,
                textvariable=var,
                values=[title for title, _desc in opts.values()],
                state="readonly",
            )
            cb.grid(row=1, column=0, sticky="ew")
            cb.bind("<<ComboboxSelected>>", _mark_usage_edited)

        # Поле заметок и рекомендаций по применению
        ttk.Label(
            self.content_frame,
            text="ИНФОРМАЦИЯ, ЗАМЕЧАНИЯ И РЕКОМЕНДАЦИИ",
            style="Eyebrow.TLabel",
        ).grid(row=3, column=0, sticky="w", pady=(16, 6))

        notes_box = ttk.Frame(self.content_frame, style="Card.TFrame")
        notes_box.grid(row=4, column=0, sticky="nsew")
        notes_box.columnconfigure(0, weight=1)
        notes_box.rowconfigure(0, weight=1)

        text_font = tkfont.nametofont("TkTextFont")
        notes_text = tk.Text(
            notes_box,
            height=9,
            wrap="word",
            font=text_font,
            bg=PALETTE["input_bg"],
            fg=PALETTE["text"],
            insertbackground=PALETTE["text"],
            selectbackground=PALETTE["select_bg"],
            selectforeground=PALETTE["select_fg"],
            relief="flat",
            bd=0,
            highlightthickness=1,
            highlightbackground=PALETTE["border_strong"],
            highlightcolor=PALETTE["accent"],
            padx=12,
            pady=10,
            spacing1=3,
            spacing2=4,
            spacing3=3,
        )
        notes_scroll = ttk.Scrollbar(notes_box, orient="vertical", command=notes_text.yview)
        notes_text.configure(yscrollcommand=notes_scroll.set)
        notes_text.insert("1.0", recipe.notes)

        notes_text.grid(row=0, column=0, sticky="nsew")
        notes_scroll.grid(row=0, column=1, sticky="ns")
        self.notes_text_widget = notes_text

        self._initial_snapshot = self._collect_form_snapshot()
        name_entry.focus_set()
        if is_new and recipe.name:
            name_entry.select_range(0, tk.END)

    def _collect_form_snapshot(self) -> dict[str, str]:
        notes_val = ""
        if self.notes_text_widget is not None:
            notes_val = self.notes_text_widget.get("1.0", "end-1c")
        return {
            "name": self.var_name.get(),
            "film_simulation": self.var_film_sim.get(),
            "sensor": self.var_sensor.get(),
            "dynamic_range": self.var_dr.get(),
            "grain_effect": self.var_grain.get(),
            "color_chrome_effect": self.var_cc.get(),
            "color_chrome_fx_blue": self.var_cc_blue.get(),
            "white_balance": self.var_wb.get(),
            "wb_kelvin": self.var_wb_kelvin.get(),
            "wb_shift_red": self.var_wb_r.get(),
            "wb_shift_blue": self.var_wb_b.get(),
            "highlights": self.var_highlights.get(),
            "shadows": self.var_shadows.get(),
            "color": self.var_color.get(),
            "sharpness": self.var_sharpness.get(),
            "noise_reduction": self.var_nr.get(),
            "clarity": self.var_clarity.get(),
            "iso": self.var_iso.get(),
            "exposure_compensation": self.var_exp_comp.get(),
            "author": self.var_author.get(),
            "notes": notes_val,
            "usage_lighting": ",".join(
                code for code, bvar in self.var_usage_lighting.items() if bvar.get()
            ),
            "usage_genres": ",".join(
                code for code, bvar in self.var_usage_genres.items() if bvar.get()
            ),
            "usage_mood": self.var_usage_mood.get(),
            "usage_pace": self.var_usage_pace.get(),
            "usage_season": self.var_usage_season.get(),
        }

    def save_current(self) -> bool:
        """Проверяет и сохраняет текущий редактируемый/создаваемый рецепт."""
        if not self.is_editing() or self._current_recipe is None:
            return False

        snap = self._collect_form_snapshot()
        name = snap["name"].strip()
        if not name:
            messagebox.showwarning(
                "Проверка данных",
                "Укажите название рецепта.",
                parent=self.winfo_toplevel(),
            )
            return False

        film_sim = snap["film_simulation"].strip() or "Classic Chrome"
        sensor = snap["sensor"].strip() or "X-Trans IV / V"

        usage_payload: dict[str, Any] = {}
        if self._usage_edited:
            mood_by_label = {title: code for code, (title, _desc) in USAGE_MOOD_OPTIONS.items()}
            pace_by_label = {title: code for code, (title, _desc) in USAGE_PACE_OPTIONS.items()}
            season_by_label = {title: code for code, (title, _desc) in USAGE_SEASON_OPTIONS.items()}
            usage_payload = {
                "lighting": [c for c in snap["usage_lighting"].split(",") if c],
                "genres": [c for c in snap["usage_genres"].split(",") if c],
                "mood": mood_by_label.get(snap["usage_mood"], "neutral"),
                "pace": pace_by_label.get(snap["usage_pace"], "fast"),
                "season": season_by_label.get(snap["usage_season"], ""),
            }

        recipe = Recipe.from_dict(
            {
                "id": self._current_recipe.id,
                "name": name,
                "film_simulation": film_sim,
                "sensor": sensor,
                "dynamic_range": snap["dynamic_range"],
                "grain_effect": snap["grain_effect"],
                "color_chrome_effect": snap["color_chrome_effect"],
                "color_chrome_fx_blue": snap["color_chrome_fx_blue"],
                "white_balance": snap["white_balance"].strip() or "Auto",
                "wb_kelvin": snap["wb_kelvin"].strip(),
                "wb_shift_red": snap["wb_shift_red"],
                "wb_shift_blue": snap["wb_shift_blue"],
                "highlights": snap["highlights"],
                "shadows": snap["shadows"],
                "color": snap["color"],
                "sharpness": snap["sharpness"],
                "noise_reduction": snap["noise_reduction"],
                "clarity": snap["clarity"],
                "iso": snap["iso"].strip() or "Auto (до 6400)",
                "exposure_compensation": snap["exposure_compensation"].strip() or "0",
                "author": snap["author"].strip(),
                "notes": snap["notes"].rstrip(),
                "usage": usage_payload,
            }
        )

        is_new = self._mode == "create"
        self._initial_snapshot = snap
        self.on_save(recipe, is_new)
        return True
