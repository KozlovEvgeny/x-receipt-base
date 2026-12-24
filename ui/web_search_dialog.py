"""Диалоговое окно поиска рецептов Fujifilm в сети и добавления их в базу."""

from __future__ import annotations

import queue
import threading
import tkinter as tk
from tkinter import ttk
import tkinter.font as tkfont
from typing import Callable

from models import Recipe, format_signed_int, format_tone_value
from web_search import (
    RecipeParseError,
    WebRecipeHit,
    WebSearchClient,
    WebSearchError,
)
from .theme import PALETTE


class WebSearchDialog(tk.Toplevel):
    """Модальное окно для поиска рецепта по названию в интернете и импорта в базу."""

    def __init__(
        self,
        parent: tk.Misc,
        client: WebSearchClient,
        on_add_direct: Callable[[Recipe], None],
        on_open_in_editor: Callable[[Recipe], None],
        initial_query: str = "",
    ) -> None:
        super().__init__(parent)
        self.client = client
        self.on_add_direct = on_add_direct
        self.on_open_in_editor = on_open_in_editor

        self._hits: dict[str, WebRecipeHit] = {}
        self._parsed_cache: dict[tuple[str, bool], Recipe] = {}
        self._selected_recipe: Recipe | None = None
        self._search_seq = 0
        self._fetch_seq = 0
        self._worker_queue: queue.Queue[Callable[[], None]] = queue.Queue()
        self._poll_after_id: str | None = None

        self.title("Поиск рецепта в сети — X Receipt Base")
        self.geometry("860x580")
        self.minsize(680, 480)
        self.configure(bg=PALETTE["bg"])

        self.transient(parent.winfo_toplevel())
        self.grab_set()

        self.query_var = tk.StringVar(value=initial_query)
        self.translate_var = tk.BooleanVar(value=self.client.auto_translate)
        self.status_var = tk.StringVar(
            value="Введите название (например: Portra, Kodachrome, Reala) и нажмите «Найти»."
        )

        self._build_ui()
        self.bind("<Escape>", lambda _e: self.destroy())
        self._poll_worker_queue()
        self.search_entry.focus_set()
        if initial_query.strip():
            self.search_entry.select_range(0, tk.END)

    def destroy(self) -> None:
        if self._poll_after_id is not None:
            try:
                self.after_cancel(self._poll_after_id)
            except tk.TclError:
                pass
            self._poll_after_id = None
        super().destroy()

    def _poll_worker_queue(self) -> None:
        while True:
            try:
                cb = self._worker_queue.get_nowait()
            except queue.Empty:
                break
            cb()
        if self.winfo_exists():
            self._poll_after_id = self.after(30, self._poll_worker_queue)

    def _build_ui(self) -> None:
        self.columnconfigure(0, weight=1)
        self.rowconfigure(2, weight=1)

        # Строка поиска
        top = ttk.Frame(self, padding=(16, 14, 16, 6))
        top.grid(row=0, column=0, sticky="ew")
        top.columnconfigure(1, weight=1)

        ttk.Label(top, text="Название рецепта:").grid(row=0, column=0, sticky="w", padx=(0, 8))

        self.search_entry = ttk.Entry(top, textvariable=self.query_var)
        self.search_entry.grid(row=0, column=1, sticky="ew")
        self.search_entry.bind("<Return>", lambda _e: self.start_search())

        self.search_btn = ttk.Button(
            top,
            text="Найти",
            style="Accent.TButton",
            command=self.start_search,
        )
        self.search_btn.grid(row=0, column=2, padx=(8, 0))

        # Статус поиска
        status_frame = ttk.Frame(self, padding=(16, 0, 16, 8))
        status_frame.grid(row=1, column=0, sticky="ew")
        ttk.Label(status_frame, textvariable=self.status_var, style="Muted.TLabel").pack(anchor="w")

        # Основная область: результаты слева + предпросмотр справа
        paned = ttk.PanedWindow(self, orient="horizontal")
        paned.grid(row=2, column=0, sticky="nsew", padx=16, pady=(0, 12))

        left_border = ttk.Frame(paned, style="CardBorder.TFrame", padding=1)
        left_border.columnconfigure(0, weight=1)
        left_border.rowconfigure(0, weight=1)

        left = ttk.Frame(left_border, style="Card.TFrame")
        left.grid(row=0, column=0, sticky="nsew")
        left.columnconfigure(0, weight=1)
        left.rowconfigure(0, weight=1)

        self.results_tree = ttk.Treeview(
            left,
            columns=("source", "sensor"),
            selectmode="browse",
            style="Recipe.Treeview",
        )
        self.results_tree.heading("#0", text="Рецепт", anchor="w")
        self.results_tree.heading("source", text="Источник", anchor="w")
        self.results_tree.heading("sensor", text="Сенсор", anchor="w")
        self.results_tree.column("#0", width=220, stretch=True)
        self.results_tree.column("source", width=105, stretch=False)
        self.results_tree.column("sensor", width=105, stretch=False)

        tree_scroll = ttk.Scrollbar(left, orient="vertical", command=self.results_tree.yview)
        self.results_tree.configure(yscrollcommand=tree_scroll.set)
        self.results_tree.grid(row=0, column=0, sticky="nsew")
        tree_scroll.grid(row=0, column=1, sticky="ns")

        self.results_tree.bind("<<TreeviewSelect>>", self._on_result_selected)
        self.results_tree.bind("<Double-1>", self._on_double_click)

        right_border = ttk.Frame(paned, style="CardBorder.TFrame", padding=1)
        right_border.columnconfigure(0, weight=1)
        right_border.rowconfigure(0, weight=1)

        right = ttk.Frame(right_border, style="Card.TFrame", padding=(14, 12))
        right.grid(row=0, column=0, sticky="nsew")
        right.columnconfigure(0, weight=1)
        right.rowconfigure(1, weight=1)

        ttk.Label(right, text="ПРЕДПРОСМОТР РЕЦЕПТА", style="Eyebrow.TLabel").grid(
            row=0, column=0, sticky="w", pady=(0, 8)
        )

        preview_wrap = tk.Frame(
            right,
            bg=PALETTE["surface_alt"],
            highlightbackground=PALETTE["border"],
            highlightthickness=1,
            padx=2,
            pady=2,
        )
        preview_wrap.grid(row=1, column=0, sticky="nsew")
        preview_wrap.columnconfigure(0, weight=1)
        preview_wrap.rowconfigure(0, weight=1)

        text_font = tkfont.nametofont("TkTextFont")
        self.preview_text = tk.Text(
            preview_wrap,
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
            spacing1=2,
            spacing2=3,
            spacing3=2,
        )
        preview_scroll = ttk.Scrollbar(preview_wrap, orient="vertical", command=self.preview_text.yview)
        self.preview_text.configure(yscrollcommand=preview_scroll.set)
        self.preview_text.grid(row=0, column=0, sticky="nsew")
        preview_scroll.grid(row=0, column=1, sticky="ns")

        self._set_preview_message("Выберите найденный рецепт слева, чтобы загрузить его параметры.")

        paned.add(left_border, weight=3)
        paned.add(right_border, weight=2)

        # Нижние кнопки действий
        bottom = ttk.Frame(self, padding=(16, 0, 16, 14))
        bottom.grid(row=3, column=0, sticky="ew")
        bottom.columnconfigure(0, weight=1)

        self.translate_check = ttk.Checkbutton(
            bottom,
            text="Переводить описание на русский",
            variable=self.translate_var,
            command=self._on_translate_toggled,
        )
        self.translate_check.grid(row=0, column=0, sticky="w")

        btn_box = ttk.Frame(bottom)
        btn_box.grid(row=0, column=1, sticky="e")

        self.edit_before_btn = ttk.Button(
            btn_box,
            text="Открыть в редакторе",
            style="Subtle.TButton",
            command=self._open_in_editor,
        )
        self.edit_before_btn.pack(side="left", padx=(0, 6))

        self.add_btn = ttk.Button(
            btn_box,
            text="Добавить в базу",
            style="Accent.TButton",
            command=self._add_selected,
        )
        self.add_btn.pack(side="left", padx=(0, 6))

        ttk.Button(btn_box, text="Закрыть", style="Subtle.TButton", command=self.destroy).pack(side="left")

        self._set_action_buttons_enabled(False)

    def _set_action_buttons_enabled(self, enabled: bool) -> None:
        state_flag = "!disabled" if enabled else "disabled"
        self.add_btn.state([state_flag])
        self.edit_before_btn.state([state_flag])

    def _set_preview_message(self, text: str) -> None:
        self.preview_text.configure(state="normal", fg=PALETTE["text_muted"])
        self.preview_text.delete("1.0", "end")
        self.preview_text.insert("1.0", text)
        self.preview_text.configure(state="disabled")

    def _show_preview_recipe(self, recipe: Recipe) -> None:
        lines = [
            f"{recipe.name}",
            f"Базовый рецепт: {recipe.film_simulation}",
            f"Сенсор: {recipe.sensor}",
            "",
            f"Dynamic Range: {recipe.dynamic_range}",
            f"Grain Effect: {recipe.grain_effect}",
            f"Color Chrome Effect: {recipe.color_chrome_effect}",
            f"Color Chrome FX Blue: {recipe.color_chrome_fx_blue}",
            f"White Balance: {recipe.wb_display()}",
            f"Highlights: {format_tone_value(recipe.highlights)}  |  Shadows: {format_tone_value(recipe.shadows)}",
            f"Color: {format_signed_int(recipe.color)}  |  Sharpness: {format_signed_int(recipe.sharpness)}",
            f"High ISO NR: {format_signed_int(recipe.noise_reduction)}  |  Clarity: {format_signed_int(recipe.clarity)}",
            f"ISO: {recipe.iso}",
            f"Экспокоррекция: {recipe.exposure_compensation}",
        ]
        if recipe.notes:
            lines.extend(["", "Заметки и источник:", recipe.notes])

        self.preview_text.configure(state="normal", fg=PALETTE["text"])
        self.preview_text.delete("1.0", "end")
        self.preview_text.insert("1.0", "\n".join(lines))
        self.preview_text.configure(state="disabled")

    def start_search(self) -> None:
        """Запускает асинхронный поиск рецептов по введённому названию."""
        query = self.query_var.get().strip()
        if not query:
            self.status_var.set("Введите название рецепта для поиска.")
            self.search_entry.focus_set()
            return

        self._search_seq += 1
        seq = self._search_seq
        self._selected_recipe = None
        self._set_action_buttons_enabled(False)
        self.search_btn.state(["disabled"])
        self.results_tree.delete(*self.results_tree.get_children())
        self._hits.clear()
        self.status_var.set(f"Поиск «{query}» в Fuji X Weekly и Film.Recipes...")
        self._set_preview_message("Выполняется поиск в сети...")

        def worker() -> None:
            try:
                hits = self.client.search(query)
                self._schedule_if_alive(lambda: self._on_search_done(seq, hits, None))
            except Exception as exc:
                self._schedule_if_alive(lambda: self._on_search_done(seq, [], str(exc)))

        threading.Thread(target=worker, daemon=True).start()

    def _schedule_if_alive(self, callback: Callable[[], None]) -> None:
        self._worker_queue.put(callback)

    def _on_search_done(self, seq: int, hits: list[WebRecipeHit], error: str | None) -> None:
        if seq != self._search_seq:
            return
        self.search_btn.state(["!disabled"])

        if error:
            self.status_var.set(f"Ошибка поиска: {error}")
            self._set_preview_message("Не удалось выполнить поиск. Проверьте подключение к интернету.")
            return

        if not hits:
            self.status_var.set("По вашему запросу рецепты не найдены.")
            self._set_preview_message("Ничего не найдено. Попробуйте более короткое английское название (например, Portra или Chrome).")
            return

        for idx, hit in enumerate(hits):
            iid = f"hit:{idx}"
            self._hits[iid] = hit
            self.results_tree.insert(
                "",
                "end",
                iid=iid,
                text=hit.title,
                values=(hit.source, hit.sensor_hint),
            )

        self.status_var.set(f"Найдено рецептов: {len(hits)}. Выберите нужный для предпросмотра.")
        first_iid = "hit:0"
        self.results_tree.selection_set(first_iid)
        self.results_tree.see(first_iid)

    def _on_translate_toggled(self) -> None:
        self.client.auto_translate = bool(self.translate_var.get())
        if self.results_tree.selection():
            self._load_selected_hit()

    def _on_result_selected(self, _event: tk.Event[ttk.Treeview]) -> None:
        self._load_selected_hit()

    def _load_selected_hit(self) -> None:
        sel = self.results_tree.selection()
        if not sel:
            return
        iid = sel[0]
        hit = self._hits.get(iid)
        if hit is None:
            return

        translate = bool(self.translate_var.get())
        cache_key = (hit.url, translate)
        if cache_key in self._parsed_cache:
            recipe = self._parsed_cache[cache_key]
            self._selected_recipe = recipe
            self._show_preview_recipe(recipe)
            self._set_action_buttons_enabled(True)
            return

        self._fetch_seq += 1
        seq = self._fetch_seq
        self._selected_recipe = None
        self._set_action_buttons_enabled(False)
        if translate:
            self.status_var.set(f"Загрузка и перевод параметров «{hit.title}»...")
            self._set_preview_message("Загрузка, разбор и перевод описания на русский...")
        else:
            self.status_var.set(f"Загрузка параметров «{hit.title}»...")
            self._set_preview_message("Загрузка и разбор параметров рецепта...")

        def worker() -> None:
            try:
                recipe = self.client.fetch_and_parse(hit, translate=translate)
                self._schedule_if_alive(
                    lambda: self._on_fetch_done(seq, hit, translate, recipe, None)
                )
            except (WebSearchError, RecipeParseError) as exc:
                self._schedule_if_alive(
                    lambda: self._on_fetch_done(seq, hit, translate, None, str(exc))
                )
            except Exception as exc:
                self._schedule_if_alive(
                    lambda: self._on_fetch_done(seq, hit, translate, None, str(exc))
                )

        threading.Thread(target=worker, daemon=True).start()

    def _on_fetch_done(
        self,
        seq: int,
        hit: WebRecipeHit,
        translate: bool,
        recipe: Recipe | None,
        error: str | None,
    ) -> None:
        if seq != self._fetch_seq:
            return
        if error or recipe is None:
            self._selected_recipe = None
            self._set_action_buttons_enabled(False)
            self.status_var.set(f"Не удалось импортировать «{hit.title}».")
            self._set_preview_message(
                f"Ошибка разбора рецепта:\n{error or 'Неизвестная ошибка'}\n\n"
                f"Ссылка: {hit.url}"
            )
            return

        self._parsed_cache[(hit.url, translate)] = recipe
        self._selected_recipe = recipe
        self._show_preview_recipe(recipe)
        self._set_action_buttons_enabled(True)
        self.status_var.set(f"Рецепт «{recipe.name}» готов к добавлению.")

    def _on_double_click(self, _event: tk.Event[ttk.Treeview]) -> None:
        if self._selected_recipe is not None:
            self._add_selected()

    def _add_selected(self) -> None:
        if self._selected_recipe is None:
            return
        recipe = self._selected_recipe
        self.destroy()
        self.on_add_direct(recipe)

    def _open_in_editor(self) -> None:
        if self._selected_recipe is None:
            return
        recipe = self._selected_recipe
        self.destroy()
        self.on_open_in_editor(recipe)
