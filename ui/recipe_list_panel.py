"""Левая панель: общий фильтр, вкладки алфавитного списка и дерева по базовым рецептам."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk
import tkinter.font as tkfont
from typing import Callable

from storage import RecipeStorage
from .theme import PALETTE


class RecipeListPanel(ttk.Frame):
    """Панель навигации по рецептам с фильтром, плоским списком и группировкой."""

    def __init__(
        self,
        parent: tk.Misc,
        storage: RecipeStorage,
        on_select: Callable[[str], None],
    ) -> None:
        super().__init__(parent, padding=(10, 10, 6, 10))
        self.storage = storage
        self.on_select = on_select

        self._selected_id: str | None = None
        self._suppress_select = False

        self.filter_var = tk.StringVar()
        self.filter_var.trace_add("write", self._on_filter_changed)

        self._build_ui()
        self.refresh()

    def _build_ui(self) -> None:
        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)

        # Общее поле фильтра по имени рецепта для обеих вкладок
        filter_frame = ttk.Frame(self)
        filter_frame.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        filter_frame.columnconfigure(1, weight=1)

        ttk.Label(filter_frame, text="Фильтр:", style="Muted.TLabel").grid(
            row=0, column=0, sticky="w", padx=(0, 6)
        )

        self.filter_entry = ttk.Entry(filter_frame, textvariable=self.filter_var)
        self.filter_entry.grid(row=0, column=1, sticky="ew")

        self.clear_filter_btn = ttk.Button(
            filter_frame,
            text="✕",
            width=3,
            command=self.clear_filter,
        )
        self.clear_filter_btn.grid(row=0, column=2, padx=(4, 0))
        self.clear_filter_btn.state(["disabled"])

        # Вкладки: алфавитный список и дерево по базовому рецепту
        self.notebook = ttk.Notebook(self)
        self.notebook.grid(row=1, column=0, sticky="nsew")

        # Вкладка 1: По алфавиту
        flat_tab = ttk.Frame(self.notebook, style="Card.TFrame")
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

        self.notebook.add(flat_tab, text="По алфавиту")

        # Вкладка 2: По базовому рецепту
        grouped_tab = ttk.Frame(self.notebook, style="Card.TFrame")
        grouped_tab.columnconfigure(0, weight=1)
        grouped_tab.rowconfigure(0, weight=1)

        self.grouped_tree = ttk.Treeview(
            grouped_tab,
            show="tree",
            selectmode="browse",
            style="Recipe.Treeview",
        )
        family = tkfont.nametofont("TkDefaultFont").actual("family")
        self.grouped_tree.tag_configure(
            "group",
            foreground=PALETTE["group_fg"],
            font=(family, 10, "bold"),
        )
        grouped_scroll = ttk.Scrollbar(
            grouped_tab, orient="vertical", command=self.grouped_tree.yview
        )
        self.grouped_tree.configure(yscrollcommand=grouped_scroll.set)
        self.grouped_tree.grid(row=0, column=0, sticky="nsew")
        grouped_scroll.grid(row=0, column=1, sticky="ns")
        self.grouped_tree.bind("<<TreeviewSelect>>", self._on_grouped_select)
        self.grouped_tree.bind("<Button-3>", self._on_grouped_right_click)

        self.notebook.add(grouped_tab, text="По базовому рецепту")

        # Счётчик рецептов внизу
        self.count_label = ttk.Label(self, text="", style="Muted.TLabel")
        self.count_label.grid(row=2, column=0, sticky="w", pady=(6, 0))

    def update_theme(self) -> None:
        """Обновляет цвета не-ttk элементов после смены темы."""
        family = tkfont.nametofont("TkDefaultFont").actual("family")
        self.grouped_tree.tag_configure(
            "group",
            foreground=PALETTE["group_fg"],
            font=(family, 10, "bold"),
        )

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

    def refresh(self, select_id: str | None = None) -> None:
        """Перестраивает оба дерева с учётом текущего фильтра."""
        if select_id is not None:
            self._selected_id = select_id

        query = self.filter_var.get()
        flat_recipes = self.storage.filter_recipes(query)
        grouped_recipes = self.storage.grouped_by_base(query)

        self._suppress_select = True
        try:
            # 1. Плоский алфавитный список
            self.flat_tree.delete(*self.flat_tree.get_children())
            for recipe in flat_recipes:
                self.flat_tree.insert("", "end", iid=recipe.id, text=recipe.name)

            # 2. Дерево с группировкой по базовому рецепту
            self.grouped_tree.delete(*self.grouped_tree.get_children())
            for group_name, recipes in grouped_recipes:
                group_iid = f"group:{group_name}"
                self.grouped_tree.insert(
                    "",
                    "end",
                    iid=group_iid,
                    text=f"{group_name} ({len(recipes)})",
                    open=True,
                    tags=("group",),
                )
                for recipe in recipes:
                    self.grouped_tree.insert(
                        group_iid,
                        "end",
                        iid=f"recipe:{recipe.id}",
                        text=recipe.name,
                    )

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
        """Программно выделяет рецепт в обоих деревьях."""
        self._selected_id = recipe_id
        self._suppress_select = True
        try:
            self._sync_tree_selection(recipe_id)
        finally:
            self._suppress_select = False

    def _sync_tree_selection(self, recipe_id: str | None) -> None:
        if recipe_id and self.flat_tree.exists(recipe_id):
            if self.flat_tree.selection() != (recipe_id,):
                self.flat_tree.selection_set(recipe_id)
            self.flat_tree.see(recipe_id)
        elif self.flat_tree.selection():
            self.flat_tree.selection_remove(self.flat_tree.selection())

        grouped_iid = f"recipe:{recipe_id}" if recipe_id else ""
        if grouped_iid and self.grouped_tree.exists(grouped_iid):
            if self.grouped_tree.selection() != (grouped_iid,):
                self.grouped_tree.selection_set(grouped_iid)
            self.grouped_tree.see(grouped_iid)
        elif self.grouped_tree.selection():
            self.grouped_tree.selection_remove(self.grouped_tree.selection())

    def _on_flat_select(self, _event: tk.Event[ttk.Treeview]) -> None:
        if self._suppress_select:
            return
        sel = self.flat_tree.selection()
        if not sel:
            return
        recipe_id = sel[0]
        grouped_iid = f"recipe:{recipe_id}"
        grouped_already_synced = (
            self.grouped_tree.selection() == (grouped_iid,)
            or not self.grouped_tree.exists(grouped_iid)
        )
        if recipe_id == self._selected_id and grouped_already_synced:
            return

        self._selected_id = recipe_id
        self._suppress_select = True
        try:
            if (
                self.grouped_tree.exists(grouped_iid)
                and self.grouped_tree.selection() != (grouped_iid,)
            ):
                self.grouped_tree.selection_set(grouped_iid)
                self.grouped_tree.see(grouped_iid)
        finally:
            self._suppress_select = False
        self.on_select(recipe_id)

    def _on_grouped_select(self, _event: tk.Event[ttk.Treeview]) -> None:
        if self._suppress_select:
            return
        sel = self.grouped_tree.selection()
        if not sel:
            return
        iid = sel[0]
        if not iid.startswith("recipe:"):
            # Клик по заголовку группы не сбрасывает текущий открытый рецепт
            return
        recipe_id = iid.removeprefix("recipe:")
        flat_already_synced = (
            self.flat_tree.selection() == (recipe_id,)
            or not self.flat_tree.exists(recipe_id)
        )
        if recipe_id == self._selected_id and flat_already_synced:
            return

        self._selected_id = recipe_id
        self._suppress_select = True
        try:
            if (
                self.flat_tree.exists(recipe_id)
                and self.flat_tree.selection() != (recipe_id,)
            ):
                self.flat_tree.selection_set(recipe_id)
                self.flat_tree.see(recipe_id)
        finally:
            self._suppress_select = False
        self.on_select(recipe_id)

    def collapse_other_groups(self, active_group_iid: str) -> None:
        """Сворачивает все группы в дереве, кроме указанной активной группы."""
        if not active_group_iid.startswith("group:") or not self.grouped_tree.exists(active_group_iid):
            return
        for group_iid in self.grouped_tree.get_children(""):
            self.grouped_tree.item(group_iid, open=(group_iid == active_group_iid))
        self.grouped_tree.see(active_group_iid)

    def _on_grouped_right_click(self, event: tk.Event[ttk.Treeview]) -> str | None:
        row_iid = self.grouped_tree.identify_row(event.y)
        if not row_iid or not row_iid.startswith("group:"):
            return None
        self.collapse_other_groups(row_iid)
        return "break"
