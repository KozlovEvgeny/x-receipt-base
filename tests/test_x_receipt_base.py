"""Тесты для модели, хранилища и графического интерфейса X Receipt Base."""

from __future__ import annotations

import json
import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch

from models import Recipe, format_signed_int, format_tone_value
from storage import RecipeStorage
from ui.app import XReceiptBaseApp
from ui.theme import THEMES
from ui.web_search_dialog import WebSearchDialog
from web_search import (
    RecipeParseError,
    WebRecipeHit,
    WebSearchClient,
    parse_recipe_from_html,
    translate_to_russian,
)


class TestRecipeModel(unittest.TestCase):
    def test_formatting_helpers(self) -> None:
        self.assertEqual(format_signed_int(3), "+3")
        self.assertEqual(format_signed_int(0), "0")
        self.assertEqual(format_signed_int(-4), "-4")

        self.assertEqual(format_tone_value(1.5), "+1.5")
        self.assertEqual(format_tone_value(2.0), "+2")
        self.assertEqual(format_tone_value(0.0), "0")
        self.assertEqual(format_tone_value(-1.5), "-1.5")

    def test_roundtrip_and_wb_display(self) -> None:
        r = Recipe(
            name="Test Chrome",
            film_simulation="Classic Chrome",
            sensor="X-Trans V",
            white_balance="Kelvin",
            wb_kelvin="5500",
            wb_shift_red=3,
            wb_shift_blue=-4,
            highlights=-1.5,
            shadows=2.0,
            notes="Хорош на закате",
        )
        restored = Recipe.from_dict(r.to_dict())
        self.assertEqual(restored.id, r.id)
        self.assertEqual(restored.name, "Test Chrome")
        self.assertEqual(restored.highlights, -1.5)
        self.assertEqual(restored.shadows, 2.0)
        self.assertEqual(restored.notes, "Хорош на закате")
        self.assertEqual(restored.wb_display(), "Kelvin (5500K)  (R: +3, B: -4)")


class TestRecipeStorage(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmp_dir.name) / "recipes.json"

    def tearDown(self) -> None:
        self.tmp_dir.cleanup()

    def test_seed_defaults_and_reload(self) -> None:
        storage = RecipeStorage(path=self.db_path, seed_defaults=True)
        self.assertTrue(self.db_path.exists())
        self.assertGreater(storage.count(), 5)

        reloaded = RecipeStorage(path=self.db_path, seed_defaults=False)
        self.assertEqual(reloaded.count(), storage.count())

    def test_alphabetical_sorting_and_grouping(self) -> None:
        storage = RecipeStorage(path=self.db_path, seed_defaults=False)
        storage.add(Recipe(name="zeta", film_simulation="Classic Neg."))
        storage.add(Recipe(name="Alpha", film_simulation="Classic Chrome"))
        storage.add(Recipe(name="beta", film_simulation="Classic Chrome"))
        storage.add(Recipe(name="Delta", film_simulation="Acros"))

        flat_names = [r.name for r in storage.filter_recipes()]
        self.assertEqual(flat_names, ["Alpha", "beta", "Delta", "zeta"])

        grouped = storage.grouped_by_base()
        self.assertEqual([g for g, _ in grouped], ["Acros", "Classic Chrome", "Classic Neg."])
        self.assertEqual([r.name for r in grouped[1][1]], ["Alpha", "beta"])

    def test_author_grouping_sorting_and_filtering(self) -> None:
        storage = RecipeStorage(path=self.db_path, seed_defaults=False)
        storage.add(Recipe(name="Zulu", author="Bob"))
        storage.add(Recipe(name="Alpha", author="alice"))
        storage.add(Recipe(name="Beta", author="Bob"))
        storage.add(Recipe(name="NoAuthor"))

        self.assertEqual(storage.known_authors(), ["alice", "Bob"])

        grouped = storage.grouped_by_author()
        self.assertEqual(
            [(g, [r.name for r in items]) for g, items in grouped],
            [
                ("alice", ["Alpha"]),
                ("Bob", ["Beta", "Zulu"]),
                ("Без автора", ["NoAuthor"]),
            ],
        )

        filtered = storage.grouped_by_author("ul")
        self.assertEqual(
            [(g, [r.name for r in items]) for g, items in filtered],
            [("Bob", ["Zulu"])],
        )

    def test_filtering_applies_to_flat_and_grouped(self) -> None:
        storage = RecipeStorage(path=self.db_path, seed_defaults=False)
        storage.add(Recipe(name="Kodachrome 64", film_simulation="Classic Chrome"))
        storage.add(Recipe(name="Reggie's Portra", film_simulation="Classic Chrome"))
        storage.add(Recipe(name="Kodak Tri-X", film_simulation="Acros"))

        flat = [r.name for r in storage.filter_recipes("kod")]
        self.assertEqual(flat, ["Kodachrome 64", "Kodak Tri-X"])

        grouped = storage.grouped_by_base("kod")
        self.assertEqual(
            [(g, [r.name for r in items]) for g, items in grouped],
            [
                ("Acros", ["Kodak Tri-X"]),
                ("Classic Chrome", ["Kodachrome 64"]),
            ],
        )

    def test_crud_operations(self) -> None:
        storage = RecipeStorage(path=self.db_path, seed_defaults=False)
        recipe = Recipe(name="Custom 1", film_simulation="REALA ACE", notes="Заметка")
        storage.add(recipe)
        self.assertEqual(storage.get(recipe.id).name, "Custom 1")

        recipe.name = "Custom Updated"
        recipe.notes = "Обновлённая рекомендация"
        storage.update(recipe)

        reloaded = RecipeStorage(path=self.db_path, seed_defaults=False)
        self.assertEqual(reloaded.get(recipe.id).name, "Custom Updated")
        self.assertEqual(reloaded.get(recipe.id).notes, "Обновлённая рекомендация")

        self.assertTrue(reloaded.delete(recipe.id))
        self.assertIsNone(reloaded.get(recipe.id))

    def test_export_import_deduplicate_and_reset(self) -> None:
        storage = RecipeStorage(path=self.db_path, seed_defaults=False)
        existing = Recipe(name="Kodachrome 64", film_simulation="Classic Chrome", notes="Orig")
        storage.add(existing)

        export_path = Path(self.tmp_dir.name) / "exported.json"
        self.assertEqual(storage.export_to_file(export_path), 1)
        self.assertTrue(export_path.exists())

        import_path = Path(self.tmp_dir.name) / "import.json"
        import_payload = [
            {"id": existing.id, "name": "  kodachrome 64  ", "film_simulation": "Velvia"},
            {"id": existing.id, "name": "CineStill 800T", "film_simulation": "ETERNA"},
            {"name": "cinestill 800t", "film_simulation": "Classic Neg."},
        ]
        import_path.write_text(json.dumps(import_payload, ensure_ascii=False), encoding="utf-8")

        added, skipped = storage.import_from_file(import_path)
        self.assertEqual((added, skipped), (1, 2))
        self.assertEqual(storage.count(), 2)
        names = [r.name for r in storage.filter_recipes("")]
        self.assertEqual(names, ["CineStill 800T", "Kodachrome 64"])
        # ID коллизия с существующим рецептом должна перегенерироваться
        imported = [r for r in storage.filter_recipes("") if r.name == "CineStill 800T"][0]
        self.assertNotEqual(imported.id, existing.id)

        bad_path = Path(self.tmp_dir.name) / "bad.json"
        bad_path.write_text('{"name": "not-a-list"}', encoding="utf-8")
        with self.assertRaises(ValueError):
            storage.import_from_file(bad_path)

        reset_count = storage.reset_to_defaults()
        self.assertGreater(reset_count, 2)
        self.assertEqual(storage.count(), reset_count)

    def test_usage_filtering_and_grouping(self) -> None:
        storage = RecipeStorage(path=self.db_path, seed_defaults=False)
        r_night = Recipe(
            name="Neon Street",
            film_simulation="Classic Neg.",
            clarity=0,
            usage={
                "lighting": ["night", "indoor"],
                "genres": ["street", "architecture"],
                "mood": "cool",
                "pace": "fast",
                "season": "",
            },
        )
        r_winter = Recipe(
            name="Alpine Snow",
            film_simulation="Classic Chrome",
            clarity=-2,
            usage={
                "lighting": ["overcast", "night"],
                "genres": ["landscape", "portrait"],
                "mood": "cool",
                "pace": "deliberate",
                "season": "winter",
            },
        )
        r_summer = Recipe(
            name="Sunny Beach",
            film_simulation="Velvia / Vivid",
            clarity=0,
            usage={
                "lighting": ["sunny"],
                "genres": ["travel", "landscape"],
                "mood": "warm",
                "pace": "fast",
                "season": "summer",
            },
        )
        for rec in (r_night, r_winter, r_summer):
            storage.add(rec)

        # Фильтрация по одиночным и комбинированным признакам
        self.assertEqual(
            [r.name for r in storage.filter_recipes_by_usage(lighting="night")],
            ["Alpine Snow", "Neon Street"],
        )
        self.assertEqual(
            [r.name for r in storage.filter_recipes_by_usage(lighting="night", pace="fast")],
            ["Neon Street"],
        )
        self.assertEqual(
            [r.name for r in storage.filter_recipes_by_usage(season="winter")],
            ["Alpine Snow"],
        )
        self.assertEqual(
            [r.name for r in storage.filter_recipes_by_usage(season="")],
            ["Neon Street"],
        )
        self.assertEqual(
            [r.name for r in storage.filter_recipes_by_usage("beach", mood="warm", season="summer")],
            ["Sunny Beach"],
        )

        # Группировка по множественному признаку (lighting) — рецепт попадает во все свои группы
        by_light = storage.grouped_by_usage(group_by="lighting")
        light_map = {code: [r.name for r in items] for code, _label, items in by_light}
        self.assertEqual(list(light_map.keys()), ["sunny", "overcast", "night", "indoor"])
        self.assertEqual(light_map["night"], ["Alpine Snow", "Neon Street"])
        self.assertEqual(light_map["indoor"], ["Neon Street"])

        # Группировка по жанру с активным фильтром освещения
        by_genre_night = storage.grouped_by_usage(group_by="genres", lighting="night")
        genre_map = {code: [r.name for r in items] for code, _label, items in by_genre_night}
        self.assertEqual(
            genre_map,
            {
                "street": ["Neon Street"],
                "portrait": ["Alpine Snow"],
                "landscape": ["Alpine Snow"],
                "architecture": ["Neon Street"],
            },
        )

        # Группировка по сезону
        by_season = storage.grouped_by_usage(group_by="season")
        self.assertEqual(
            [(code, [r.name for r in items]) for code, _label, items in by_season],
            [
                ("", ["Neon Street"]),
                ("summer", ["Sunny Beach"]),
                ("winter", ["Alpine Snow"]),
            ],
        )


class TestTkinterUI(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmp_dir.name) / "ui_recipes.json"
        self.storage = RecipeStorage(path=self.db_path, seed_defaults=False)
        self.storage.add(Recipe(name="Zulu Film", film_simulation="Classic Neg.", author="Author B", notes="Note Z"))
        self.storage.add(Recipe(name="Bravo Film", film_simulation="Classic Chrome", author="Author A", notes="Note B"))
        self.storage.add(Recipe(name="Alpha Film", film_simulation="Classic Chrome", author="Author A", notes="Note A"))

        self.app = XReceiptBaseApp(storage=self.storage)
        self.app.withdraw()
        self.app.update_idletasks()

    def tearDown(self) -> None:
        try:
            self.app.destroy()
        except Exception:
            pass
        self.tmp_dir.cleanup()

    def test_initial_sorting_and_grouping_in_trees(self) -> None:
        flat_items = self.app.list_panel.flat_tree.get_children()
        flat_texts = [self.app.list_panel.flat_tree.item(iid, "text") for iid in flat_items]
        self.assertEqual(flat_texts, ["Alpha Film", "Bravo Film", "Zulu Film"])

        group_nodes = self.app.list_panel.grouped_tree.get_children()
        group_texts = [self.app.list_panel.grouped_tree.item(iid, "text") for iid in group_nodes]
        self.assertEqual(group_texts, ["Classic Chrome (2)", "Classic Neg. (1)"])

        cc_children = self.app.list_panel.grouped_tree.get_children(group_nodes[0])
        cc_texts = [self.app.list_panel.grouped_tree.item(iid, "text") for iid in cc_children]
        self.assertEqual(cc_texts, ["Alpha Film", "Bravo Film"])

        author_nodes = self.app.list_panel.author_tree.get_children()
        author_texts = [self.app.list_panel.author_tree.item(iid, "text") for iid in author_nodes]
        self.assertEqual(author_texts, ["Author A (2)", "Author B (1)"])
        a_children = self.app.list_panel.author_tree.get_children(author_nodes[0])
        self.assertEqual(
            [self.app.list_panel.author_tree.item(iid, "text") for iid in a_children],
            ["Alpha Film", "Bravo Film"],
        )

    def test_shared_filter_updates_both_tabs(self) -> None:
        self.app.list_panel.filter_var.set("zulu")
        self.app.update_idletasks()

        flat_items = self.app.list_panel.flat_tree.get_children()
        self.assertEqual(len(flat_items), 1)
        self.assertEqual(self.app.list_panel.flat_tree.item(flat_items[0], "text"), "Zulu Film")

        group_nodes = self.app.list_panel.grouped_tree.get_children()
        self.assertEqual(len(group_nodes), 1)
        self.assertEqual(
            self.app.list_panel.grouped_tree.item(group_nodes[0], "text"),
            "Classic Neg. (1)",
        )

        author_nodes = self.app.list_panel.author_tree.get_children()
        self.assertEqual(len(author_nodes), 1)
        self.assertEqual(
            self.app.list_panel.author_tree.item(author_nodes[0], "text"),
            "Author B (1)",
        )

    def test_create_edit_and_delete_recipe_flow(self) -> None:
        # Создание
        self.app.create_new_recipe()
        self.app.detail_panel.var_name.set("Amber Chrome")
        self.app.detail_panel.var_author.set("Author C")
        self.app.detail_panel.var_film_sim.set("Classic Chrome")
        self.app.detail_panel.var_sensor.set("X-Trans V")
        assert self.app.detail_panel.notes_text_widget is not None
        self.app.detail_panel.notes_text_widget.insert("1.0", "Использовать в золотой час")
        self.assertTrue(self.app.detail_panel.save_current())
        self.app.update_idletasks()

        self.assertEqual(self.storage.count(), 4)
        flat_texts = [
            self.app.list_panel.flat_tree.item(iid, "text")
            for iid in self.app.list_panel.flat_tree.get_children()
        ]
        self.assertEqual(flat_texts, ["Alpha Film", "Amber Chrome", "Bravo Film", "Zulu Film"])
        self.assertTrue(self.app.list_panel.author_tree.exists("group:Author C"))

        # Редактирование
        created = self.app.detail_panel.current_recipe
        self.assertIsNotNone(created)
        assert created is not None
        self.app.detail_panel.start_edit(created)
        self.app.detail_panel.var_name.set("Amber Chrome v2")
        self.app.detail_panel.var_author.set("Author D")
        assert self.app.detail_panel.notes_text_widget is not None
        self.app.detail_panel.notes_text_widget.delete("1.0", "end")
        self.app.detail_panel.notes_text_widget.insert("1.0", "Обновлённые рекомендации")
        self.assertTrue(self.app.detail_panel.save_current())
        self.app.update_idletasks()

        self.assertEqual(self.storage.get(created.id).name, "Amber Chrome v2")
        self.assertEqual(self.storage.get(created.id).author, "Author D")
        self.assertEqual(self.storage.get(created.id).notes, "Обновлённые рекомендации")

        # Удаление
        with patch("ui.app.messagebox.askyesno", return_value=True):
            self.app.delete_selected_recipe()
        self.app.update_idletasks()

        self.assertEqual(self.storage.count(), 3)
        self.assertIsNone(self.storage.get(created.id))

    def test_tree_selection_sync_with_event_loop(self) -> None:
        self.app.update()
        flat_items = self.app.list_panel.flat_tree.get_children()
        last_id = flat_items[-1]
        self.app.list_panel.flat_tree.selection_set(last_id)
        self.app.update()

        self.assertEqual(self.app.detail_panel.current_recipe.id, last_id)
        self.assertEqual(
            self.app.list_panel.grouped_tree.selection(),
            (f"recipe:{last_id}",),
        )
        self.assertEqual(
            self.app.list_panel.author_tree.selection(),
            (f"recipe:{last_id}",),
        )

        # Выбор через вкладку группировки
        first_id = flat_items[0]
        self.app.list_panel.grouped_tree.selection_set(f"recipe:{first_id}")
        self.app.update()

        self.assertEqual(self.app.detail_panel.current_recipe.id, first_id)
        self.assertEqual(self.app.list_panel.flat_tree.selection(), (first_id,))
        self.assertEqual(
            self.app.list_panel.author_tree.selection(),
            (f"recipe:{first_id}",),
        )

    def test_author_tab_right_click_collapse_and_selection(self) -> None:
        self.app.deiconify()
        self.app.list_panel.notebook.select(2)
        self.app.update()

        tree = self.app.list_panel.author_tree
        groups = tree.get_children("")
        self.assertEqual(groups, ("group:Author A", "group:Author B"))

        bbox = tree.bbox("group:Author B")
        self.assertTrue(bbox)
        x, y, w, h = bbox
        tree.event_generate("<Button-3>", x=x + w // 2, y=y + h // 2)
        self.app.update()

        self.assertFalse(bool(tree.item("group:Author A", "open")))
        self.assertTrue(bool(tree.item("group:Author B", "open")))

        # Выбор рецепта на вкладке по автору синхронизируется с остальными вкладками
        target_iid = tree.get_children("group:Author B")[0]
        target_id = target_iid.removeprefix("recipe:")
        tree.selection_set(target_iid)
        self.app.update()

        self.assertEqual(self.app.detail_panel.current_recipe.id, target_id)
        self.assertEqual(self.app.list_panel.flat_tree.selection(), (target_id,))
        self.assertEqual(self.app.list_panel.grouped_tree.selection(), (target_iid,))

    def test_right_click_group_header_collapses_other_groups(self) -> None:
        self.app.deiconify()
        self.app.list_panel.notebook.select(1)
        self.app.update()

        tree = self.app.list_panel.grouped_tree
        groups = tree.get_children("")
        self.assertEqual(groups, ("group:Classic Chrome", "group:Classic Neg."))
        self.assertTrue(bool(tree.item("group:Classic Chrome", "open")))
        self.assertTrue(bool(tree.item("group:Classic Neg.", "open")))

        bbox = tree.bbox("group:Classic Neg.")
        self.assertTrue(bbox)
        x, y, w, h = bbox
        tree.event_generate("<Button-3>", x=x + w // 2, y=y + h // 2)
        self.app.update()

        self.assertFalse(bool(tree.item("group:Classic Chrome", "open")))
        self.assertTrue(bool(tree.item("group:Classic Neg.", "open")))

        # Правый клик по самому рецепту (не по заголовку группы) ничего не сворачивает
        tree.item("group:Classic Chrome", open=True)
        self.app.update()
        first_recipe = tree.get_children("group:Classic Chrome")[0]
        rbbox = tree.bbox(first_recipe)
        self.assertTrue(rbbox)
        rx, ry, rw, rh = rbbox
        tree.event_generate("<Button-3>", x=rx + rw // 2, y=ry + rh // 2)
        self.app.update()

        self.assertTrue(bool(tree.item("group:Classic Chrome", "open")))
        self.assertTrue(bool(tree.item("group:Classic Neg.", "open")))

    def test_theme_switching_and_persistence(self) -> None:
        self.assertEqual(self.app.current_theme, "light")
        self.assertEqual(self.app.theme_var.get(), "Светлая")

        # Переключение на тёмную тему в режиме просмотра
        self.app.set_theme("dark")
        self.app.update_idletasks()
        self.assertEqual(self.app.current_theme, "dark")
        self.assertEqual(self.app.theme_var.get(), "Тёмная")
        self.assertEqual(self.app.detail_panel.canvas.cget("bg"), THEMES["dark"]["surface"])
        self.assertEqual(self.storage.load_theme(), "dark")

        # Переключение темы во время редактирования не сбрасывает введённый текст
        self.app.create_new_recipe()
        self.app.detail_panel.var_name.set("Night Chrome")
        assert self.app.detail_panel.notes_text_widget is not None
        self.app.detail_panel.notes_text_widget.insert("1.0", "Черновик заметки")

        self.app.set_theme("light")
        self.app.update_idletasks()
        self.assertEqual(self.app.detail_panel.var_name.get(), "Night Chrome")
        self.assertEqual(
            self.app.detail_panel.notes_text_widget.get("1.0", "end-1c"),
            "Черновик заметки",
        )
        self.assertEqual(
            self.app.detail_panel.notes_text_widget.cget("bg"),
            THEMES["light"]["input_bg"],
        )

        # Выбор через комбобокс и проверка сохранения при новом запуске
        self.app.theme_var.set("Серая")
        self.app.theme_combo.event_generate("<<ComboboxSelected>>")
        self.app.update()
        self.assertEqual(self.storage.load_theme(), "gray")
        self.assertEqual(self.app.detail_panel.notes_text_widget.cget("bg"), THEMES["gray"]["input_bg"])

        self.app.theme_var.set("Тёмная")
        self.app.theme_combo.event_generate("<<ComboboxSelected>>")
        self.app.update()
        self.assertEqual(self.storage.load_theme(), "dark")

        second_app = XReceiptBaseApp(storage=RecipeStorage(path=self.db_path, seed_defaults=False))
        second_app.withdraw()
        try:
            self.assertEqual(second_app.current_theme, "dark")
            self.assertEqual(second_app.theme_var.get(), "Тёмная")
        finally:
            second_app.destroy()

    def test_window_icon_and_wm_class(self) -> None:
        self.assertIsNotNone(self.app._icon_image)
        assert self.app._icon_image is not None
        self.assertEqual(self.app._icon_image.width(), 256)
        self.assertEqual(self.app._icon_image.height(), 256)
        self.assertEqual(self.app.winfo_class().casefold(), "x-receipt-base")

    def test_window_state_saved_and_restored(self) -> None:
        self.app.deiconify()
        self.app.geometry("1020x660+130+95")
        self.app.update()
        self.app.paned.sashpos(0, 360)
        self.app.list_panel.notebook.select(1)

        first_id = self.app.list_panel.flat_tree.get_children()[0]
        zulu_id = self.app.list_panel.flat_tree.get_children()[-1]
        self.app._select_recipe_by_id(zulu_id)
        self.app.update()

        self.assertFalse(hasattr(self.app.list_panel, "delete_btn"))
        self.assertTrue(hasattr(self.app.detail_panel, "new_recipe_btn"))
        self.assertTrue(hasattr(self.app.detail_panel, "web_search_btn"))

        self.app.destroy()

        saved = RecipeStorage(path=self.db_path, seed_defaults=False).load_window_state()
        self.assertIn("1020x660+", saved.get("geometry", ""))
        self.assertEqual(saved.get("sash_pos"), 360)
        self.assertEqual(saved.get("active_tab"), 1)
        self.assertNotIn("selected_recipe_id", saved)

        restored = XReceiptBaseApp(storage=RecipeStorage(path=self.db_path, seed_defaults=False))
        try:
            restored.after(120, restored.quit)
            restored.mainloop()
            self.assertEqual(restored.winfo_width(), 1020)
            self.assertEqual(restored.winfo_height(), 660)
            self.assertEqual(restored.list_panel.notebook.index("current"), 1)
            self.assertEqual(restored.paned.sashpos(0), 360)
            self.assertEqual(restored.detail_panel.current_recipe.id, first_id)
        finally:
            restored.destroy()

    def test_invalid_window_geometry_sanitized(self) -> None:
        self.assertIsNone(self.app._sanitize_geometry("not-a-geometry"))
        clamped = self.app._sanitize_geometry("99999x99999+99999+99999")
        self.assertIsNotNone(clamped)
        assert clamped is not None
        self.assertTrue(clamped.endswith("+0+0"))

    def test_web_search_dialog_adds_recipe_on_success(self) -> None:
        sample_html = """
        <div class="entry-content">
          <p>Отличный дневной рецепт с выразительным контрастом и тёплыми тенями.</p>
          <p><strong>Classic Chrome<br>Dynamic Range: DR200<br>Highlight: -1<br>Shadow: +2<br>
          Color: +3<br>Noise Reduction: -4<br>Sharpening: +1<br>Clarity: 0<br>
          Grain Effect: Weak, Small<br>Color Chrome Effect: Strong<br>
          Color Chrome Effect Blue: Weak<br>White Balance: Daylight, +2 Red &amp; -4 Blue<br>
          ISO: Auto, up to ISO 6400</strong></p>
        </div>
        """

        class StubClient(WebSearchClient):
            def search(self, query: str) -> list[WebRecipeHit]:
                return [
                    WebRecipeHit(
                        title="Verano Tostado",
                        url="https://example.com/verano",
                        source="Fuji X Weekly",
                        sensor_hint="X-Trans IV",
                        raw_html=sample_html,
                    )
                ]

        self.app.web_client = StubClient()
        dlg = WebSearchDialog(
            self.app,
            client=self.app.web_client,
            on_add_direct=self.app._add_web_recipe,
            on_open_in_editor=self.app._edit_web_recipe,
            initial_query="Verano",
        )
        try:
            dlg.start_search()
            # Ждём завершения фонового потока поиска и загрузки параметров
            for _ in range(50):
                self.app.update()
                if dlg._selected_recipe is not None:
                    break
                import time
                time.sleep(0.02)

            self.assertIsNotNone(dlg._selected_recipe)
            dlg._add_selected()
            self.app.update_idletasks()
        finally:
            if dlg.winfo_exists():
                dlg.destroy()

        self.assertEqual(self.storage.count(), 4)
        self.assertIsNotNone(self.app.detail_panel.current_recipe)
        self.assertEqual(self.app.detail_panel.current_recipe.name, "Verano Tostado")
        self.assertEqual(self.app.detail_panel.current_recipe.film_simulation, "Classic Chrome")

    def test_left_panel_import_export_reset_buttons_and_actions(self) -> None:
        panel = self.app.list_panel
        self.app.deiconify()
        self.app.update_idletasks()

        # Кнопки расположены над полем фильтра
        self.assertEqual(panel.import_btn.grid_info().get("row"), 0)
        self.assertEqual(panel.export_btn.grid_info().get("row"), 0)
        self.assertEqual(panel.reset_btn.grid_info().get("row"), 0)
        filter_row = panel.filter_entry.master.grid_info().get("row")
        db_bar_row = panel.import_btn.master.grid_info().get("row")
        self.assertLess(db_bar_row, filter_row)

        export_file = Path(self.tmp_dir.name) / "ui_export.json"
        with patch("ui.app.filedialog.asksaveasfilename", return_value=str(export_file)):
            panel.export_btn.invoke()
            self.app.update_idletasks()

        self.assertTrue(export_file.exists())
        exported_payload = json.loads(export_file.read_text(encoding="utf-8"))
        self.assertEqual(len(exported_payload["recipes"]), 3)

        import_file = Path(self.tmp_dir.name) / "ui_import.json"
        import_file.write_text(
            json.dumps(
                [
                    {"name": "alpha film", "film_simulation": "Velvia"},
                    {"name": "Delta Sunset", "film_simulation": "Classic Neg.", "author": "Tester"},
                ],
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )
        with (
            patch("ui.app.filedialog.askopenfilename", return_value=str(import_file)),
            patch("ui.app.messagebox.showinfo") as info_mock,
        ):
            panel.import_btn.invoke()
            self.app.update_idletasks()

        info_mock.assert_called_once()
        self.assertEqual(self.storage.count(), 4)
        self.assertIn("Delta Sunset", [r.name for r in self.storage.filter_recipes("")])

        with patch("ui.app.messagebox.askyesno", return_value=True) as ask_mock:
            panel.reset_btn.invoke()
            self.app.update_idletasks()

        ask_mock.assert_called_once()
        self.assertEqual(self.storage.count(), 11)
        self.assertNotIn("Delta Sunset", [r.name for r in self.storage.filter_recipes("")])
        self.assertIsNotNone(self.app.detail_panel.current_recipe)

    def test_wb_kelvin_resolution_for_temp_scale(self) -> None:
        resolve = self.app.detail_panel._resolve_wb_kelvin
        self.assertEqual(resolve("Auto", "")[0], None)
        self.assertEqual(resolve("Auto (White Priority)", "")[0], None)
        self.assertEqual(resolve("Auto (Ambience Priority)", "")[0], None)
        self.assertEqual(resolve("Daylight", ""), (5500, "Daylight · ~5500K"))
        self.assertEqual(resolve("Shade", ""), (7500, "Shade · ~7500K"))
        self.assertEqual(resolve("Incandescent", ""), (3200, "Incandescent · ~3200K"))
        self.assertEqual(resolve("Kelvin", "6420K"), (6420, "Kelvin · 6420K"))
        self.assertEqual(resolve("Kelvin", ""), (None, "Kelvin (не задан)"))

    def test_usage_icons_rendering_tooltip_and_v2_migration(self) -> None:
        from models import (
            USAGE_GENRE_OPTIONS,
            USAGE_LIGHTING_OPTIONS,
            USAGE_MOOD_OPTIONS,
            USAGE_PACE_OPTIONS,
            USAGE_SEASON_OPTIONS,
        )
        from storage import SCHEMA_VERSION
        from ui.usage_icons import get_usage_icon

        # Все 20 графических символов генерируются без ошибок
        all_codes = (
            list(USAGE_LIGHTING_OPTIONS)
            + list(USAGE_GENRE_OPTIONS)
            + list(USAGE_MOOD_OPTIONS)
            + list(USAGE_PACE_OPTIONS)
            + [c for c in USAGE_SEASON_OPTIONS if c]
        )
        self.assertEqual(len(all_codes), 20)
        for code in all_codes:
            img = get_usage_icon(code, master=self.app, size=24)
            self.assertEqual((img.width(), img.height()), (24, 24))

        # Иконки отображаются справа от бейджа автора в заголовке и имеют подсказки
        self.app.deiconify()
        self.app.update()
        detail = self.app.detail_panel
        self.assertIsNotNone(detail.usage_icons_frame)
        assert detail.usage_icons_frame is not None
        self.assertIsNotNone(detail._author_badge)
        assert detail._author_badge is not None

        icon_widgets = detail.usage_icons_frame.winfo_children()
        self.assertGreaterEqual(len(icon_widgets), 4)
        self.assertGreaterEqual(
            detail.usage_icons_frame.winfo_rootx(),
            detail._author_badge.winfo_rootx() + detail._author_badge.winfo_width(),
        )
        self.assertLessEqual(
            abs(detail.usage_icons_frame.winfo_rooty() - detail._author_badge.winfo_rooty()),
            6,
        )
        self.assertEqual(len(detail._usage_tooltips), len(icon_widgets))

        # Проверка всплытия и скрытия подсказки
        tip = detail._usage_tooltips[0]
        tip._show()
        self.assertIsNotNone(tip._tip_win)
        tip._hide()
        self.assertIsNone(tip._tip_win)

        # Автоматическая миграция базы версии 1 → версии 2
        v1_path = Path(self.tmp_dir.name) / "legacy_v1.json"
        v1_path.write_text(
            json.dumps(
                {
                    "version": 1,
                    "recipes": [
                        {
                            "name": "Night Street Neon",
                            "film_simulation": "Classic Neg.",
                            "clarity": 0,
                            "notes": "Ночной уличный рецепт для неона и витрин.",
                        }
                    ],
                },
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )
        migrated = RecipeStorage(path=v1_path, seed_defaults=False)
        saved_raw = json.loads(v1_path.read_text(encoding="utf-8"))
        self.assertEqual(saved_raw["version"], SCHEMA_VERSION)
        rec = migrated.filter_recipes("")[0]
        self.assertIn("night", rec.usage["lighting"])
        self.assertIn("street", rec.usage["genres"])
        self.assertEqual(rec.usage["pace"], "fast")

    def test_usage_tab_grouping_filtering_collapse_and_selection(self) -> None:
        # Добавляем рецепты с разными признаками применения
        r_night = self.storage.add(
            Recipe(
                name="Midnight Neon",
                film_simulation="Classic Neg.",
                author="Author C",
                clarity=0,
                usage={
                    "lighting": ["night", "indoor"],
                    "genres": ["street", "architecture"],
                    "mood": "cool",
                    "pace": "fast",
                    "season": "",
                },
            )
        )
        r_winter = self.storage.add(
            Recipe(
                name="Winter Frost",
                film_simulation="Classic Chrome",
                author="Author D",
                clarity=-2,
                usage={
                    "lighting": ["overcast", "night"],
                    "genres": ["landscape"],
                    "mood": "cool",
                    "pace": "deliberate",
                    "season": "winter",
                },
            )
        )
        self.app.list_panel.refresh()
        self.app.update_idletasks()

        lp = self.app.list_panel
        self.assertEqual(lp.notebook.index("end"), 4)
        self.assertEqual(lp.notebook.tab(3, "text"), "Признаки")
        lp.notebook.select(3)
        self.app.update()

        # Группировка по освещению: многозначный рецепт попадает в обе группы
        self.assertEqual(lp.usage_group_var.get(), "Освещение")
        self.assertTrue(lp.usage_tree.exists(f"urecipe:night:{r_night.id}"))
        self.assertTrue(lp.usage_tree.exists(f"urecipe:indoor:{r_night.id}"))
        self.assertGreater(len(lp._usage_group_icons), 0)

        # Сворачивание остальных групп правым кликом (метод collapse_other_groups)
        group_nodes = lp.usage_tree.get_children("")
        self.assertGreaterEqual(len(group_nodes), 2)
        target_group = "group:night"
        lp.collapse_other_groups(target_group, tree=lp.usage_tree)
        for gid in group_nodes:
            self.assertEqual(bool(lp.usage_tree.item(gid, "open")), gid == target_group)

        # Переключение группировки на «Жанр» и фильтрация по освещению «Ночь / неон»
        lp.usage_group_var.set("Жанр")
        lp.usage_filter_vars["lighting"].set("Ночь / неон")
        lp._on_usage_controls_changed()
        self.app.update()

        self.assertNotIn("disabled", lp.clear_usage_filters_btn.state())
        self.assertEqual(lp.count_label.cget("text"), f"Найдено: 2 из {self.storage.count()}")
        self.assertEqual(
            list(lp.usage_tree.get_children("")),
            ["group:street", "group:landscape", "group:architecture"],
        )

        # Дополнительная фильтрация по сезону «Зима»
        lp.usage_filter_vars["season"].set("Зима")
        lp._on_usage_controls_changed()
        self.app.update()
        self.assertEqual(lp.count_label.cget("text"), f"Найдено: 1 из {self.storage.count()}")
        self.assertEqual(list(lp.usage_tree.get_children("")), ["group:landscape"])

        # Выбор рецепта в usage_tree синхронизирует остальные деревья и правую панель
        winter_iid = f"urecipe:landscape:{r_winter.id}"
        lp.usage_tree.selection_set(winter_iid)
        lp.usage_tree.event_generate("<<TreeviewSelect>>")
        self.app.update()
        self.assertEqual(self.app._selected_id, r_winter.id)
        self.assertEqual(lp.flat_tree.selection(), (r_winter.id,))
        self.assertEqual(lp.grouped_tree.selection(), (f"recipe:{r_winter.id}",))
        self.assertEqual(lp.author_tree.selection(), (f"recipe:{r_winter.id}",))

        # Сброс фильтров по признакам
        lp.clear_usage_filters()
        self.app.update()
        self.assertIn("disabled", lp.clear_usage_filters_btn.state())
        self.assertEqual(lp.count_label.cget("text"), f"Всего рецептов: {self.storage.count()}")

        # Переключение темы обновляет иконки групп без ошибок
        self.app.set_theme("dark")
        self.app.update()
        self.assertGreater(len(lp._usage_group_icons), 0)


class TestWebRecipeParser(unittest.TestCase):
    def test_parse_fujixweekly_format(self) -> None:
        html_doc = """
        <div class="entry-content">
          <p>Bright sunny day recipe inspired by classic reversal film.</p>
          <p><strong>Reala Ace<br>Dynamic Range: DR400<br>Grain Effect: Weak, Small<br>
          Color Chrome Effect: Strong<br>Color Chrome FX Blue: Weak<br>
          White Balance: Auto, +1 Red &amp; -2 Blue<br>Highlight:-1.5<br>Shadow: +0.5<br>
          Color: +2<br>Sharpness: -1<br>High ISO NR: -4<br>Clarity: -2<br>
          ISO: Auto, up to ISO 6400<br>Exposure Compensation: 0 to +2/3 (typically)</strong></p>
        </div>
        """
        recipe = parse_recipe_from_html(
            html_doc,
            title="Easy Reala Ace — Fujifilm X100VI Film Simulation Recipe",
            source_url="https://fujixweekly.com/example/",
            sensor_hint="X-Trans V",
        )
        self.assertEqual(recipe.name, "Easy Reala Ace")
        self.assertEqual(recipe.film_simulation, "REALA ACE")
        self.assertEqual(recipe.sensor, "X-Trans V")
        self.assertEqual(recipe.dynamic_range, "DR400")
        self.assertEqual(recipe.grain_effect, "Weak / Small")
        self.assertEqual(recipe.color_chrome_effect, "Strong")
        self.assertEqual(recipe.color_chrome_fx_blue, "Weak")
        self.assertEqual(recipe.white_balance, "Auto")
        self.assertEqual(recipe.wb_shift_red, 1)
        self.assertEqual(recipe.wb_shift_blue, -2)
        self.assertEqual(recipe.highlights, -1.5)
        self.assertEqual(recipe.shadows, 0.5)
        self.assertEqual(recipe.iso, "Auto (до 6400)")
        self.assertEqual(recipe.exposure_compensation, "0 — +2/3")
        self.assertIn("https://fujixweekly.com/example/", recipe.notes)

    def test_parse_film_recipes_table_format(self) -> None:
        html_doc = """
        <p>A warm nostalgic look for golden autumn days and bright holidays.</p>
        <table class="recipe-settings"><tbody>
          <tr><td>Film Simulation</td><td>Classic Negative</td></tr>
          <tr><td>Grain Effect</td><td>Strong, Large</td></tr>
          <tr><td>Col. Chr. Effect</td><td>Weak</td></tr>
          <tr><td>Col. Chr. Blue</td><td>Off</td></tr>
          <tr><td>White Balance</td><td>Shade, +3 Red, &#8209;8 Blue</td></tr>
          <tr><td>Dynamic Range</td><td>DR400</td></tr>
          <tr><td>Highlights</td><td>&#8209;1.5</td></tr>
          <tr><td>Shadows</td><td>&#8209;0.5</td></tr>
          <tr><td>Colour</td><td>&#8209;4</td></tr>
          <tr><td>Sharpness</td><td>&#8209;2</td></tr>
          <tr><td>ISO N.R.</td><td>&#8209;4</td></tr>
          <tr><td>Clarity</td><td>&#8209;3</td></tr>
          <tr><td>EV Comp.</td><td>+1/3</td></tr>
        </tbody></table>
        """
        recipe = parse_recipe_from_html(
            html_doc,
            title="Vintage Park Film Recipe",
            source_url="https://film.recipes/example/",
        )
        self.assertEqual(recipe.name, "Vintage Park")
        self.assertEqual(recipe.film_simulation, "Classic Neg.")
        self.assertEqual(recipe.grain_effect, "Strong / Large")
        self.assertEqual(recipe.white_balance, "Shade")
        self.assertEqual(recipe.wb_shift_red, 3)
        self.assertEqual(recipe.wb_shift_blue, -8)
        self.assertEqual(recipe.highlights, -1.5)
        self.assertEqual(recipe.shadows, -0.5)
        self.assertEqual(recipe.color, -4)
        self.assertEqual(recipe.clarity, -3)
        self.assertEqual(recipe.exposure_compensation, "+1/3")

    def test_parse_raises_on_non_recipe_page(self) -> None:
        with self.assertRaises(RecipeParseError):
            parse_recipe_from_html(
                "<div class='entry-content'><p>Just a camera review article.</p></div>",
                title="Camera Review",
                source_url="https://example.com/review",
            )

    def test_fetch_and_parse_translates_notes_when_enabled(self) -> None:
        html_doc = """
        <div class="entry-content">
          <p>Warm sunny day film recipe for street photography.</p>
          <p><strong>Classic Chrome<br>Dynamic Range: DR200<br>Highlight: 0<br>Shadow: 0<br>
          Color: +2<br>White Balance: Daylight, +1 Red &amp; -2 Blue</strong></p>
        </div>
        """
        hit = WebRecipeHit(
            title="Street Warmth",
            url="https://example.com/street",
            source="Fuji X Weekly",
            raw_html=html_doc,
        )
        client = WebSearchClient(
            auto_translate=True,
            translator=lambda text: text.replace(
                "Warm sunny day film recipe for street photography.",
                "Тёплый солнечный рецепт для уличной фотографии.",
            ),
        )
        translated = client.fetch_and_parse(hit)
        self.assertIn("Тёплый солнечный рецепт для уличной фотографии.", translated.notes)
        self.assertIn("Источник: https://example.com/street", translated.notes)

        raw_recipe = client.fetch_and_parse(hit, translate=False)
        self.assertIn("Warm sunny day film recipe for street photography.", raw_recipe.notes)

    def test_translate_to_russian_preserves_source_and_handles_network_error(self) -> None:
        notes = "Уже русское описание.\n\nEnglish paragraph.\n\nИсточник: https://example.com/1"
        with patch("web_search.urllib.request.urlopen", side_effect=OSError("offline")):
            result = translate_to_russian(notes)
        self.assertIn("Уже русское описание.", result)
        self.assertIn("English paragraph.", result)
        self.assertIn("Источник: https://example.com/1", result)


if __name__ == "__main__":
    unittest.main()
