"""Хранилище рецептов (JSON) и операции сортировки, группировки и фильтрации."""

from __future__ import annotations

from collections import defaultdict
import json
from pathlib import Path
from typing import Any, Iterable

from default_recipes import get_default_recipes
from models import Recipe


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
        """Загружает сохранённую тему ('light' или 'dark') из settings.json."""
        theme = self._read_settings().get("theme")
        if theme in ("light", "dark"):
            return theme
        return "light"

    def save_theme(self, theme_name: str) -> None:
        """Сохраняет выбранную тему ('light' или 'dark') в settings.json."""
        theme = theme_name if theme_name in ("light", "dark") else "light"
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
                for recipe in get_default_recipes():
                    self._recipes[recipe.id] = recipe
                self.save()
            return

        with self.path.open("r", encoding="utf-8") as fh:
            raw = json.load(fh)

        items = raw.get("recipes", raw) if isinstance(raw, dict) else raw
        self._recipes = {}
        if isinstance(items, list):
            for item in items:
                if isinstance(item, dict):
                    recipe = Recipe.from_dict(item)
                    self._recipes[recipe.id] = recipe

    def save(self) -> None:
        """Сохраняет текущую коллекцию рецептов в JSON-файл."""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        sorted_recipes = sorted(
            self._recipes.values(),
            key=lambda r: _sort_key_name(r.name),
        )
        payload = {
            "version": 1,
            "recipes": [recipe.to_dict() for recipe in sorted_recipes],
        }
        tmp_path = self.path.with_suffix(".tmp")
        with tmp_path.open("w", encoding="utf-8") as fh:
            json.dump(payload, fh, ensure_ascii=False, indent=2)
        tmp_path.replace(self.path)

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

    def grouped_by_base(self, query: str = "") -> list[tuple[str, list[Recipe]]]:
        """Возвращает группы (базовый_рецепт, [рецепты...]), отсортированные по алфавиту."""
        filtered = self.filter_recipes(query)
        groups: dict[str, list[Recipe]] = defaultdict(list)
        for recipe in filtered:
            group_name = recipe.film_simulation.strip() or "Без базового рецепта"
            groups[group_name].append(recipe)

        result: list[tuple[str, list[Recipe]]] = []
        for group_name in sorted(groups.keys(), key=_sort_key_name):
            items = sorted(groups[group_name], key=lambda r: _sort_key_name(r.name))
            result.append((group_name, items))
        return result
