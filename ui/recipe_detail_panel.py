"""Правая панель: просмотр, создание и редактирование рецепта и заметок по применению."""

from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk
import tkinter.font as tkfont
from typing import Callable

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
    WB_SHIFT_VALUES,
    WHITE_BALANCES,
    Recipe,
    format_signed_int,
    format_tone_value,
)
from .theme import PALETTE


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
        super().__init__(parent, padding=(6, 10, 10, 10))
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

        self.columnconfigure(0, weight=1)
        self.rowconfigure(0, weight=1)

        # Карточка-контейнер
        self.card = ttk.Frame(self, style="Card.TFrame")
        self.card.grid(row=0, column=0, sticky="nsew")
        self.card.columnconfigure(0, weight=1)
        self.card.rowconfigure(4, weight=1)

        # Единая верхняя панель кнопок действий
        self.toolbar_frame = ttk.Frame(self.card, style="Header.TFrame", padding=(18, 10, 18, 10))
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
        self.new_recipe_btn.pack(side="left", padx=(0, 6))

        if self.on_web_search is not None:
            self.web_search_btn = ttk.Button(
                left_actions,
                text="Поиск в сети",
                command=self.on_web_search,
            )
            self.web_search_btn.pack(side="left")

        self.context_actions_frame = ttk.Frame(self.toolbar_frame, style="Header.TFrame")
        self.context_actions_frame.grid(row=0, column=2, sticky="e", padx=(12, 0))

        ttk.Separator(self.card, orient="horizontal").grid(row=1, column=0, sticky="ew")

        # Шапка карточки выбранного рецепта (фиксирована сверху)
        self.header_frame = ttk.Frame(self.card, style="Header.TFrame", padding=(18, 12, 18, 12))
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

        self.content_frame = ttk.Frame(self.canvas, style="Card.TFrame", padding=(18, 14, 18, 16))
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

    def _on_content_configure(self, _event: tk.Event[ttk.Frame]) -> None:
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))

    def _on_canvas_configure(self, event: tk.Event[tk.Canvas]) -> None:
        self.canvas.itemconfigure(self._canvas_window, width=event.width)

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
                highlightbackground=PALETTE["border"],
                highlightcolor=PALETTE["accent"],
            )

    def _clear_containers(self) -> None:
        for child in self.context_actions_frame.winfo_children():
            child.destroy()
        for child in self.header_frame.winfo_children():
            child.destroy()
        for child in self.content_frame.winfo_children():
            child.destroy()
        self.notes_text_widget = None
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
        empty_box = ttk.Frame(self.content_frame, style="Card.TFrame", padding=(0, 36))
        empty_box.grid(row=0, column=0, sticky="n")

        ttk.Label(
            empty_box,
            text="Выберите рецепт в списке слева, создайте новый или найдите в сети.",
            style="CardMuted.TLabel",
        ).pack(pady=(0, 12))

    def show_recipe(self, recipe: Recipe) -> None:
        """Отображает карточку рецепта в режиме просмотра."""
        self._mode = "view"
        self._current_recipe = recipe
        self._initial_snapshot = {}
        self._clear_containers()
        self.new_recipe_btn.configure(style="TButton")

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
            command=lambda: self.on_duplicate(recipe),
        ).pack(side="left", padx=(0, 6))

        ttk.Button(
            self.context_actions_frame,
            text="Удалить",
            style="Danger.TButton",
            command=self.on_delete,
        ).pack(side="left")

        # Шапка с названием и бейджами
        self.header_frame.columnconfigure(0, weight=1)
        ttk.Label(self.header_frame, text=recipe.name, style="Title.TLabel").grid(
            row=0, column=0, sticky="w"
        )

        badges_row = ttk.Frame(self.header_frame, style="Header.TFrame")
        badges_row.grid(row=1, column=0, sticky="w", pady=(8, 0))

        ttk.Label(
            badges_row,
            text=f"Базовый рецепт: {recipe.film_simulation}",
            style="BadgeSim.TLabel",
        ).pack(side="left", padx=(0, 8))

        ttk.Label(
            badges_row,
            text=f"Сенсор: {recipe.sensor}",
            style="BadgeSensor.TLabel",
        ).pack(side="left")

        if recipe.author:
            ttk.Label(
                badges_row,
                text=f"Автор: {recipe.author}",
                style="BadgeSensor.TLabel",
            ).pack(side="left", padx=(8, 0))

        # Сетка параметров
        self.content_frame.columnconfigure(0, weight=1)

        ttk.Label(
            self.content_frame,
            text="Параметры рецепта",
            style="SectionTitle.TLabel",
        ).grid(row=0, column=0, sticky="w", pady=(0, 8))

        params_grid = ttk.Frame(self.content_frame, style="Card.TFrame")
        params_grid.grid(row=1, column=0, sticky="ew")
        params_grid.columnconfigure(0, weight=1, uniform="col")
        params_grid.columnconfigure(1, weight=1, uniform="col")

        items = [
            ("Базовая симуляция", recipe.film_simulation),
            ("Сенсор", recipe.sensor),
            ("Динамический диапазон", recipe.dynamic_range),
            ("Зернистость (Grain)", recipe.grain_effect),
            ("Color Chrome Effect", recipe.color_chrome_effect),
            ("Color Chrome FX Blue", recipe.color_chrome_fx_blue),
            ("Баланс белого и сдвиг", recipe.wb_display()),
            ("ISO", recipe.iso),
            ("Света (Highlights)", format_tone_value(recipe.highlights)),
            ("Тени (Shadows)", format_tone_value(recipe.shadows)),
            ("Цвет (Color)", format_signed_int(recipe.color)),
            ("Резкость (Sharpness)", format_signed_int(recipe.sharpness)),
            ("Шумоподавление (NR)", format_signed_int(recipe.noise_reduction)),
            ("Чёткость (Clarity)", format_signed_int(recipe.clarity)),
            ("Экспокоррекция", recipe.exposure_compensation),
            ("Автор", recipe.author or "—"),
        ]

        for idx, (label, value) in enumerate(items):
            r = idx // 2
            c = idx % 2
            cell = tk.Frame(
                params_grid,
                bg=PALETTE["surface_alt"],
                highlightbackground=PALETTE["border"],
                highlightthickness=1,
                padx=10,
                pady=6,
            )
            cell.grid(row=r, column=c, sticky="ew", padx=(0 if c == 0 else 4, 4 if c == 0 else 0), pady=3)
            ttk.Label(cell, text=label, style="ParamName.TLabel").pack(anchor="w")
            ttk.Label(cell, text=value or "—", style="ParamValue.TLabel").pack(anchor="w", pady=(2, 0))

        # Блок заметок и рекомендаций
        ttk.Label(
            self.content_frame,
            text="Информация, замечания и рекомендации по применению",
            style="SectionTitle.TLabel",
        ).grid(row=2, column=0, sticky="w", pady=(16, 6))

        notes_box = ttk.Frame(self.content_frame, style="Card.TFrame")
        notes_box.grid(row=3, column=0, sticky="nsew")
        notes_box.columnconfigure(0, weight=1)
        notes_box.rowconfigure(0, weight=1)

        text_font = tkfont.nametofont("TkTextFont")
        notes_text = tk.Text(
            notes_box,
            height=9,
            wrap="word",
            font=text_font,
            bg=PALETTE["surface_alt"],
            fg=PALETTE["text"],
            selectbackground=PALETTE["select_bg"],
            selectforeground=PALETTE["select_fg"],
            relief="solid",
            bd=1,
            highlightthickness=1,
            highlightbackground=PALETTE["border"],
            highlightcolor=PALETTE["border"],
            padx=10,
            pady=8,
        )
        notes_scroll = ttk.Scrollbar(notes_box, orient="vertical", command=notes_text.yview)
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

        # Кнопки сохранения/отмены в едином верхнем ряду
        self.new_recipe_btn.configure(style="TButton")
        ttk.Button(
            self.context_actions_frame,
            text="Сохранить",
            style="Accent.TButton",
            command=self.save_current,
        ).pack(side="left", padx=(0, 6))

        ttk.Button(
            self.context_actions_frame,
            text="Отмена",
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

        # Поле заметок и рекомендаций по применению
        ttk.Label(
            self.content_frame,
            text="Информация, замечания и рекомендации по применению",
            style="SectionTitle.TLabel",
        ).grid(row=1, column=0, sticky="w", pady=(14, 6))

        notes_box = ttk.Frame(self.content_frame, style="Card.TFrame")
        notes_box.grid(row=2, column=0, sticky="nsew")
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
            relief="solid",
            bd=1,
            highlightthickness=1,
            highlightbackground=PALETTE["border"],
            highlightcolor=PALETTE["accent"],
            padx=10,
            pady=8,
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
            }
        )

        is_new = self._mode == "create"
        self._initial_snapshot = snap
        self.on_save(recipe, is_new)
        return True
