"""Модель данных и справочники параметров рецептов Fujifilm X-Trans IV / V."""

from __future__ import annotations

from dataclasses import dataclass, field, asdict
from typing import Any
import uuid

SENSORS = (
    "X-Trans IV",
    "X-Trans V",
    "X-Trans IV / V",
)

FILM_SIMULATIONS = (
    "Provia / Standard",
    "Velvia / Vivid",
    "Astia / Soft",
    "Classic Chrome",
    "PRO Neg. Hi",
    "PRO Neg. Std",
    "Classic Neg.",
    "Nostalgic Neg.",
    "REALA ACE",
    "Eterna / Cinema",
    "Eterna Bleach Bypass",
    "Acros",
    "Acros + Ye",
    "Acros + R",
    "Acros + G",
    "Monochrome",
    "Sepia",
)

DYNAMIC_RANGES = (
    "DR100",
    "DR200",
    "DR400",
    "DR Auto",
)

GRAIN_EFFECTS = (
    "Off",
    "Weak / Small",
    "Weak / Large",
    "Strong / Small",
    "Strong / Large",
)

COLOR_CHROME_OPTIONS = (
    "Off",
    "Weak",
    "Strong",
)

WHITE_BALANCES = (
    "Auto",
    "Auto (White Priority)",
    "Auto (Ambience Priority)",
    "Daylight",
    "Shade",
    "Fluorescent 1",
    "Fluorescent 2",
    "Fluorescent 3",
    "Incandescent",
    "Underwater",
    "Kelvin",
)

TONE_VALUES = [x / 2 for x in range(-4, 9)]  # -2.0 .. +4.0 шаг 0.5
INT_4_VALUES = list(range(-4, 5))            # -4 .. +4
CLARITY_VALUES = list(range(-5, 6))          # -5 .. +5
WB_SHIFT_VALUES = list(range(-9, 10))        # -9 .. +9

ISO_PRESETS = (
    "Auto (до 1600)",
    "Auto (до 3200)",
    "Auto (до 6400)",
    "Auto (до 12800)",
    "160",
    "320",
    "640",
    "800",
    "1600",
)

EXPOSURE_COMP_PRESETS = (
    "-1",
    "-2/3",
    "-1/3",
    "0",
    "+1/3",
    "+2/3",
    "+1",
    "0 — +2/3",
    "+1/3 — +2/3",
    "-1/3 — +1/3",
)


def format_signed_int(value: int) -> str:
    """Форматирует целое число со знаком (+ для положительных)."""
    if value > 0:
        return f"+{value}"
    return str(value)


def format_tone_value(value: float) -> str:
    """Форматирует значение тоновой кривой (-2..+4 с шагом 0.5)."""
    if value == int(value):
        num_str = str(int(value))
    else:
        num_str = f"{value:.1f}"
    if value > 0:
        return f"+{num_str}"
    return num_str


def _parse_int(value: Any, default: int = 0, min_val: int = -9, max_val: int = 9) -> int:
    try:
        parsed = int(float(str(value).strip()))
    except (ValueError, TypeError):
        return default
    return max(min_val, min(max_val, parsed))


def _parse_tone(value: Any, default: float = 0.0) -> float:
    try:
        parsed = float(str(value).strip())
    except (ValueError, TypeError):
        return default
    parsed = round(parsed * 2) / 2
    return max(-2.0, min(4.0, parsed))


@dataclass
class Recipe:
    """Модель рецепта плёночной симуляции Fujifilm X-Trans IV / V."""

    name: str
    film_simulation: str = "Classic Chrome"
    sensor: str = "X-Trans IV / V"
    dynamic_range: str = "DR200"
    grain_effect: str = "Weak / Small"
    color_chrome_effect: str = "Weak"
    color_chrome_fx_blue: str = "Off"
    white_balance: str = "Daylight"
    wb_kelvin: str = ""
    wb_shift_red: int = 0
    wb_shift_blue: int = 0
    highlights: float = 0.0
    shadows: float = 0.0
    color: int = 0
    sharpness: int = 0
    noise_reduction: int = -4
    clarity: int = 0
    iso: str = "Auto (до 6400)"
    exposure_compensation: str = "0 — +2/3"
    author: str = ""
    notes: str = ""
    id: str = field(default_factory=lambda: str(uuid.uuid4()))

    def wb_display(self) -> str:
        """Возвращает человекочитаемую строку баланса белого и сдвига."""
        wb = self.white_balance.strip() or "Auto"
        if wb == "Kelvin" and self.wb_kelvin.strip():
            kelvin = self.wb_kelvin.strip()
            if not kelvin.lower().endswith("k"):
                kelvin = f"{kelvin}K"
            wb_str = f"Kelvin ({kelvin})"
        else:
            wb_str = wb
        shift = (
            f"R: {format_signed_int(self.wb_shift_red)}, "
            f"B: {format_signed_int(self.wb_shift_blue)}"
        )
        return f"{wb_str}  ({shift})"

    def to_dict(self) -> dict[str, Any]:
        """Преобразует рецепт в словарь для сериализации в JSON."""
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Recipe":
        """Создаёт экземпляр Recipe из словаря с безопасными значениями по умолчанию."""
        raw_id = str(data.get("id") or "").strip() or str(uuid.uuid4())
        name = str(data.get("name") or "").strip() or "Без названия"
        film_sim = str(data.get("film_simulation") or "").strip() or "Classic Chrome"
        sensor = str(data.get("sensor") or "").strip() or "X-Trans IV / V"

        return cls(
            id=raw_id,
            name=name,
            film_simulation=film_sim,
            sensor=sensor,
            dynamic_range=str(data.get("dynamic_range") or "DR200"),
            grain_effect=str(data.get("grain_effect") or "Off"),
            color_chrome_effect=str(data.get("color_chrome_effect") or "Off"),
            color_chrome_fx_blue=str(data.get("color_chrome_fx_blue") or "Off"),
            white_balance=str(data.get("white_balance") or "Auto"),
            wb_kelvin=str(data.get("wb_kelvin") or ""),
            wb_shift_red=_parse_int(data.get("wb_shift_red"), 0, -9, 9),
            wb_shift_blue=_parse_int(data.get("wb_shift_blue"), 0, -9, 9),
            highlights=_parse_tone(data.get("highlights"), 0.0),
            shadows=_parse_tone(data.get("shadows"), 0.0),
            color=_parse_int(data.get("color"), 0, -4, 4),
            sharpness=_parse_int(data.get("sharpness"), 0, -4, 4),
            noise_reduction=_parse_int(data.get("noise_reduction"), -4, -4, 4),
            clarity=_parse_int(data.get("clarity"), 0, -5, 5),
            iso=str(data.get("iso") or "Auto (до 6400)"),
            exposure_compensation=str(data.get("exposure_compensation") or "0"),
            author=str(data.get("author") or "").strip(),
            notes=str(data.get("notes") or ""),
        )
