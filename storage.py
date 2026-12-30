"""Хранилище рецептов (JSON) и операции сортировки, группировки и фильтрации."""

from __future__ import annotations

from collections import defaultdict
import json
from pathlib import Path
from typing import Any, Callable, Iterable
import uuid

from default_recipes import get_default_recipes
from models import (
    USAGE_GENRE_OPTIONS,
    USAGE_LIGHTING_OPTIONS,
    USAGE_MOOD_OPTIONS,
    USAGE_PACE_OPTIONS,
    USAGE_SEASON_OPTIONS,
    Recipe,
)


SCHEMA_VERSION = 2


def default_storage_path() -> Path:
    """Возвращает путь к файлу рецептов внутри каталога проекта."""
    project_root = Path(__file__).resolve().parent
    return project_root / "data" / "recipes.json"


def _sort_key_name(name: str) -> tuple[str, str]:
    return (name.casefold(), name)


class RecipeStorage:
    """Управляет загрузкой, сохранением, поиском и группировкой рецептов."""

    def __init__(self, path: Path | str | None = None, seed_defaults: bool = True) -> None:
        self.path = Path(path) if path is not None else default_storage_path()
        self.settings_path = self.path.parent / "settings.json"
        self._recipes: dict[str, Recipe] = {}
        self.load(seed_defaults=seed_defaults)

    def _read_settings(self) -> dict[str, Any]:
        """Считывает словарь настроек из settings.json."""
        if not self.settings_path.exists():
            return {}
        try:
            with self.settings_path.open("r", encoding="utf-8") as fh:
                raw = json.load(fh)
            if isinstance(raw, dict):
                return raw
        except (OSError, json.JSONDecodeError):
            pass
        return {}

    def _write_settings(self, data: dict[str, Any]) -> None:
        """Атомарно записывает настройки в settings.json."""
        self.settings_path.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = self.settings_path.with_suffix(".tmp")
        with tmp_path.open("w", encoding="utf-8") as fh:
            json.dump(data, fh, ensure_ascii=False, indent=2)
        tmp_path.replace(self.settings_path)

    def load_theme(self) -> str:
        """Загружает сохранённую тему ('light', 'dark' или 'gray') из settings.json."""
        theme = self._read_settings().get("theme")
        if theme in ("light", "dark", "gray"):
            return theme
        return "light"

    def save_theme(self, theme_name: str) -> None:
        """Сохраняет выбранную тему ('light', 'dark' или 'gray') в settings.json."""
        theme = theme_name if theme_name in ("light", "dark", "gray") else "light"
        data = self._read_settings()
        data["theme"] = theme
        self._write_settings(data)

    def load_window_state(self) -> dict[str, Any]:
        """Загружает последнюю сохранённую конфигурацию окна."""
        window = self._read_settings().get("window")
        if isinstance(window, dict):
            return dict(window)
        return {}

    def save_window_state(self, state: dict[str, Any]) -> None:
        """Сохраняет конфигурацию окна в settings.json."""
        data = self._read_settings()
        data["window"] = state
        self._write_settings(data)

    def load(self, seed_defaults: bool = True) -> None:
        """Загружает рецепты из JSON или создаёт стартовый набор при отсутствии файла."""
        if not self.path.exists():
            self._recipes = {}
            if seed_defaults:
                self.reset_to_defaults()
            return

        with self.path.open("r", encoding="utf-8") as fh:
            raw = json.load(fh)

        raw_version = raw.get("version", 1) if isinstance(raw, dict) else 1
        items = raw.get("recipes", raw) if isinstance(raw, dict) else raw
        self._recipes = {}
        needs_migration = not isinstance(raw, dict) or raw_version < SCHEMA_VERSION
        if isinstance(items, list):
            for item in items:
                if isinstance(item, dict):
                    if not isinstance(item.get("usage"), dict):
                        needs_migration = True
                    recipe = Recipe.from_dict(item)
                    self._recipes[recipe.id] = recipe

        if needs_migration and self._recipes:
            self.save()

    def _write_recipes_json(self, target_path: Path) -> int:
        target_path.parent.mkdir(parents=True, exist_ok=True)
        sorted_recipes = sorted(
            self._recipes.values(),
            key=lambda r: _sort_key_name(r.name),
        )
        payload = {
            "version": SCHEMA_VERSION,
            "recipes": [recipe.to_dict() for recipe in sorted_recipes],
        }
        tmp_path = target_path.with_suffix(".tmp")
        with tmp_path.open("w", encoding="utf-8") as fh:
            json.dump(payload, fh, ensure_ascii=False, indent=2)
        tmp_path.replace(target_path)
        return len(sorted_recipes)

    def save(self) -> None:
        """Сохраняет текущую коллекцию рецептов в JSON-файл."""
        self._write_recipes_json(self.path)

    def export_to_file(self, target_path: Path | str) -> int:
        """Экспортирует все рецепты из базы в указанный JSON-файл."""
        return self._write_recipes_json(Path(target_path))

    def import_from_file(self, source_path: Path | str) -> tuple[int, int]:
        """Импортирует рецепты из JSON-файла без дубликатов по имени.

        Возвращает кортеж (добавлено, пропущено).
        """
        src = Path(source_path)
        with src.open("r", encoding="utf-8") as fh:
            raw = json.load(fh)

        items = raw.get("recipes", raw) if isinstance(raw, dict) else raw
        if not isinstance(items, list):
            raise ValueError("Некорректный формат файла: ожидается список рецептов.")

        seen_names = {r.name.strip().casefold() for r in self._recipes.values()}
        added = 0
        skipped = 0

        for item in items:
            if not isinstance(item, dict):
                continue
            recipe = Recipe.from_dict(item)
            name_key = recipe.name.strip().casefold()
            if name_key in seen_names:
                skipped += 1
                continue
            if recipe.id in self._recipes:
                recipe.id = str(uuid.uuid4())
            self._recipes[recipe.id] = recipe
            seen_names.add(name_key)
            added += 1

        if added > 0:
            self.save()
        return added, skipped

    def reset_to_defaults(self) -> int:
        """Очищает базу и заполняет её базовым набором рецептов."""
        self._recipes = {}
        for recipe in get_default_recipes():
            self._recipes[recipe.id] = recipe
        self.save()
        return len(self._recipes)

    def count(self) -> int:
        """Возвращает общее количество рецептов."""
        return len(self._recipes)

    def get(self, recipe_id: str) -> Recipe | None:
        """Возвращает рецепт по его идентификатору."""
        return self._recipes.get(recipe_id)

    def add(self, recipe: Recipe) -> Recipe:
        """Добавляет новый рецепт и сохраняет хранилище."""
        self._recipes[recipe.id] = recipe
        self.save()
        return recipe

    def update(self, recipe: Recipe) -> Recipe:
        """Обновляет существующий рецепт и сохраняет хранилище."""
        if recipe.id not in self._recipes:
            raise KeyError(f"Рецепт с id={recipe.id!r} не найден")
        self._recipes[recipe.id] = recipe
        self.save()
        return recipe

    def delete(self, recipe_id: str) -> bool:
        """Удаляет рецепт по ID. Возвращает True, если рецепт был удалён."""
        if recipe_id not in self._recipes:
            return False
        del self._recipes[recipe_id]
        self.save()
        return True

    def filter_recipes(self, query: str = "") -> list[Recipe]:
        """Возвращает рецепты, отфильтрованные по имени и отсортированные по алфавиту."""
        q = query.strip().casefold()
        recipes: Iterable[Recipe] = self._recipes.values()
        if q:
            recipes = (r for r in recipes if q in r.name.casefold())
        return sorted(recipes, key=lambda r: _sort_key_name(r.name))

    def _grouped_by(
        self,
        key_fn: Callable[[Recipe], str],
        query: str = "",
    ) -> list[tuple[str, list[Recipe]]]:
        filtered = self.filter_recipes(query)
        groups: dict[str, list[Recipe]] = defaultdict(list)
        for recipe in filtered:
            groups[key_fn(recipe)].append(recipe)

        return [
            (group_name, sorted(groups[group_name], key=lambda r: _sort_key_name(r.name)))
            for group_name in sorted(groups.keys(), key=_sort_key_name)
        ]

    def grouped_by_base(self, query: str = "") -> list[tuple[str, list[Recipe]]]:
        """Возвращает группы (базовый_рецепт, [рецепты...]), отсортированные по алфавиту."""
        return self._grouped_by(
            lambda r: r.film_simulation.strip() or "Без базового рецепта",
            query=query,
        )

    def grouped_by_author(self, query: str = "") -> list[tuple[str, list[Recipe]]]:
        """Возвращает группы (автор, [рецепты...]), отсортированные по алфавиту."""
        return self._grouped_by(
            lambda r: r.author.strip() or "Без автора",
            query=query,
        )

    def known_authors(self) -> list[str]:
        """Возвращает отсортированный список уникальных авторов из базы."""
        authors = {r.author.strip() for r in self._recipes.values() if r.author.strip()}
        return sorted(authors, key=_sort_key_name)

    def filter_recipes_by_usage(
        self,
        query: str = "",
        *,
        lighting: str = "",
        genre: str = "",
        mood: str = "",
        pace: str = "",
        season: str | None = None,
    ) -> list[Recipe]:
        """Возвращает рецепты, отфильтрованные по имени и признакам применения."""
        recipes = self.filter_recipes(query)
        result: list[Recipe] = []
        for recipe in recipes:
            usage = recipe.usage
            if lighting and lighting not in usage.get("lighting", []):
                continue
            if genre and genre not in usage.get("genres", []):
                continue
            if mood and usage.get("mood") != mood:
                continue
            if pace and usage.get("pace") != pace:
                continue
            if season is not None and usage.get("season", "") != season:
                continue
            result.append(recipe)
        return result

    def grouped_by_usage(
        self,
        group_by: str = "lighting",
        query: str = "",
        *,
        lighting: str = "",
        genre: str = "",
        mood: str = "",
        pace: str = "",
        season: str | None = None,
    ) -> list[tuple[str, str, list[Recipe]]]:
        """Возвращает группы (код_признака, название, [рецепты...]) по выбранному признаку."""
        filtered = self.filter_recipes_by_usage(
            query,
            lighting=lighting,
            genre=genre,
            mood=mood,
            pace=pace,
            season=season,
        )
        option_maps = {
            "lighting": USAGE_LIGHTING_OPTIONS,
            "genres": USAGE_GENRE_OPTIONS,
            "mood": USAGE_MOOD_OPTIONS,
            "pace": USAGE_PACE_OPTIONS,
            "season": USAGE_SEASON_OPTIONS,
        }
        options = option_maps.get(group_by, USAGE_LIGHTING_OPTIONS)
        buckets: dict[str, list[Recipe]] = defaultdict(list)

        for recipe in filtered:
            usage = recipe.usage
            if group_by in ("lighting", "genres"):
                values = usage.get(group_by, [])
                for code in values:
                    if code in options:
                        buckets[code].append(recipe)
            else:
                code = str(usage.get(group_by, ""))
                if code in options:
                    buckets[code].append(recipe)

        groups: list[tuple[str, str, list[Recipe]]] = []
        for code, (label, _desc) in options.items():
            items = buckets.get(code)
            if items:
                groups.append((code, label, sorted(items, key=lambda r: _sort_key_name(r.name))))
        return groups
