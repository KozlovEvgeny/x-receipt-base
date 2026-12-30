"""Модель данных и справочники параметров рецептов Fujifilm X-Trans IV / V."""

from __future__ import annotations

from dataclasses import dataclass, field, asdict
import re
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

# Признаки применения рецепта (версия базы 2)
USAGE_LIGHTING_OPTIONS: dict[str, tuple[str, str]] = {
    "all_light": ("Любое освещение", "Освещение: универсальный — подходит для дня, пасмурной погоды и вечера"),
    "sunny": ("Яркий день", "Освещение: яркое солнце и ясная дневная погода"),
    "golden_hour": ("Золотой час", "Освещение: золотой час, закат, рассвет и контровой свет"),
    "overcast": ("Пасмурно / тень", "Освещение: пасмурная погода, мягкий рассеянный свет, туман или дождь"),
    "night": ("Ночь / неон", "Освещение: сумерки, ночной город, неон и уличные огни"),
    "indoor": ("Помещение", "Освещение: интерьер, кафе, искусственный и ламповый свет"),
}

USAGE_GENRE_OPTIONS: dict[str, tuple[str, str]] = {
    "street": ("Улица", "Жанр: уличная, документальная и репортажная съёмка"),
    "portrait": ("Портрет", "Жанр: портреты, люди и естественные оттенки кожи"),
    "landscape": ("Пейзаж", "Жанр: природа, пейзажи, лес, горы и море"),
    "architecture": ("Архитектура", "Жанр: архитектура, фасады и городская геометрия"),
    "travel": ("Путешествия", "Жанр: путешествия, прогулки и повседневные истории"),
}

USAGE_MOOD_OPTIONS: dict[str, tuple[str, str]] = {
    "bw": ("Ч/Б", "Палитра: чёрно-белый монохром"),
    "warm": ("Тёплый", "Палитра: тёплые, золотистые и винтажные оттенки"),
    "cool": ("Прохладный", "Палитра: прохладные, синие и бирюзовые оттенки"),
    "neutral": ("Сбалансированный", "Палитра: естественная и сбалансированная цветопередача"),
}

USAGE_PACE_OPTIONS: dict[str, tuple[str, str]] = {
    "fast": ("Быстрая съёмка", "Темп съёмки: мгновенное сохранение без задержек (Clarity = 0)"),
    "slow": ("Неспешная съёмка", "Темп съёмки: небольшая пауза сохранения из-за Clarity ≠ 0"),
}

USAGE_SEASON_OPTIONS: dict[str, tuple[str, str]] = {
    "": ("Всесезонный", ""),
    "summer": ("Лето", "Сезон: лето, море, пляж и яркое солнце"),
    "autumn": ("Осень", "Сезон: осень, тёплая листва и золотые пейзажи"),
    "winter": ("Зима", "Сезон: зима, снег и новогодние праздники"),
}

_BW_SIMS = {"acros", "acros + ye", "acros + r", "acros + g", "monochrome", "sepia"}


def normalize_usage_profile(
    raw: Any,
    *,
    fallback: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Нормализует словарь признаков применения рецепта."""
    base = fallback or {
        "lighting": ["all_light"],
        "genres": ["travel"],
        "mood": "neutral",
        "pace": "fast",
        "season": "",
    }
    if not isinstance(raw, dict):
        return {
            "lighting": list(base["lighting"]),
            "genres": list(base["genres"]),
            "mood": str(base["mood"]),
            "pace": str(base["pace"]),
            "season": str(base["season"]),
        }

    raw_lighting = raw.get("lighting")
    if isinstance(raw_lighting, str):
        raw_lighting = [raw_lighting]
    lighting: list[str] = []
    if isinstance(raw_lighting, list):
        for item in raw_lighting:
            code = str(item).strip()
            if code in USAGE_LIGHTING_OPTIONS and code not in lighting:
                lighting.append(code)
    if "all_light" in lighting and len(lighting) > 1:
        lighting = ["all_light"]
    if not lighting:
        lighting = list(base["lighting"])
    lighting = lighting[:2]

    raw_genres = raw.get("genres")
    if isinstance(raw_genres, str):
        raw_genres = [raw_genres]
    genres: list[str] = []
    if isinstance(raw_genres, list):
        for item in raw_genres:
            code = str(item).strip()
            if code in USAGE_GENRE_OPTIONS and code not in genres:
                genres.append(code)
    if not genres:
        genres = list(base["genres"])
    genres = genres[:3]

    mood = str(raw.get("mood") or "").strip()
    if mood not in USAGE_MOOD_OPTIONS:
        mood = str(base["mood"])

    pace = str(raw.get("pace") or "").strip()
    if pace not in USAGE_PACE_OPTIONS:
        pace = str(base["pace"])

    season = str(raw.get("season") if raw.get("season") is not None else base["season"]).strip()
    if season not in USAGE_SEASON_OPTIONS:
        season = ""

    return {
        "lighting": lighting,
        "genres": genres,
        "mood": mood,
        "pace": pace,
        "season": season,
    }


def infer_usage_profile(recipe: "Recipe") -> dict[str, Any]:
    """Определяет признаки применения рецепта на основе текста рекомендаций и параметров."""
    name_low = (recipe.name or "").casefold()
    notes_low = (recipe.notes or "").casefold()
    text = f"{name_low} {notes_low}"
    sim_low = (recipe.film_simulation or "").strip().casefold()

    # 1. Освещение
    lighting: list[str] = []
    if re.search(
        r"\bлюбом\s+освещ|\bлюбых\s+услов|\bпри\s+любом\s+свет|\bпри\s+разном\s+освещ|\bуниверсальн\w*\s+(?:повседнев|рецепт|на\s+каждый)",
        text,
    ):
        lighting.append("all_light")
    else:
        if re.search(r"\bноч\w*|\bсумерк\w*|\bнеон\w*|\bфонар\w*|\bвитрин\w*|\bвечерн\w*\s+(?:город|огн|улиц|освещ)", text):
            lighting.append("night")
        if re.search(r"\bзолот\w*\s+час|\bзакат\w*|\bрассвет\w*|\bпредзакат\w*|\bконтров\w*", text):
            lighting.append("golden_hour")
        if re.search(r"\bярк\w*\s+(?:солн|дн|свет)|\bсолнечн\w*|\bполдень\b|\bполуденн\w*|\bпляж\w*|\bпри\s+дневном|\bясн\w*\s+(?:дн|погод|солн)|\bдневн\w*\s+(?:солн|свет|прогул|погод|рецепт)", text):
            lighting.append("sunny")
        if re.search(r"\bпасмур\w*|\bдожд\w*|\bтуман\w*|\bоблачн\w*|\bрассеянн\w*\s+свет|\bмягк\w*\s+свет|\bв\s+тени\b", text):
            lighting.append("overcast")
        if re.search(r"\bпомещен\w*|\bинтерьер\w*|\bдомашн\w*|\bкафе\b|\bсвеч\w*|\bгирлянд\w*|\bламп\w*|\bискусственн\w*\s+свет", text):
            lighting.append("indoor")

    if not lighting:
        wb_low = (recipe.white_balance or "").casefold()
        if wb_low.startswith("auto"):
            lighting = ["all_light"]
        elif wb_low in ("incandescent", "fluorescent 1", "fluorescent 2", "fluorescent 3"):
            lighting = ["night"]
        elif wb_low == "shade":
            lighting = ["overcast"]
        else:
            lighting = ["sunny"]
    lighting = lighting[:2]

    # 2. Жанры
    genres: list[str] = []
    if re.search(r"\bуличн\w*|\bстрит\w*|\bгородск\w*|\bпереулк\w*|\bурбан\w*|\bрепортаж\w*|\bдокументал\w*", text):
        genres.append("street")
    if re.search(r"\bпортрет\w*|\bлюд\w*|\bоттенк\w*\s+кож|\bтон\w*\s+кож|\bсемейн\w*", text):
        genres.append("portrait")
    if re.search(
        r"\bпейзаж\w*|\bприрод\w*|\bлес(?:а|у|ов|н\w*)?\b|\bгор(?:а|ы|н\w*|ах)\b|\bмор(?:е|я|ск\w*)\b|\bпляж\w*|\bприбреж\w*|\bостров\w*|\bботаник\w*|\bцвет(?:ы|ов|ам|ах)\b|\bпарк\w*",
        text,
    ):
        genres.append("landscape")
    if re.search(r"\bархитектур\w*|\bфасад\w*|\bздан\w*|\bгеометр\w*", text):
        genres.append("architecture")
    if re.search(r"\bпутешеств\w*|\bтрэвел\w*|\bпрогулк\w*|\bотпуск\w*|\bповседневн\w*", text):
        genres.append("travel")

    if not genres:
        genres = ["street", "travel"]
    genres = genres[:3]

    # 3. Цветовой характер
    if sim_low in _BW_SIMS or re.search(r"\bчёрно-бел\w*|\bчерно-бел\w*", text):
        mood = "bw"
    else:
        warm_score = 0
        cool_score = 0
        if re.search(r"\bтёпл\w*|\bтепл\w*|\bянтар\w*|\bзолот\w*|\bмедов\w*|\bрыж\w*|\bкремов\w*|\bосенн\w*|\bоранжев\w*", text):
            warm_score += 2
        if re.search(r"\bпрохлад\w*|\bхолод\w*|\bбирюз\w*|\bциан\w*|\bледян\w*|\bсине-зел\w*|\bизумруд\w*|\bголуб\w*\s+оттен", text):
            cool_score += 2
        if recipe.wb_shift_red - recipe.wb_shift_blue >= 4:
            warm_score += 2
        elif recipe.wb_shift_blue - recipe.wb_shift_red >= 3:
            cool_score += 2
        elif recipe.wb_shift_red > 0 and recipe.wb_shift_blue < 0:
            warm_score += 1
        elif recipe.wb_shift_red < 0 and recipe.wb_shift_blue >= 0:
            cool_score += 1

        if warm_score > cool_score and warm_score >= 2:
            mood = "warm"
        elif cool_score > warm_score and cool_score >= 2:
            mood = "cool"
        else:
            mood = "neutral"

    # 4. Темп съёмки (Clarity)
    pace = "fast" if recipe.clarity == 0 else "slow"

    # 5. Сезонность (только при явной привязке)
    season = ""
    if re.search(r"\bрождеств\w*|\bновогод\w*|\bзимн\w*|\bзима\b|\bснег\w*|\bchristmas\b|\bwinter\b", text):
        season = "winter"
    elif re.search(r"\bосенн\w*|\bосень\w*|\bautumn\b", text):
        season = "autumn"
    elif re.search(r"\bлетн\w*|\bлето\b|\bпляж\w*|\bтропич\w*|\bкурорт\w*|\bsummer\b", text):
        season = "summer"

    return {
        "lighting": lighting,
        "genres": genres,
        "mood": mood,
        "pace": pace,
        "season": season,
    }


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
    usage: dict[str, Any] = field(default_factory=dict)
    id: str = field(default_factory=lambda: str(uuid.uuid4()))

    def __post_init__(self) -> None:
        inferred = infer_usage_profile(self)
        if not self.usage:
            self.usage = inferred
        else:
            self.usage = normalize_usage_profile(self.usage, fallback=inferred)

    def usage_icon_specs(self) -> list[tuple[str, str, str]]:
        """Возвращает упорядоченный список (категория, код, текст подсказки) для значков."""
        profile = normalize_usage_profile(self.usage, fallback=infer_usage_profile(self))
        specs: list[tuple[str, str, str]] = []
        for code in profile["lighting"]:
            specs.append(("lighting", code, USAGE_LIGHTING_OPTIONS[code][1]))
        for code in profile["genres"]:
            specs.append(("genre", code, USAGE_GENRE_OPTIONS[code][1]))
        mood_code = profile["mood"]
        specs.append(("mood", mood_code, USAGE_MOOD_OPTIONS[mood_code][1]))
        pace_code = profile["pace"]
        specs.append(("pace", pace_code, USAGE_PACE_OPTIONS[pace_code][1]))
        season_code = profile["season"]
        if season_code:
            specs.append(("season", season_code, USAGE_SEASON_OPTIONS[season_code][1]))
        return specs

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
            usage=data.get("usage") if isinstance(data.get("usage"), dict) else {},
        )
