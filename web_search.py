"""Поиск и парсинг рецептов Fujifilm X-Trans IV / V из открытых источников в сети."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
import html
from html.parser import HTMLParser
import json
import re
from typing import Callable
import urllib.error
import urllib.parse
import urllib.request

from models import Recipe

USER_AGENT = "Mozilla/5.0 (X11; Linux x86_64) XReceiptBase/1.0"

FUJIXWEEKLY_INDEXES = (
    ("X-Trans IV", "https://fujixweekly.com/fujifilm-x-trans-iv-recipes/"),
    ("X-Trans V", "https://fujixweekly.com/fujifilm-x-trans-v-recipes/"),
)
FILM_RECIPES_SEARCH_URL = "https://film.recipes/wp-json/wp/v2/posts?search={query}&per_page=10"


class WebSearchError(Exception):
    """Ошибка сетевого запроса при поиске рецепта."""


class RecipeParseError(Exception):
    """Не удалось распознать параметры рецепта на странице."""


@dataclass
class WebRecipeHit:
    """Найденная в сети ссылка на рецепт."""

    title: str
    url: str
    source: str
    sensor_hint: str = "X-Trans IV / V"
    raw_html: str | None = None


def _normalize_dashes(text: str) -> str:
    return (
        text.replace("\u2011", "-")
        .replace("\u2013", "-")
        .replace("\u2014", "-")
        .replace("\u2212", "-")
        .replace("\xa0", " ")
    )


def _clean_text(text: str) -> str:
    text = _normalize_dashes(html.unescape(text))
    return re.sub(r"\s+", " ", text).strip()


class _TableAndBlockParser(HTMLParser):
    """Извлекает строки таблиц настроек, текстовые строки и абзацы описания."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.table_pairs: list[tuple[str, str]] = []
        self.lines: list[str] = []
        self.paragraphs: list[str] = []

        self._in_tr = False
        self._in_td = False
        self._current_cells: list[str] = []
        self._cell_buf: list[str] = []

        self._in_p = False
        self._p_buf: list[str] = []
        self._line_buf: list[str] = []
        self._skip_depth = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        t = tag.lower()
        if t in ("script", "style", "noscript"):
            self._skip_depth += 1
            return
        if self._skip_depth > 0:
            return

        if t == "tr":
            self._in_tr = True
            self._current_cells = []
        elif t in ("td", "th") and self._in_tr:
            self._in_td = True
            self._cell_buf = []
        elif t == "p":
            self._in_p = True
            self._p_buf = []
        elif t == "br":
            self._flush_line()

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t in ("script", "style", "noscript"):
            if self._skip_depth > 0:
                self._skip_depth -= 1
            return
        if self._skip_depth > 0:
            return

        if t in ("td", "th") and self._in_td:
            self._current_cells.append(_clean_text("".join(self._cell_buf)))
            self._in_td = False
            self._cell_buf = []
        elif t == "tr" and self._in_tr:
            if len(self._current_cells) >= 2 and self._current_cells[0]:
                self.table_pairs.append((self._current_cells[0], self._current_cells[1]))
            self._in_tr = False
            self._current_cells = []
        elif t == "p" and self._in_p:
            para = _clean_text("".join(self._p_buf))
            if para:
                self.paragraphs.append(para)
            self._in_p = False
            self._p_buf = []
            self._flush_line()
        elif t in ("div", "li", "h1", "h2", "h3", "h4", "h5", "h6", "tr"):
            self._flush_line()

    def handle_data(self, data: str) -> None:
        if self._skip_depth > 0:
            return
        if self._in_td:
            self._cell_buf.append(data)
        if self._in_p:
            self._p_buf.append(data)
        self._line_buf.append(data)

    def _flush_line(self) -> None:
        line = _clean_text("".join(self._line_buf))
        self._line_buf = []
        if line:
            self.lines.append(line)

    def close(self) -> None:
        super().close()
        self._flush_line()


def _normalize_film_simulation(raw: str) -> str:
    val = _clean_text(raw)
    low = val.casefold()
    mapping = [
        ("classic chrome", "Classic Chrome"),
        ("classic neg", "Classic Neg."),
        ("nostalgic neg", "Nostalgic Neg."),
        ("reala ace", "REALA ACE"),
        ("pro neg. hi", "PRO Neg. Hi"),
        ("pro neg hi", "PRO Neg. Hi"),
        ("pro negative hi", "PRO Neg. Hi"),
        ("pro neg. std", "PRO Neg. Std"),
        ("pro neg std", "PRO Neg. Std"),
        ("pro negative std", "PRO Neg. Std"),
        ("eterna bleach", "Eterna Bleach Bypass"),
        ("eterna", "Eterna / Cinema"),
        ("provia", "Provia / Standard"),
        ("velvia", "Velvia / Vivid"),
        ("astia", "Astia / Soft"),
        ("acros + r", "Acros + R"),
        ("acros + red", "Acros + R"),
        ("acros + ye", "Acros + Ye"),
        ("acros + y", "Acros + Ye"),
        ("acros + g", "Acros + G"),
        ("acros", "Acros"),
        ("monochrome", "Monochrome"),
        ("sepia", "Sepia"),
    ]
    for prefix, canonical in mapping:
        if prefix in low:
            return canonical
    return val or "Classic Chrome"


def _normalize_grain(raw: str) -> str:
    low = _clean_text(raw).casefold()
    if not low or "off" in low:
        return "Off"
    strength = "Strong" if "strong" in low else "Weak"
    size = "Large" if "large" in low else "Small"
    return f"{strength} / {size}"


def _normalize_color_chrome(raw: str) -> str:
    low = _clean_text(raw).casefold()
    if "strong" in low:
        return "Strong"
    if "weak" in low:
        return "Weak"
    return "Off"


def _normalize_dr(raw: str) -> str:
    low = _clean_text(raw).casefold()
    if "400" in low:
        return "DR400"
    if "200" in low:
        return "DR200"
    if "100" in low:
        return "DR100"
    if "auto" in low:
        return "DR Auto"
    return "DR200"


def _parse_number(raw: str, default: float = 0.0) -> float:
    cleaned = _normalize_dashes(raw)
    match = re.search(r"[+-]?\d+(?:\.\d+)?", cleaned)
    if not match:
        return default
    try:
        return float(match.group(0))
    except ValueError:
        return default


def _parse_white_balance(raw: str) -> tuple[str, str, int, int]:
    cleaned = _clean_text(raw)
    low = cleaned.casefold()

    kelvin = ""
    kelvin_match = re.search(r"(\d{4})\s*k\b", low)
    if kelvin_match:
        kelvin = f"{kelvin_match.group(1)}K"

    if kelvin_match or "kelvin" in low:
        wb_name = "Kelvin"
    elif "white priority" in low:
        wb_name = "Auto (White Priority)"
    elif "ambience priority" in low:
        wb_name = "Auto (Ambience Priority)"
    elif "daylight" in low:
        wb_name = "Daylight"
    elif "shade" in low:
        wb_name = "Shade"
    elif "fluorescent 1" in low or "fl 1" in low:
        wb_name = "Fluorescent 1"
    elif "fluorescent 2" in low or "fl 2" in low:
        wb_name = "Fluorescent 2"
    elif "fluorescent 3" in low or "fl 3" in low:
        wb_name = "Fluorescent 3"
    elif "fluorescent" in low:
        wb_name = "Fluorescent 1"
    elif "incandescent" in low:
        wb_name = "Incandescent"
    elif "underwater" in low:
        wb_name = "Underwater"
    else:
        wb_name = "Auto"

    red = 0
    blue = 0

    r_match = re.search(r"(?:r\s*:\s*([+-]?\d+)|([+-]?\d+)\s*red\b)", low)
    if r_match:
        val = r_match.group(1) or r_match.group(2)
        red = int(val)

    b_match = re.search(r"(?:b\s*:\s*([+-]?\d+)|([+-]?\d+)\s*blue\b)", low)
    if b_match:
        val = b_match.group(1) or b_match.group(2)
        blue = int(val)

    red = max(-9, min(9, red))
    blue = max(-9, min(9, blue))
    return wb_name, kelvin, red, blue


def _clean_recipe_title(title: str) -> str:
    cleaned = _clean_text(title)
    # Убираем суффиксы вида "— Fujifilm X100V Film Simulation Recipe" и "Film Recipe"
    cleaned = re.sub(
        r"\s*[—–-]\s*Fujifilm\b.*$",
        "",
        cleaned,
        flags=re.IGNORECASE,
    )
    cleaned = re.sub(r"\s*\bFilm Simulation Recipe\b.*$", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\s*\bFilm Recipe\b$", "", cleaned, flags=re.IGNORECASE)
    return cleaned.strip(" -–—:") or _clean_text(title)


def _extract_entry_content_html(raw_html: str) -> str:
    """Сужает HTML до блока основного содержимого поста WordPress, если он найден."""
    match = re.search(
        r'<div[^>]+class="[^"]*entry-content[^"]*"[^>]*>(.*)',
        raw_html,
        flags=re.IGNORECASE | re.DOTALL,
    )
    if match:
        chunk = match.group(1)
        end = re.search(r'<div[^>]+id="comments"', chunk, flags=re.IGNORECASE)
        if end:
            chunk = chunk[: end.start()]
        return chunk
    return raw_html


def _localize_iso(raw: str) -> str:
    val = _clean_text(raw)
    if not val:
        return "Auto (до 6400)"
    m = re.match(r"^auto[,\s]+(?:up\s+to\s+)?(?:iso\s*)?(\d+)$", val, flags=re.IGNORECASE)
    if m:
        return f"Auto (до {m.group(1)})"
    m_up = re.match(r"^up\s+to\s+(?:iso\s*)?(\d+)$", val, flags=re.IGNORECASE)
    if m_up:
        return f"Auto (до {m_up.group(1)})"
    val = re.sub(r"\bISO\s+", "", val, flags=re.IGNORECASE)
    val = re.sub(r"\s+to\s+", " — ", val, flags=re.IGNORECASE)
    return val


def _localize_exposure_comp(raw: str) -> str:
    val = _clean_text(raw)
    val = re.sub(r"\s*\((?:typically|depending[^)]*)\)\s*$", "", val, flags=re.IGNORECASE).strip()
    val = re.sub(r"\s+to\s+", " — ", val, flags=re.IGNORECASE)
    return val or "0"


def _split_text_chunks(text: str, max_len: int = 420) -> list[str]:
    """Разбивает текст на фрагменты не длиннее max_len по границам предложений."""
    if len(text) <= max_len:
        return [text]

    sentences = re.split(r"(?<=[.!?])\s+", text)
    chunks: list[str] = []
    buf = ""
    for sent in sentences:
        if len(sent) > max_len:
            if buf:
                chunks.append(buf)
                buf = ""
            for i in range(0, len(sent), max_len):
                chunks.append(sent[i : i + max_len])
            continue
        candidate = f"{buf} {sent}".strip() if buf else sent
        if len(candidate) <= max_len:
            buf = candidate
        else:
            if buf:
                chunks.append(buf)
            buf = sent
    if buf:
        chunks.append(buf)
    return chunks


def translate_to_russian(text: str, timeout: float = 10.0) -> str:
    """Переводит англоязычное описание рецепта на русский язык через MyMemory API.

    При сетевой ошибке или недоступности сервиса возвращает исходный текст без исключений.
    """
    if not text.strip():
        return text

    paragraphs = text.split("\n\n")
    translated_paragraphs: list[str] = []

    for para in paragraphs:
        stripped = para.strip()
        if not stripped:
            continue
        # Строку источника и уже русскоязычные абзацы оставляем без изменений
        if stripped.startswith("Источник:"):
            translated_paragraphs.append(stripped)
            continue
        cyr_count = len(re.findall(r"[а-яА-ЯёЁ]", stripped))
        lat_count = len(re.findall(r"[a-zA-Z]", stripped))
        if cyr_count > 0 and cyr_count >= lat_count:
            translated_paragraphs.append(stripped)
            continue

        translated_chunks: list[str] = []
        for chunk in _split_text_chunks(stripped):
            try:
                query = urllib.parse.urlencode({"q": chunk, "langpair": "en|ru"})
                url = f"https://api.mymemory.translated.net/get?{query}"
                req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
                with urllib.request.urlopen(req, timeout=timeout) as resp:
                    payload = json.loads(resp.read().decode("utf-8"))
                status = payload.get("responseStatus")
                translated = (payload.get("responseData") or {}).get("translatedText") or ""
                if (
                    status == 200
                    and translated
                    and "MYMEMORY WARNING" not in translated.upper()
                ):
                    translated_chunks.append(html.unescape(translated).strip())
                else:
                    translated_chunks.append(chunk)
            except Exception:
                translated_chunks.append(chunk)
        translated_paragraphs.append(" ".join(translated_chunks))

    return "\n\n".join(translated_paragraphs)


def _infer_author_from_url(source_url: str) -> str:
    low = source_url.casefold()
    if "fujixweekly.com" in low:
        return "Fuji X Weekly"
    if "film.recipes" in low:
        return "Film.Recipes"
    return ""


def parse_recipe_from_html(
    raw_html: str,
    title: str,
    source_url: str,
    sensor_hint: str = "X-Trans IV / V",
    author: str = "",
) -> Recipe:
    """Парсит HTML-страницу рецепта и возвращает объект Recipe."""
    content_html = _extract_entry_content_html(raw_html)
    parser = _TableAndBlockParser()
    parser.feed(content_html)
    parser.close()

    kv_pairs: list[tuple[str, str]] = list(parser.table_pairs)

    # Дополнительно ищем строки вида "Key: Value" из текстовых блоков (формат Fuji X Weekly)
    known_prefix_re = re.compile(
        r"^(Film Simulation|Dynamic Range|D-Range|Grain Effect|Color Chrome Effect Blue|"
        r"Color Chrome FX Blue|Col\.?\s*Chr\.?\s*Blue|Color Chrome Effect|Col\.?\s*Chr\.?\s*Effect|"
        r"White Balance|Highlights?|Shadows?|Colou?r|Sharpness|Sharpening|"
        r"Noise Reduction|High ISO NR|ISO N\.?R\.?|Clarity|ISO|Exposure Compensation|EV Comp\.?)\s*:\s*(.+)$",
        flags=re.IGNORECASE,
    )

    first_dr_index: int | None = None
    for idx, line in enumerate(parser.lines):
        m = known_prefix_re.match(line)
        if m:
            key, val = m.group(1).strip(), m.group(2).strip()
            kv_pairs.append((key, val))
            if first_dr_index is None and key.casefold().startswith(("dynamic range", "d-range")):
                first_dr_index = idx

    if len(kv_pairs) < 4:
        raise RecipeParseError("На странице не найдены параметры рецепта Fujifilm.")

    fields: dict[str, str] = {}
    for key, val in kv_pairs:
        k = key.casefold().strip()
        if k not in fields:
            fields[k] = val

    # Определяем базовую симуляцию: явный ключ или строка непосредственно перед Dynamic Range
    film_sim_raw = fields.get("film simulation", "")
    if not film_sim_raw and first_dr_index is not None and first_dr_index > 0:
        prev_line = parser.lines[first_dr_index - 1]
        if ":" not in prev_line and len(prev_line) <= 50:
            film_sim_raw = prev_line
    film_sim = _normalize_film_simulation(film_sim_raw) if film_sim_raw else "Classic Chrome"

    dr = _normalize_dr(fields.get("dynamic range") or fields.get("d-range") or "DR200")
    grain = _normalize_grain(fields.get("grain effect") or "Off")
    cc = _normalize_color_chrome(
        fields.get("color chrome effect")
        or fields.get("col. chr. effect")
        or fields.get("col chr effect")
        or "Off"
    )
    cc_blue = _normalize_color_chrome(
        fields.get("color chrome effect blue")
        or fields.get("color chrome fx blue")
        or fields.get("col. chr. blue")
        or fields.get("col chr blue")
        or "Off"
    )

    wb_raw = fields.get("white balance") or "Auto"
    wb_name, wb_kelvin, wb_r, wb_b = _parse_white_balance(wb_raw)

    highlights = _parse_number(fields.get("highlight") or fields.get("highlights") or "0")
    shadows = _parse_number(fields.get("shadow") or fields.get("shadows") or "0")
    color = int(_parse_number(fields.get("color") or fields.get("colour") or "0"))
    sharpness = int(_parse_number(fields.get("sharpness") or fields.get("sharpening") or "0"))
    nr = int(
        _parse_number(
            fields.get("noise reduction")
            or fields.get("high iso nr")
            or fields.get("iso n.r.")
            or fields.get("iso nr")
            or "-4",
            default=-4,
        )
    )
    clarity = int(_parse_number(fields.get("clarity") or "0"))

    iso_val = _localize_iso(fields.get("iso") or "")
    exp_comp = _localize_exposure_comp(
        fields.get("exposure compensation")
        or fields.get("ev comp.")
        or fields.get("ev comp")
        or "0"
    )

    # Уточняем сенсор по тексту страницы, если подсказка общая
    sensor = sensor_hint
    low_all = " ".join(parser.lines).casefold()
    has_iv = "x-trans iv" in low_all
    has_v = "x-trans v" in low_all
    if has_iv and has_v:
        sensor = "X-Trans IV / V"
    elif has_v and sensor == "X-Trans IV / V":
        sensor = "X-Trans V"
    elif has_iv and sensor == "X-Trans IV / V":
        sensor = "X-Trans IV"

    # Собираем полезное описание/рекомендации из абзацев статьи
    notes_paras: list[str] = []
    boilerplate_markers = (
        "similar recipes",
        "film recipes app",
        "community photos",
        "example photographs",
        "subscribe",
        "patreon",
        "buy me a coffee",
        "affiliate links",
        "nobody pays me",
        "donate to this blog",
        "one-time gift contribution",
    )
    for para in parser.paragraphs:
        low_p = para.casefold()
        if any(marker in low_p for marker in boilerplate_markers):
            continue
        if "dynamic range:" in low_p and "grain effect:" in low_p:
            continue
        if len(para) < 35:
            continue
        notes_paras.append(para)
        if len(notes_paras) >= 4:
            break

    notes_parts = list(notes_paras)
    if source_url:
        notes_parts.append(f"Источник: {source_url}")
    notes = "\n\n".join(notes_parts)

    return Recipe.from_dict(
        {
            "name": _clean_recipe_title(title),
            "film_simulation": film_sim,
            "sensor": sensor,
            "dynamic_range": dr,
            "grain_effect": grain,
            "color_chrome_effect": cc,
            "color_chrome_fx_blue": cc_blue,
            "white_balance": wb_name,
            "wb_kelvin": wb_kelvin,
            "wb_shift_red": wb_r,
            "wb_shift_blue": wb_b,
            "highlights": highlights,
            "shadows": shadows,
            "color": color,
            "sharpness": sharpness,
            "noise_reduction": nr,
            "clarity": clarity,
            "iso": iso_val,
            "exposure_compensation": exp_comp,
            "author": author.strip() or _infer_author_from_url(source_url),
            "notes": notes,
        }
    )


class WebSearchClient:
    """Клиент поиска и загрузки рецептов с Fuji X Weekly и Film.Recipes."""

    def __init__(
        self,
        timeout: float = 12.0,
        auto_translate: bool = True,
        translator: Callable[[str], str] | None = None,
    ) -> None:
        self.timeout = timeout
        self.auto_translate = auto_translate
        self.translator = translator or (lambda text: translate_to_russian(text, timeout=self.timeout))
        self._fxw_index_cache: list[WebRecipeHit] | None = None

    def _fetch_text(self, url: str) -> str:
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                return resp.read().decode("utf-8", errors="replace")
        except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, OSError) as exc:
            raise WebSearchError(f"Ошибка сети при обращении к {url}: {exc}") from exc

    def _load_fujixweekly_index(self) -> list[WebRecipeHit]:
        if self._fxw_index_cache is not None:
            return self._fxw_index_cache

        by_url: dict[str, WebRecipeHit] = {}
        for sensor_label, index_url in FUJIXWEEKLY_INDEXES:
            body = self._fetch_text(index_url)
            links = re.findall(
                r'<a[^>]+href="(https://fujixweekly\.com/20\d{2}/[^"]+)"[^>]*>(.*?)</a>',
                body,
                flags=re.IGNORECASE | re.DOTALL,
            )
            for href, raw_title in links:
                if "#comment" in href or "/comment-page-" in href:
                    continue
                title = _clean_text(re.sub(r"<[^>]+>", "", raw_title))
                if not title or title.casefold().startswith("http"):
                    continue
                if href in by_url:
                    if sensor_label not in by_url[href].sensor_hint:
                        by_url[href].sensor_hint = "X-Trans IV / V"
                else:
                    by_url[href] = WebRecipeHit(
                        title=title,
                        url=href,
                        source="Fuji X Weekly",
                        sensor_hint=sensor_label,
                    )

        self._fxw_index_cache = list(by_url.values())
        return self._fxw_index_cache

    def _search_fujixweekly(self, query: str) -> list[WebRecipeHit]:
        tokens = [tok for tok in _clean_text(query).casefold().split() if tok]
        if not tokens:
            return []
        entries = self._load_fujixweekly_index()
        matches = [
            hit for hit in entries if all(tok in hit.title.casefold() for tok in tokens)
        ]
        # Сначала более точные/короткие совпадения по имени
        matches.sort(key=lambda h: (not h.title.casefold().startswith(tokens[0]), len(h.title)))
        return matches[:15]

    def _search_film_recipes(self, query: str) -> list[WebRecipeHit]:
        encoded = urllib.parse.quote_plus(query.strip())
        url = FILM_RECIPES_SEARCH_URL.format(query=encoded)
        raw = self._fetch_text(url)
        try:
            posts = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise WebSearchError(f"Некорректный JSON от film.recipes: {exc}") from exc

        hits: list[WebRecipeHit] = []
        tokens = [tok for tok in _clean_text(query).casefold().split() if tok]
        if not isinstance(posts, list):
            return hits

        for post in posts:
            if not isinstance(post, dict):
                continue
            title_raw = (post.get("title") or {}).get("rendered", "")
            content_raw = (post.get("content") or {}).get("rendered", "")
            link = str(post.get("link") or "").strip()
            if not title_raw or not content_raw or not link:
                continue
            if "recipe-settings" not in content_raw and "Film Simulation" not in content_raw:
                continue
            title = _clean_recipe_title(title_raw)
            hits.append(
                WebRecipeHit(
                    title=title,
                    url=link,
                    source="Film.Recipes",
                    sensor_hint="X-Trans IV / V",
                    raw_html=content_raw,
                )
            )

        hits.sort(
            key=lambda h: (
                not all(tok in h.title.casefold() for tok in tokens),
                len(h.title),
            )
        )
        return hits

    def search(self, query: str) -> list[WebRecipeHit]:
        """Ищет рецепты в сети одновременно на Fuji X Weekly и Film.Recipes."""
        cleaned_query = query.strip()
        if not cleaned_query:
            return []

        results: list[WebRecipeHit] = []
        errors: list[Exception] = []

        with ThreadPoolExecutor(max_workers=2) as pool:
            fut_fxw = pool.submit(self._search_fujixweekly, cleaned_query)
            fut_fr = pool.submit(self._search_film_recipes, cleaned_query)

            for fut in (fut_fxw, fut_fr):
                try:
                    results.extend(fut.result())
                except Exception as exc:
                    errors.append(exc)

        if not results and len(errors) == 2:
            raise WebSearchError(str(errors[0]))

        # Убираем дубликаты по URL
        seen_urls: set[str] = set()
        unique: list[WebRecipeHit] = []
        for hit in results:
            if hit.url not in seen_urls:
                seen_urls.add(hit.url)
                unique.append(hit)
        return unique

    def fetch_and_parse(
        self,
        hit: WebRecipeHit,
        translate: bool | None = None,
    ) -> Recipe:
        """Загружает (при необходимости) страницу рецепта, разбирает его и переводит заметки."""
        raw_html = hit.raw_html
        if raw_html is None:
            raw_html = self._fetch_text(hit.url)
            hit.raw_html = raw_html
        recipe = parse_recipe_from_html(
            raw_html=raw_html,
            title=hit.title,
            source_url=hit.url,
            sensor_hint=hit.sensor_hint,
            author=hit.source,
        )
        should_translate = self.auto_translate if translate is None else translate
        if should_translate and recipe.notes:
            recipe.notes = self.translator(recipe.notes)
        return recipe
