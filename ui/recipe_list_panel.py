"""Левая панель: общий фильтр и вкладки списка, группировки по базовому рецепту и по автору."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk
import tkinter.font as tkfont
from typing import Callable

from models import Recipe
from storage import RecipeStorage
from .theme import PALETTE, ToolTip, ui_font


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

        self.filter_var = tk.StringVar()
        self.filter_var.trace_add("write", self._on_filter_changed)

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

        # Счётчик рецептов внизу карточки
        ttk.Separator(card, orient="horizontal").grid(row=1, column=0, sticky="ew")
        footer = ttk.Frame(card, style="Card.TFrame", padding=(12, 7, 12, 7))
        footer.grid(row=2, column=0, sticky="ew")
        self.count_label = ttk.Label(footer, text="", style="CardMuted.TLabel")
        self.count_label.pack(anchor="w")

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

    def focus_filter(self) -> None:
        """Переводит фокус в поле фильтра."""
        self.filter_entry.focus_set()
        self.filter_entry.select_range(0, tk.END)

    def clear_filter(self) -> None:
        """Сбрасывает строку фильтра."""
        self.filter_var.set("")
        self.filter_entry.focus_set()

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

    def refresh(self, select_id: str | None = None) -> None:
        """Перестраивает все вкладки с учётом текущего фильтра."""
        if select_id is not None:
            self._selected_id = select_id

        query = self.filter_var.get()
        flat_recipes = self.storage.filter_recipes(query)
        grouped_by_base = self.storage.grouped_by_base(query)
        grouped_by_author = self.storage.grouped_by_author(query)

        self._suppress_select = True
        try:
            self.flat_tree.delete(*self.flat_tree.get_children())
            for recipe in flat_recipes:
                self.flat_tree.insert("", "end", iid=recipe.id, text=recipe.name)

            self._populate_grouped_tree(self.grouped_tree, grouped_by_base)
            self._populate_grouped_tree(self.author_tree, grouped_by_author)

            self._sync_tree_selection(self._selected_id)
        finally:
            self._suppress_select = False

        total = self.storage.count()
        shown = len(flat_recipes)
        if query.strip():
            self.count_label.configure(text=f"Найдено: {shown} из {total}")
        else:
            self.count_label.configure(text=f"Всего рецептов: {total}")

    def select_recipe(self, recipe_id: str | None) -> None:
        """Программно выделяет рецепт на всех вкладках."""
        self._selected_id = recipe_id
        self._suppress_select = True
        try:
            self._sync_tree_selection(recipe_id)
        finally:
            self._suppress_select = False

    @staticmethod
    def _sync_single_tree(tree: ttk.Treeview, iid: str | None) -> None:
        if iid and tree.exists(iid):
            if tree.selection() != (iid,):
                tree.selection_set(iid)
            tree.see(iid)
        elif tree.selection():
            tree.selection_remove(tree.selection())

    def _sync_tree_selection(self, recipe_id: str | None) -> None:
        self._sync_single_tree(self.flat_tree, recipe_id)
        grouped_iid = f"recipe:{recipe_id}" if recipe_id else None
        self._sync_single_tree(self.grouped_tree, grouped_iid)
        self._sync_single_tree(self.author_tree, grouped_iid)

    def _all_trees_synced(self, recipe_id: str) -> bool:
        grouped_iid = f"recipe:{recipe_id}"
        checks = (
            (self.flat_tree, recipe_id),
            (self.grouped_tree, grouped_iid),
            (self.author_tree, grouped_iid),
        )
        return all(
            (tree.selection() == (iid,) or not tree.exists(iid))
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
        iid = sel[0]
        if not iid.startswith("recipe:"):
            # Клик по заголовку группы не сбрасывает текущий открытый рецепт
            return
        self._apply_user_selection(iid.removeprefix("recipe:"))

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
