"""Левая панель: общий фильтр и вкладки списка, группировки по базовому рецепту и по автору."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk
import tkinter.font as tkfont
from typing import Callable

from models import (
    USAGE_GENRE_OPTIONS,
    USAGE_LIGHTING_OPTIONS,
    USAGE_MOOD_OPTIONS,
    USAGE_PACE_OPTIONS,
    USAGE_SEASON_OPTIONS,
    Recipe,
)
from storage import RecipeStorage
from .theme import PALETTE, ToolTip, ui_font
from .usage_icons import get_usage_icon

_ALL_FILTER_LABEL = "Все"
_USAGE_GROUP_LABELS: tuple[tuple[str, str], ...] = (
    ("lighting", "Освещение"),
    ("genres", "Жанр"),
    ("mood", "Палитра"),
    ("pace", "Темп съёмки"),
    ("season", "Сезон"),
)
_LABEL_TO_USAGE_GROUP = {label: code for code, label in _USAGE_GROUP_LABELS}


class RecipeListPanel(ttk.Frame):
    """Левая боковая панель навигации в стиле Just Photo Copier."""

    def __init__(
        self,
        parent: tk.Misc,
        storage: RecipeStorage,
        on_select: Callable[[str], None],
        on_import: Callable[[], None] | None = None,
        on_export: Callable[[], None] | None = None,
        on_reset: Callable[[], None] | None = None,
    ) -> None:
        super().__init__(parent, style="Sidebar.TFrame", padding=(12, 12, 10, 12))
        self.storage = storage
        self.on_select = on_select
        self.on_import = on_import
        self.on_export = on_export
        self.on_reset = on_reset

        self._selected_id: str | None = None
        self._suppress_select = False
        self._usage_group_icons: list[tk.PhotoImage] = []
        self._usage_shown_count: int = 0
        self._flat_shown_count: int = 0

        self.filter_var = tk.StringVar()
        self.filter_var.trace_add("write", self._on_filter_changed)

        self.usage_group_var = tk.StringVar(value=_USAGE_GROUP_LABELS[0][1])
        self.usage_filter_vars: dict[str, tk.StringVar] = {
            "lighting": tk.StringVar(value=_ALL_FILTER_LABEL),
            "genre": tk.StringVar(value=_ALL_FILTER_LABEL),
            "mood": tk.StringVar(value=_ALL_FILTER_LABEL),
            "pace": tk.StringVar(value=_ALL_FILTER_LABEL),
            "season": tk.StringVar(value=_ALL_FILTER_LABEL),
        }

        self._build_ui()
        self.refresh()

    def _build_ui(self) -> None:
        self.columnconfigure(0, weight=1)
        self.rowconfigure(5, weight=1)

        # Заголовок секции базы
        ttk.Label(self, text="БАЗА РЕЦЕПТОВ", style="Section.TLabel").grid(
            row=0, column=0, sticky="w", pady=(0, 5)
        )

        # Кнопки управления базой (Импорт, Экспорт, Сброс)
        db_bar = ttk.Frame(self, style="Sidebar.TFrame")
        db_bar.grid(row=1, column=0, sticky="ew", pady=(0, 10))
        db_bar.columnconfigure(0, weight=1, uniform="dbbtn")
        db_bar.columnconfigure(1, weight=1, uniform="dbbtn")
        db_bar.columnconfigure(2, weight=1, uniform="dbbtn")

        self.import_btn = ttk.Button(
            db_bar,
            text="↓ Импорт",
            style="Subtle.TButton",
            command=self.on_import,
        )
        self.import_btn.grid(row=0, column=0, sticky="ew", padx=(0, 4))
        ToolTip(self.import_btn, "Импортировать рецепты из JSON-файла без дубликатов")

        self.export_btn = ttk.Button(
            db_bar,
            text="↑ Экспорт",
            style="Subtle.TButton",
            command=self.on_export,
        )
        self.export_btn.grid(row=0, column=1, sticky="ew", padx=2)
        ToolTip(self.export_btn, "Сохранить текущую базу рецептов в JSON-файл")

        self.reset_btn = ttk.Button(
            db_bar,
            text="↺ Сброс",
            style="Danger.TButton",
            command=self.on_reset,
        )
        self.reset_btn.grid(row=0, column=2, sticky="ew", padx=(4, 0))
        ToolTip(self.reset_btn, "Сбросить базу к стартовому набору рецептов")

        # Секция поиска
        ttk.Label(self, text="ПОИСК И ФИЛЬТР", style="Section.TLabel").grid(
            row=2, column=0, sticky="w", pady=(0, 5)
        )

        # Общее поле фильтра по имени рецепта для всех вкладок
        filter_frame = ttk.Frame(self, style="Sidebar.TFrame")
        filter_frame.grid(row=3, column=0, sticky="ew", pady=(0, 12))
        filter_frame.columnconfigure(1, weight=1)

        ttk.Label(filter_frame, text="Фильтр", style="SidebarMuted.TLabel").grid(
            row=0, column=0, sticky="w", padx=(0, 8)
        )

        self.filter_entry = ttk.Entry(filter_frame, textvariable=self.filter_var)
        self.filter_entry.grid(row=0, column=1, sticky="ew")

        self.clear_filter_btn = ttk.Button(
            filter_frame,
            text="✕",
            width=3,
            style="Clear.TButton",
            command=self.clear_filter,
        )
        self.clear_filter_btn.grid(row=0, column=2, padx=(4, 0))
        self.clear_filter_btn.state(["disabled"])
        ToolTip(self.clear_filter_btn, "Очистить фильтр")

        # Секция коллекции
        ttk.Label(self, text="КОЛЛЕКЦИЯ", style="Section.TLabel").grid(
            row=4, column=0, sticky="w", pady=(0, 5)
        )

        # Карточка навигации (вкладки + счётчик в подвале)
        card_border = ttk.Frame(self, style="CardBorder.TFrame", padding=1)
        card_border.grid(row=5, column=0, sticky="nsew")
        card_border.columnconfigure(0, weight=1)
        card_border.rowconfigure(0, weight=1)

        card = ttk.Frame(card_border, style="Card.TFrame")
        card.grid(row=0, column=0, sticky="nsew")
        card.columnconfigure(0, weight=1)
        card.rowconfigure(0, weight=1)

        # Вкладки навигации
        self.notebook = ttk.Notebook(card)
        self.notebook.grid(row=0, column=0, sticky="nsew")

        # Вкладка 1: По алфавиту
        flat_tab = ttk.Frame(self.notebook, style="Card.TFrame", padding=(0, 4, 0, 0))
        flat_tab.columnconfigure(0, weight=1)
        flat_tab.rowconfigure(0, weight=1)

        self.flat_tree = ttk.Treeview(
            flat_tab,
            show="tree",
            selectmode="browse",
            style="Recipe.Treeview",
        )
        flat_scroll = ttk.Scrollbar(flat_tab, orient="vertical", command=self.flat_tree.yview)
        self.flat_tree.configure(yscrollcommand=flat_scroll.set)
        self.flat_tree.grid(row=0, column=0, sticky="nsew")
        flat_scroll.grid(row=0, column=1, sticky="ns")
        self.flat_tree.bind("<<TreeviewSelect>>", self._on_flat_select)

        self.notebook.add(flat_tab, text="Алфавит")

        # Вкладка 2: По базовому рецепту
        self.grouped_tree = self._create_grouped_tree("Симуляция")

        # Вкладка 3: По автору
        self.author_tree = self._create_grouped_tree("Автор")

        # Вкладка 4: По признакам применения (с группировкой и фильтрами)
        self.usage_tree = self._create_usage_tab("Признаки")
        self.notebook.bind("<<NotebookTabChanged>>", self._on_tab_changed)

        # Счётчик рецептов внизу карточки
        ttk.Separator(card, orient="horizontal").grid(row=1, column=0, sticky="ew")
        footer = ttk.Frame(card, style="Card.TFrame", padding=(12, 7, 12, 7))
        footer.grid(row=2, column=0, sticky="ew")
        self.count_label = ttk.Label(footer, text="", style="CardMuted.TLabel")
        self.count_label.pack(anchor="w")

    def _create_usage_tab(self, tab_title: str) -> ttk.Treeview:
        tab = ttk.Frame(self.notebook, style="Card.TFrame")
        tab.columnconfigure(0, weight=1)
        tab.rowconfigure(2, weight=1)

        controls = ttk.Frame(tab, style="Card.TFrame", padding=(8, 6, 8, 5))
        controls.grid(row=0, column=0, sticky="ew")
        controls.columnconfigure(0, weight=1, uniform="ufilt")
        controls.columnconfigure(1, weight=1, uniform="ufilt")

        # Строка выбора группировки и кнопка сброса фильтров
        grp_row = ttk.Frame(controls, style="Card.TFrame")
        grp_row.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 5))
        grp_row.columnconfigure(1, weight=1)

        ttk.Label(grp_row, text="Группы:", style="CardMuted.TLabel").grid(
            row=0, column=0, sticky="w", padx=(0, 6)
        )
        self.usage_group_combo = ttk.Combobox(
            grp_row,
            textvariable=self.usage_group_var,
            values=[label for _code, label in _USAGE_GROUP_LABELS],
            state="readonly",
        )
        self.usage_group_combo.grid(row=0, column=1, sticky="ew")
        self.usage_group_combo.bind("<<ComboboxSelected>>", self._on_usage_controls_changed)

        self.clear_usage_filters_btn = ttk.Button(
            grp_row,
            text="✕",
            width=3,
            style="Clear.TButton",
            command=self.clear_usage_filters,
        )
        self.clear_usage_filters_btn.grid(row=0, column=2, padx=(4, 0))
        self.clear_usage_filters_btn.state(["disabled"])
        ToolTip(self.clear_usage_filters_btn, "Сбросить фильтры по признакам")

        # Компактные фильтры по признакам (2 колонки + строка сезона)
        filter_defs = (
            ("lighting", "Освещение", USAGE_LIGHTING_OPTIONS, 1, 0),
            ("genre", "Жанр", USAGE_GENRE_OPTIONS, 1, 1),
            ("mood", "Палитра", USAGE_MOOD_OPTIONS, 2, 0),
            ("pace", "Темп", USAGE_PACE_OPTIONS, 2, 1),
        )
        self.usage_filter_combos: dict[str, ttk.Combobox] = {}
        for key, label, options, r, c in filter_defs:
            box = ttk.Frame(controls, style="Card.TFrame")
            padx = (0, 3) if c == 0 else (3, 0)
            box.grid(row=r, column=c, sticky="ew", padx=padx, pady=(0, 4))
            box.columnconfigure(0, weight=1)
            ttk.Label(box, text=label, style="CardMuted.TLabel").grid(row=0, column=0, sticky="w")
            values = [_ALL_FILTER_LABEL] + [title for title, _desc in options.values()]
            cb = ttk.Combobox(
                box,
                textvariable=self.usage_filter_vars[key],
                values=values,
                state="readonly",
            )
            cb.grid(row=1, column=0, sticky="ew")
            cb.bind("<<ComboboxSelected>>", self._on_usage_controls_changed)
            self.usage_filter_combos[key] = cb

        season_row = ttk.Frame(controls, style="Card.TFrame")
        season_row.grid(row=3, column=0, columnspan=2, sticky="ew", pady=(1, 1))
        season_row.columnconfigure(1, weight=1)
        ttk.Label(season_row, text="Сезон:", style="CardMuted.TLabel").grid(
            row=0, column=0, sticky="w", padx=(0, 6)
        )
        season_cb = ttk.Combobox(
            season_row,
            textvariable=self.usage_filter_vars["season"],
            values=[_ALL_FILTER_LABEL] + [title for title, _desc in USAGE_SEASON_OPTIONS.values()],
            state="readonly",
        )
        season_cb.grid(row=0, column=1, sticky="ew")
        season_cb.bind("<<ComboboxSelected>>", self._on_usage_controls_changed)
        self.usage_filter_combos["season"] = season_cb

        ttk.Separator(tab, orient="horizontal").grid(row=1, column=0, sticky="ew")

        tree_wrap = ttk.Frame(tab, style="Card.TFrame", padding=(0, 2, 0, 0))
        tree_wrap.grid(row=2, column=0, sticky="nsew")
        tree_wrap.columnconfigure(0, weight=1)
        tree_wrap.rowconfigure(0, weight=1)

        tree = ttk.Treeview(
            tree_wrap,
            show="tree",
            selectmode="browse",
            style="Recipe.Treeview",
        )
        self._configure_group_tag(tree)
        scroll = ttk.Scrollbar(tree_wrap, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=scroll.set)
        tree.grid(row=0, column=0, sticky="nsew")
        scroll.grid(row=0, column=1, sticky="ns")

        tree.bind("<<TreeviewSelect>>", lambda _e, t=tree: self._on_grouped_select(t))
        tree.bind("<Button-3>", lambda e, t=tree: self._on_grouped_right_click(t, e))

        self.notebook.add(tab, text=tab_title)
        return tree

    def _create_grouped_tree(self, tab_title: str) -> ttk.Treeview:
        tab = ttk.Frame(self.notebook, style="Card.TFrame", padding=(0, 4, 0, 0))
        tab.columnconfigure(0, weight=1)
        tab.rowconfigure(0, weight=1)

        tree = ttk.Treeview(
            tab,
            show="tree",
            selectmode="browse",
            style="Recipe.Treeview",
        )
        self._configure_group_tag(tree)
        scroll = ttk.Scrollbar(tab, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=scroll.set)
        tree.grid(row=0, column=0, sticky="nsew")
        scroll.grid(row=0, column=1, sticky="ns")

        tree.bind("<<TreeviewSelect>>", lambda _e, t=tree: self._on_grouped_select(t))
        tree.bind("<Button-3>", lambda e, t=tree: self._on_grouped_right_click(t, e))

        self.notebook.add(tab, text=tab_title)
        return tree

    @staticmethod
    def _configure_group_tag(tree: ttk.Treeview) -> None:
        tree.tag_configure(
            "group",
            foreground=PALETTE["group_fg"],
            background=PALETTE["group_bg"],
            font=ui_font(10, "bold"),
        )

    def update_theme(self) -> None:
        """Обновляет цвета не-ttk элементов после смены темы."""
        self._configure_group_tag(self.grouped_tree)
        self._configure_group_tag(self.author_tree)
        self._configure_group_tag(self.usage_tree)
        self.refresh()

    def focus_filter(self) -> None:
        """Переводит фокус в поле фильтра."""
        self.filter_entry.focus_set()
        self.filter_entry.select_range(0, tk.END)

    def clear_filter(self) -> None:
        """Сбрасывает строку фильтра."""
        self.filter_var.set("")
        self.filter_entry.focus_set()

    def clear_usage_filters(self) -> None:
        """Сбрасывает все фильтры по признакам на вкладке «Признаки»."""
        for var in self.usage_filter_vars.values():
            var.set(_ALL_FILTER_LABEL)
        self._on_usage_controls_changed()

    def _active_usage_filter_codes(self) -> dict[str, str | None]:
        def _resolve(key: str, options: dict[str, tuple[str, str]]) -> str | None:
            selected = self.usage_filter_vars[key].get()
            if selected == _ALL_FILTER_LABEL:
                return None if key == "season" else ""
            for code, (title, _desc) in options.items():
                if title == selected:
                    return code
            return None if key == "season" else ""

        return {
            "lighting": _resolve("lighting", USAGE_LIGHTING_OPTIONS) or "",
            "genre": _resolve("genre", USAGE_GENRE_OPTIONS) or "",
            "mood": _resolve("mood", USAGE_MOOD_OPTIONS) or "",
            "pace": _resolve("pace", USAGE_PACE_OPTIONS) or "",
            "season": _resolve("season", USAGE_SEASON_OPTIONS),
        }

    def _has_active_usage_filters(self) -> bool:
        return any(var.get() != _ALL_FILTER_LABEL for var in self.usage_filter_vars.values())

    def _on_usage_controls_changed(self, *_args: object) -> None:
        if self._has_active_usage_filters():
            self.clear_usage_filters_btn.state(["!disabled"])
        else:
            self.clear_usage_filters_btn.state(["disabled"])
        self.refresh()
        if not self.usage_tree.selection():
            self.usage_tree.yview_moveto(0.0)

    def _on_tab_changed(self, _event: tk.Event[ttk.Notebook]) -> None:
        self._update_count_label()

    def _update_count_label(self) -> None:
        total = self.storage.count()
        query_active = bool(self.filter_var.get().strip())
        try:
            on_usage_tab = int(self.notebook.index("current")) == 3
        except tk.TclError:
            on_usage_tab = False

        if on_usage_tab and (query_active or self._has_active_usage_filters()):
            self.count_label.configure(text=f"Найдено: {self._usage_shown_count} из {total}")
        elif query_active:
            self.count_label.configure(text=f"Найдено: {self._flat_shown_count} из {total}")
        else:
            self.count_label.configure(text=f"Всего рецептов: {total}")

    def _on_filter_changed(self, *_args: object) -> None:
        has_text = bool(self.filter_var.get().strip())
        if has_text:
            self.clear_filter_btn.state(["!disabled"])
        else:
            self.clear_filter_btn.state(["disabled"])
        self.refresh()

    @staticmethod
    def _populate_grouped_tree(
        tree: ttk.Treeview,
        groups: list[tuple[str, list[Recipe]]],
    ) -> None:
        tree.delete(*tree.get_children())
        for group_name, recipes in groups:
            group_iid = f"group:{group_name}"
            tree.insert(
                "",
                "end",
                iid=group_iid,
                text=f"{group_name} ({len(recipes)})",
                open=True,
                tags=("group",),
            )
            for recipe in recipes:
                tree.insert(
                    group_iid,
                    "end",
                    iid=f"recipe:{recipe.id}",
                    text=recipe.name,
                )

    def _populate_usage_tree(
        self,
        groups: list[tuple[str, str, list[Recipe]]],
    ) -> None:
        self.usage_tree.delete(*self.usage_tree.get_children())
        self._usage_group_icons.clear()
        for group_code, group_label, recipes in groups:
            group_iid = f"group:{group_code or 'all_season'}"
            insert_kwargs: dict[str, object] = {
                "iid": group_iid,
                "text": f" {group_label} ({len(recipes)})" if group_code else f"{group_label} ({len(recipes)})",
                "open": True,
                "tags": ("group",),
            }
            if group_code:
                icon = get_usage_icon(group_code, master=self, size=18)
                self._usage_group_icons.append(icon)
                insert_kwargs["image"] = icon
            self.usage_tree.insert("", "end", **insert_kwargs)
            for recipe in recipes:
                self.usage_tree.insert(
                    group_iid,
                    "end",
                    iid=f"urecipe:{group_code}:{recipe.id}",
                    text=recipe.name,
                )

    def refresh(self, select_id: str | None = None) -> None:
        """Перестраивает все вкладки с учётом текущего фильтра."""
        if select_id is not None:
            self._selected_id = select_id

        query = self.filter_var.get()
        flat_recipes = self.storage.filter_recipes(query)
        grouped_by_base = self.storage.grouped_by_base(query)
        grouped_by_author = self.storage.grouped_by_author(query)

        group_by = _LABEL_TO_USAGE_GROUP.get(self.usage_group_var.get(), "lighting")
        ufilters = self._active_usage_filter_codes()
        usage_filtered = self.storage.filter_recipes_by_usage(
            query,
            lighting=str(ufilters["lighting"] or ""),
            genre=str(ufilters["genre"] or ""),
            mood=str(ufilters["mood"] or ""),
            pace=str(ufilters["pace"] or ""),
            season=ufilters["season"],
        )
        grouped_by_usage = self.storage.grouped_by_usage(
            group_by=group_by,
            query=query,
            lighting=str(ufilters["lighting"] or ""),
            genre=str(ufilters["genre"] or ""),
            mood=str(ufilters["mood"] or ""),
            pace=str(ufilters["pace"] or ""),
            season=ufilters["season"],
        )

        self._flat_shown_count = len(flat_recipes)
        self._usage_shown_count = len(usage_filtered)

        self._suppress_select = True
        try:
            self.flat_tree.delete(*self.flat_tree.get_children())
            for recipe in flat_recipes:
                self.flat_tree.insert("", "end", iid=recipe.id, text=recipe.name)

            self._populate_grouped_tree(self.grouped_tree, grouped_by_base)
            self._populate_grouped_tree(self.author_tree, grouped_by_author)
            self._populate_usage_tree(grouped_by_usage)

            self._sync_tree_selection(self._selected_id)
        finally:
            self._suppress_select = False

        self._update_count_label()

    def select_recipe(self, recipe_id: str | None) -> None:
        """Программно выделяет рецепт на всех вкладках."""
        self._selected_id = recipe_id
        self._suppress_select = True
        try:
            self._sync_tree_selection(recipe_id)
        finally:
            self._suppress_select = False

    @staticmethod
    def _extract_recipe_id(iid: str) -> str | None:
        if iid.startswith("recipe:"):
            return iid.removeprefix("recipe:")
        if iid.startswith("urecipe:"):
            parts = iid.split(":", 2)
            return parts[2] if len(parts) == 3 else None
        return None

    def _find_usage_iid(self, recipe_id: str | None) -> str | None:
        if not recipe_id:
            return None
        # Сохраняем текущее выделение, если оно уже указывает на этот же рецепт
        current = self.usage_tree.selection()
        if current and self._extract_recipe_id(current[0]) == recipe_id:
            return current[0]
        suffix = f":{recipe_id}"
        for group_iid in self.usage_tree.get_children(""):
            for child_iid in self.usage_tree.get_children(group_iid):
                if child_iid.endswith(suffix):
                    return child_iid
        return None

    @staticmethod
    def _sync_single_tree(tree: ttk.Treeview, iid: str | None) -> None:
        if iid and tree.exists(iid):
            if tree.selection() != (iid,):
                tree.selection_set(iid)
            tree.see(iid)
            parent = tree.parent(iid)
            if parent and tree.index(iid) <= 2:
                tree.see(parent)
        elif tree.selection():
            tree.selection_remove(tree.selection())

    def _sync_tree_selection(self, recipe_id: str | None) -> None:
        self._sync_single_tree(self.flat_tree, recipe_id)
        grouped_iid = f"recipe:{recipe_id}" if recipe_id else None
        self._sync_single_tree(self.grouped_tree, grouped_iid)
        self._sync_single_tree(self.author_tree, grouped_iid)
        self._sync_single_tree(self.usage_tree, self._find_usage_iid(recipe_id))

    def _all_trees_synced(self, recipe_id: str) -> bool:
        grouped_iid = f"recipe:{recipe_id}"
        usage_iid = self._find_usage_iid(recipe_id)
        checks = (
            (self.flat_tree, recipe_id),
            (self.grouped_tree, grouped_iid),
            (self.author_tree, grouped_iid),
            (self.usage_tree, usage_iid),
        )
        return all(
            (iid is None or tree.selection() == (iid,) or not tree.exists(iid))
            for tree, iid in checks
        )

    def _apply_user_selection(self, recipe_id: str) -> None:
        if recipe_id == self._selected_id and self._all_trees_synced(recipe_id):
            return
        self._selected_id = recipe_id
        self._suppress_select = True
        try:
            self._sync_tree_selection(recipe_id)
        finally:
            self._suppress_select = False
        self.on_select(recipe_id)

    def _on_flat_select(self, _event: tk.Event[ttk.Treeview]) -> None:
        if self._suppress_select:
            return
        sel = self.flat_tree.selection()
        if not sel:
            return
        self._apply_user_selection(sel[0])

    def _on_grouped_select(self, tree: ttk.Treeview) -> None:
        if self._suppress_select:
            return
        sel = tree.selection()
        if not sel:
            return
        recipe_id = self._extract_recipe_id(sel[0])
        if recipe_id is None:
            # Клик по заголовку группы не сбрасывает текущий открытый рецепт
            return
        self._apply_user_selection(recipe_id)

    def collapse_other_groups(
        self,
        active_group_iid: str,
        tree: ttk.Treeview | None = None,
    ) -> None:
        """Сворачивает все группы в указанном дереве, кроме активной."""
        target = tree or self.grouped_tree
        if not active_group_iid.startswith("group:") or not target.exists(active_group_iid):
            return
        for group_iid in target.get_children(""):
            target.item(group_iid, open=(group_iid == active_group_iid))
        target.see(active_group_iid)

    def _on_grouped_right_click(
        self,
        tree: ttk.Treeview,
        event: tk.Event[ttk.Treeview],
    ) -> str | None:
        row_iid = tree.identify_row(event.y)
        if not row_iid or not row_iid.startswith("group:"):
            return None
        self.collapse_other_groups(row_iid, tree=tree)
        return "break"
