"""Главное окно приложения X Receipt Base."""

from __future__ import annotations

import json
from pathlib import Path
import re
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from models import Recipe
from storage import RecipeStorage
from web_search import WebSearchClient
from .recipe_detail_panel import RecipeDetailPanel
from .recipe_list_panel import RecipeListPanel
from .theme import THEME_LABELS, ToolTip, apply_theme, normalize_theme_name
from .web_search_dialog import WebSearchDialog

APP_TITLE = "X Receipt Base"
APP_VERSION = "0.3.1"
_LABEL_TO_THEME = {label: name for name, label in THEME_LABELS.items()}


class XReceiptBaseApp(tk.Tk):
    """Главное окно сборника рецептов Fujifilm X-Trans IV / V."""

    def __init__(
        self,
        storage: RecipeStorage | None = None,
        web_client: WebSearchClient | None = None,
    ) -> None:
        super().__init__(className="x-receipt-base")
        self.storage = storage or RecipeStorage()
        self.web_client = web_client or WebSearchClient()
        self._selected_id: str | None = None
        self._theme_name = normalize_theme_name(self.storage.load_theme())
        self._icon_image: tk.PhotoImage | None = None
        self._window_state = self.storage.load_window_state()
        self._last_normal_geometry: str | None = self._sanitize_geometry(
            self._window_state.get("geometry")
        )
        self._state_saved = False

        self.title(APP_TITLE)
        self.minsize(840, 540)
        self.geometry(self._last_normal_geometry or "1120x740")
        if self._window_state.get("zoomed"):
            try:
                self.attributes("-zoomed", True)
            except tk.TclError:
                pass
        self._apply_window_icon()

        apply_theme(self, self._theme_name)
        self._build_ui()
        self._restore_tab_state()
        self._bind_shortcuts()
        self.bind("<Configure>", self._on_window_configure)

        self.protocol("WM_DELETE_WINDOW", self._on_close)

        # Выбрать первый доступный рецепт при запуске
        initial_list = self.storage.filter_recipes()
        if initial_list:
            self._select_recipe_by_id(initial_list[0].id)
        else:
            self.detail_panel.show_empty()

    def _build_ui(self) -> None:
        self.columnconfigure(0, weight=1)
        self.rowconfigure(0, weight=1)

        self.paned = ttk.PanedWindow(self, orient="horizontal")
        self.paned.grid(row=0, column=0, sticky="nsew")

        self.list_panel = RecipeListPanel(
            self.paned,
            storage=self.storage,
            on_select=self._on_list_select,
            on_import=self.import_recipes,
            on_export=self.export_recipes,
            on_reset=self.reset_database,
        )
        self.detail_panel = RecipeDetailPanel(
            self.paned,
            on_save=self._on_save_recipe,
            on_delete=self.delete_selected_recipe,
            on_duplicate=self.duplicate_recipe,
            on_new=self.create_new_recipe,
            on_cancel_edit=self._on_cancel_edit,
            on_web_search=self.open_web_search,
            get_authors=self.storage.known_authors,
        )

        self.paned.add(self.list_panel, weight=1)
        self.paned.add(self.detail_panel, weight=3)

        # Установка сохранённой или начальной ширины левой панели после отрисовки
        self._sash_applied = False
        self.paned.bind("<Configure>", self._on_paned_configure, add="+")
        self._sash_after_id: str | None = self.after(50, lambda: self._set_initial_sash(self.paned))

        # Нижняя строка состояния и выбор темы в стиле Just Photo Copier
        ttk.Separator(self, orient="horizontal").grid(row=1, column=0, sticky="ew")
        status_bar = ttk.Frame(self, style="StatusBar.TFrame", padding=(12, 5, 12, 5))
        status_bar.grid(row=2, column=0, sticky="ew")
        status_bar.columnconfigure(0, weight=1)

        self.status_var = tk.StringVar(
            value=f"{APP_TITLE} v{APP_VERSION}  ·  База: {self.storage.path}  ·  Ctrl+N — новый  ·  Ctrl+F — фильтр  ·  Ctrl+S — сохранить"
        )
        ttk.Label(status_bar, textvariable=self.status_var, style="StatusMuted.TLabel").grid(
            row=0, column=0, sticky="w"
        )

        theme_box = ttk.Frame(status_bar, style="StatusBar.TFrame")
        theme_box.grid(row=0, column=1, sticky="e", padx=(12, 0))

        ttk.Label(theme_box, text="Тема:", style="StatusMuted.TLabel").pack(side="left", padx=(0, 6))
        self.theme_var = tk.StringVar(value=THEME_LABELS[self._theme_name])
        self.theme_combo = ttk.Combobox(
            theme_box,
            textvariable=self.theme_var,
            values=list(THEME_LABELS.values()),
            state="readonly",
            width=10,
        )
        self.theme_combo.pack(side="left")
        self.theme_combo.bind("<<ComboboxSelected>>", self._on_theme_selected)
        ToolTip(self.theme_combo, "Светлая, тёмная или нейтрально-серая тема оформления")

    def _apply_window_icon(self) -> None:
        """Устанавливает иконку окна и панели задач (совпадает с .desktop файлом)."""
        icon_path = Path(__file__).resolve().parent.parent / "x-receipt-base.png"
        if not icon_path.exists():
            return
        try:
            self._icon_image = tk.PhotoImage(file=str(icon_path))
            self.iconphoto(True, self._icon_image)
        except tk.TclError:
            self._icon_image = None

    @property
    def current_theme(self) -> str:
        """Возвращает текущую тему ('light' или 'dark')."""
        return self._theme_name

    def _on_theme_selected(self, _event: tk.Event[ttk.Combobox]) -> None:
        chosen = _LABEL_TO_THEME.get(self.theme_var.get(), "light")
        self.theme_combo.selection_clear()
        self.set_theme(chosen)

    def set_theme(self, theme_name: str) -> None:
        """Переключает тему оформления ('light', 'dark' или 'gray') и сохраняет выбор."""
        resolved = normalize_theme_name(theme_name)
        self._theme_name = resolved
        self.theme_var.set(THEME_LABELS[resolved])
        apply_theme(self, resolved)
        self.list_panel.update_theme()
        self.detail_panel.update_theme()
        self.storage.save_theme(resolved)

    def _sanitize_geometry(self, raw_geom: object) -> str | None:
        if not isinstance(raw_geom, str):
            return None
        match = re.match(r"^(\d+)x(\d+)(?:([+-]-?\d+)([+-]-?\d+))?$", raw_geom.strip())
        if not match:
            return None

        w = max(840, int(match.group(1)))
        h = max(540, int(match.group(2)))
        max_w = max(self.winfo_screenwidth(), self.winfo_vrootwidth(), 840)
        max_h = max(self.winfo_screenheight(), self.winfo_vrootheight(), 540)
        w = min(w, max_w)
        h = min(h, max_h)

        if match.group(3) is not None and match.group(4) is not None:
            x = int(match.group(3))
            y = int(match.group(4))
            x = max(0, min(x, max(0, max_w - w)))
            y = max(0, min(y, max(0, max_h - h)))
            return f"{w}x{h}+{x}+{y}"
        return f"{w}x{h}"

    def _is_zoomed(self) -> bool:
        try:
            return bool(self.attributes("-zoomed"))
        except tk.TclError:
            return False

    def _on_window_configure(self, event: tk.Event[tk.Misc]) -> None:
        if event.widget is not self:
            return
        if self._is_zoomed():
            return
        try:
            if self.state() == "normal" and event.width >= 200 and event.height >= 200:
                self._last_normal_geometry = self.geometry()
        except tk.TclError:
            pass

    def _restore_tab_state(self) -> None:
        active_tab = self._window_state.get("active_tab")
        if isinstance(active_tab, int):
            try:
                tab_count = self.list_panel.notebook.index("end")
                if 0 <= active_tab < tab_count:
                    self.list_panel.notebook.select(active_tab)
            except tk.TclError:
                pass

    def _on_paned_configure(self, _event: tk.Event[ttk.PanedWindow]) -> None:
        if not self._sash_applied:
            self._set_initial_sash(self.paned)

    def _set_initial_sash(self, paned: ttk.PanedWindow) -> None:
        if self._sash_applied:
            return
        try:
            total_w = paned.winfo_width()
            if total_w < 750:
                return
            saved_sash = self._window_state.get("sash_pos")
            target = saved_sash if isinstance(saved_sash, int) else 325
            target = max(210, min(target, total_w - 260))
            paned.sashpos(0, target)
            self._sash_applied = True
        except tk.TclError:
            pass

    def save_window_state(self) -> None:
        """Сохраняет текущую геометрию, разделитель и активную вкладку."""
        if self._state_saved:
            return
        self._state_saved = True

        state: dict[str, object] = dict(self._window_state)
        state.pop("selected_recipe_id", None)
        try:
            is_zoomed = self._is_zoomed()
            state["zoomed"] = is_zoomed

            if not is_zoomed and self.winfo_width() >= 200 and self.winfo_height() >= 200:
                state["geometry"] = self.geometry()
            elif self._last_normal_geometry:
                state["geometry"] = self._last_normal_geometry

            if self.paned.winfo_width() >= 200:
                sash_pos = self.paned.sashpos(0)
                if sash_pos >= 100:
                    state["sash_pos"] = sash_pos

            state["active_tab"] = int(self.list_panel.notebook.index("current"))
        except tk.TclError:
            pass

        self.storage.save_window_state(state)

    def _bind_shortcuts(self) -> None:
        self.bind_all("<Control-n>", lambda _e: self.create_new_recipe())
        self.bind_all("<Control-N>", lambda _e: self.create_new_recipe())
        self.bind_all("<Control-f>", lambda _e: self.list_panel.focus_filter())
        self.bind_all("<Control-F>", lambda _e: self.list_panel.focus_filter())
        self.bind_all("<Control-s>", lambda _e: self._shortcut_save())
        self.bind_all("<Control-S>", lambda _e: self._shortcut_save())
        self.bind_all("<Escape>", lambda _e: self._shortcut_escape())

    def _shortcut_save(self) -> None:
        if self.detail_panel.is_editing():
            self.detail_panel.save_current()

    def _shortcut_escape(self) -> None:
        if self.detail_panel.is_editing():
            self._on_cancel_edit()

    def _confirm_discard_if_dirty(self) -> bool:
        """Проверяет несохранённые изменения. Возвращает True, если можно продолжать."""
        if not self.detail_panel.is_dirty():
            return True
        answer = messagebox.askyesnocancel(
            "Несохранённые изменения",
            "В текущем рецепте есть несохранённые изменения. Сохранить их?",
            parent=self,
        )
        if answer is None:
            return False
        if answer is True:
            return self.detail_panel.save_current()
        return True

    def _select_recipe_by_id(self, recipe_id: str | None) -> None:
        self._selected_id = recipe_id
        self.list_panel.select_recipe(recipe_id)
        if recipe_id is None:
            self.detail_panel.show_empty()
            return

        recipe = self.storage.get(recipe_id)
        if recipe is None:
            self._selected_id = None
            self.detail_panel.show_empty()
            return

        self.detail_panel.show_recipe(recipe)

    def _on_list_select(self, recipe_id: str) -> None:
        if recipe_id == self._selected_id and not self.detail_panel.is_editing():
            return
        if not self._confirm_discard_if_dirty():
            # Вернуть выделение на предыдущий рецепт
            self.list_panel.select_recipe(self._selected_id)
            return
        self._select_recipe_by_id(recipe_id)

    def create_new_recipe(self) -> None:
        """Создаёт новый рецепт и открывает его в редакторе."""
        if not self._confirm_discard_if_dirty():
            return
        self.detail_panel.start_create()
        self.status_var.set("Создание нового рецепта...")

    def open_web_search(self) -> None:
        """Открывает диалог поиска рецепта в интернете по названию."""
        if not self._confirm_discard_if_dirty():
            return
        initial_query = self.list_panel.filter_var.get().strip()
        WebSearchDialog(
            self,
            client=self.web_client,
            on_add_direct=self._add_web_recipe,
            on_open_in_editor=self._edit_web_recipe,
            initial_query=initial_query,
        )

    def _add_web_recipe(self, recipe: Recipe) -> None:
        self.storage.add(recipe)
        current_filter = self.list_panel.filter_var.get().strip()
        if current_filter and current_filter.casefold() not in recipe.name.casefold():
            self.list_panel.filter_var.set("")
        self._selected_id = recipe.id
        self.list_panel.refresh(select_id=recipe.id)
        self.detail_panel.show_recipe(recipe)
        self.status_var.set(f"Рецепт «{recipe.name}» загружен из сети и добавлен в базу.")

    def _edit_web_recipe(self, recipe: Recipe) -> None:
        self.detail_panel.start_create(template=recipe)
        self.status_var.set(f"Загружен рецепт «{recipe.name}» — проверьте и нажмите «Сохранить».")

    def duplicate_recipe(self, source: Recipe) -> None:
        """Создаёт копию выбранного рецепта в режиме редактирования."""
        if not self._confirm_discard_if_dirty():
            return
        copy_data = source.to_dict()
        copy_data.pop("id", None)
        copy_data["name"] = f"{source.name} (копия)"
        template = Recipe.from_dict(copy_data)
        self.detail_panel.start_create(template=template)
        self.status_var.set(f"Дублирование рецепта «{source.name}»...")

    def _on_save_recipe(self, recipe: Recipe, is_new: bool) -> None:
        if is_new:
            self.storage.add(recipe)
            self.status_var.set(f"Рецепт «{recipe.name}» создан и сохранён.")
        else:
            self.storage.update(recipe)
            self.status_var.set(f"Рецепт «{recipe.name}» обновлён.")

        self._selected_id = recipe.id
        self.list_panel.refresh(select_id=recipe.id)
        self.detail_panel.show_recipe(recipe)

    def _on_cancel_edit(self) -> None:
        if not self._confirm_discard_if_dirty():
            return
        if self._selected_id and self.storage.get(self._selected_id) is not None:
            self._select_recipe_by_id(self._selected_id)
        else:
            remaining = self.storage.filter_recipes(self.list_panel.filter_var.get())
            if remaining:
                self._select_recipe_by_id(remaining[0].id)
            else:
                self._select_recipe_by_id(None)
        self.status_var.set("Редактирование отменено.")

    def delete_selected_recipe(self) -> None:
        """Удаляет выбранный рецепт после подтверждения пользователя."""
        target_id = self._selected_id
        if not target_id:
            return
        recipe = self.storage.get(target_id)
        if recipe is None:
            return

        confirmed = messagebox.askyesno(
            "Удаление рецепта",
            f"Удалить рецепт «{recipe.name}»?",
            icon="warning",
            parent=self,
        )
        if not confirmed:
            return

        self.storage.delete(target_id)
        self._selected_id = None
        self.list_panel.refresh(select_id=None)

        next_list = self.storage.filter_recipes(self.list_panel.filter_var.get())
        if not next_list:
            next_list = self.storage.filter_recipes("")

        if next_list:
            self._select_recipe_by_id(next_list[0].id)
        else:
            self._select_recipe_by_id(None)

        self.status_var.set(f"Рецепт «{recipe.name}» удалён.")

    def _refresh_after_database_change(self, select_id: str | None = None) -> None:
        self._selected_id = None
        self.list_panel.refresh(select_id=select_id)

        target_id = select_id if (select_id and self.storage.get(select_id) is not None) else None
        if target_id is None:
            next_list = self.storage.filter_recipes(self.list_panel.filter_var.get())
            if not next_list:
                next_list = self.storage.filter_recipes("")
            if next_list:
                target_id = next_list[0].id

        self._select_recipe_by_id(target_id)

    def export_recipes(self) -> None:
        """Экспортирует текущую базу рецептов в JSON-файл."""
        target_path = filedialog.asksaveasfilename(
            parent=self,
            title="Экспорт базы рецептов",
            defaultextension=".json",
            initialfile="recipes_export.json",
            filetypes=[("JSON файлы", "*.json"), ("Все файлы", "*.*")],
        )
        if not target_path:
            return
        try:
            count = self.storage.export_to_file(target_path)
        except OSError as exc:
            messagebox.showerror(
                "Ошибка экспорта",
                f"Не удалось сохранить базу рецептов:\n{exc}",
                parent=self,
            )
            return
        self.status_var.set(f"Экспортировано рецептов: {count}.")

    def import_recipes(self) -> None:
        """Импортирует рецепты из JSON-файла в текущую базу без дубликатов."""
        if not self._confirm_discard_if_dirty():
            return
        source_path = filedialog.askopenfilename(
            parent=self,
            title="Импорт базы рецептов",
            filetypes=[("JSON файлы", "*.json"), ("Все файлы", "*.*")],
        )
        if not source_path:
            return
        try:
            added, skipped = self.storage.import_from_file(source_path)
        except (OSError, json.JSONDecodeError, ValueError) as exc:
            messagebox.showerror(
                "Ошибка импорта",
                f"Не удалось импортировать рецепты:\n{exc}",
                parent=self,
            )
            return

        if added > 0:
            self._refresh_after_database_change(select_id=self._selected_id)

        messagebox.showinfo(
            "Импорт завершён",
            f"Добавлено рецептов: {added}\nПропущено дубликатов: {skipped}",
            parent=self,
        )
        self.status_var.set(f"Импорт: добавлено {added}, пропущено дубликатов {skipped}.")

    def reset_database(self) -> None:
        """Очищает базу рецептов и заполняет её базовым набором."""
        if not self._confirm_discard_if_dirty():
            return
        if not messagebox.askyesno(
            "Сброс базы рецептов",
            "Очистить текущую базу рецептов и загрузить базовый набор?",
            parent=self,
        ):
            return

        count = self.storage.reset_to_defaults()
        self.list_panel.filter_var.set("")
        self._refresh_after_database_change(select_id=None)
        self.status_var.set(f"База сброшена. Загружено базовых рецептов: {count}.")

    def destroy(self) -> None:
        self.save_window_state()
        if getattr(self, "_sash_after_id", None) is not None:
            try:
                self.after_cancel(self._sash_after_id)
            except tk.TclError:
                pass
            self._sash_after_id = None
        super().destroy()

    def _on_close(self) -> None:
        if not self._confirm_discard_if_dirty():
            return
        self.destroy()
