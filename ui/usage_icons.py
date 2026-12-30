"""Генерация векторных (Pillow) графических символов признаков применения рецептов."""

from __future__ import annotations

import io
import math
import tkinter as tk
from typing import Any

from PIL import Image, ImageDraw

from .theme import PALETTE, _interp_token, get_active_theme, is_dark_theme

_SS = 4  # 4x суперсэмплинг для гладкого сглаживания контуров

# Цветовые пары (light_fg, dark_fg, light_bg, dark_bg) для каждого значка
_ICON_STYLES: dict[str, tuple[str, str, str, str]] = {
    # Освещение
    "sunny": ("#c27803", "#fbbf24", "#fef3c7", "#362b16"),
    "golden_hour": ("#c2410c", "#fb923c", "#ffedd5", "#382418"),
    "overcast": ("#475569", "#94a3b8", "#e2e8f0", "#262f3d"),
    "night": ("#4338ca", "#818cf8", "#e0e7ff", "#212545"),
    "indoor": ("#a16207", "#facc15", "#fef9c3", "#363016"),
    "all_light": ("#0f766e", "#2dd4bf", "#ccfbf1", "#183333"),
    # Жанры
    "street": ("#1d4ed8", "#60a5fa", "#dbeafe", "#1d2d4a"),
    "portrait": ("#be185d", "#f472b6", "#fce7f3", "#3b1f31"),
    "landscape": ("#15803d", "#4ade80", "#dcfce7", "#193324"),
    "architecture": ("#6d28d9", "#a78bfa", "#ede9fe", "#2b2142"),
    "travel": ("#0369a1", "#38bdf8", "#e0f2fe", "#183042"),
    # Цветовой характер
    "bw": ("#181d27", "#e5e7eb", "#e5e7eb", "#30343c"),
    "warm": ("#dc2626", "#f87171", "#fee2e2", "#3b2022"),
    "cool": ("#0e7490", "#22d3ee", "#cffafe", "#17333b"),
    "neutral": ("#4f46e5", "#93c5fd", "#e8f0fe", "#202b40"),
    # Темп съёмки
    "fast": ("#047857", "#34d399", "#d1fae5", "#17352b"),
    "slow": ("#b45309", "#f59e0b", "#fef3c7", "#362815"),
    # Сезонность
    "summer": ("#0284c7", "#38bdf8", "#e0f2fe", "#183042"),
    "autumn": ("#c2410c", "#fb923c", "#ffedd5", "#382418"),
    "winter": ("#2563eb", "#7dd3fc", "#dbeafe", "#1c2d42"),
}

_ICON_CACHE: dict[tuple[Any, ...], tk.PhotoImage] = {}


def _hex_rgba(hex_c: str, alpha: int = 255) -> tuple[int, int, int, int]:
    s = hex_c.strip().lstrip("#")
    if len(s) != 6:
        return (128, 128, 128, alpha)
    return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16), alpha)


def _draw_glyph(
    d: ImageDraw.ImageDraw,
    code: str,
    s: int,
    fg: tuple[int, int, int, int],
    bg: tuple[int, int, int, int],
) -> None:
    """Рисует узнаваемый векторный символ по его коду в квадрате [0..s]."""
    cx = cy = s / 2.0
    lw = max(_SS, int(round(s * 0.085)))

    if code == "sunny":
        r = s * 0.17
        d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=fg)
        for i in range(8):
            ang = math.radians(i * 45)
            r0, r1 = s * 0.24, s * 0.35
            d.line(
                (cx + math.cos(ang) * r0, cy + math.sin(ang) * r0, cx + math.cos(ang) * r1, cy + math.sin(ang) * r1),
                fill=fg,
                width=lw,
            )

    elif code == "golden_hour":
        hy = s * 0.66
        r = s * 0.19
        d.pieslice((cx - r, hy - r, cx + r, hy + r), start=180, end=360, fill=fg)
        for deg in (-155, -125, -90, -55, -25):
            ang = math.radians(deg)
            r0, r1 = s * 0.24, s * 0.34
            d.line(
                (cx + math.cos(ang) * r0, hy + math.sin(ang) * r0, cx + math.cos(ang) * r1, hy + math.sin(ang) * r1),
                fill=fg,
                width=lw,
            )
        d.line((s * 0.17, hy, s * 0.83, hy), fill=fg, width=lw)

    elif code == "overcast":
        d.ellipse((s * 0.22, s * 0.44, s * 0.50, s * 0.72), fill=fg)
        d.ellipse((s * 0.35, s * 0.30, s * 0.67, s * 0.64), fill=fg)
        d.ellipse((s * 0.53, s * 0.42, s * 0.80, s * 0.72), fill=fg)
        d.rectangle((s * 0.34, s * 0.55, s * 0.68, s * 0.72), fill=fg)

    elif code == "night":
        r = s * 0.28
        d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=fg)
        cut = s * 0.23
        d.ellipse((cx - cut + s * 0.13, cy - cut - s * 0.08, cx + cut + s * 0.13, cy + cut - s * 0.08), fill=bg)
        # Маленькая звезда рядом с месяцем
        sx, sy, sr = s * 0.72, s * 0.30, s * 0.075
        d.line((sx - sr, sy, sx + sr, sy), fill=fg, width=max(_SS, lw - 1))
        d.line((sx, sy - sr, sx, sy + sr), fill=fg, width=max(_SS, lw - 1))

    elif code == "indoor":
        # Лампочка
        r = s * 0.20
        by = s * 0.40
        d.ellipse((cx - r, by - r, cx + r, by + r), outline=fg, width=lw)
        d.line((cx - s * 0.10, s * 0.58, cx - s * 0.08, s * 0.68), fill=fg, width=lw)
        d.line((cx + s * 0.10, s * 0.58, cx + s * 0.08, s * 0.68), fill=fg, width=lw)
        d.line((cx - s * 0.11, s * 0.72, cx + s * 0.11, s * 0.72), fill=fg, width=lw)
        d.line((cx - s * 0.07, s * 0.80, cx + s * 0.07, s * 0.80), fill=fg, width=lw)

    elif code == "all_light":
        # Полукруг день/ночь в кольце
        r = s * 0.28
        d.ellipse((cx - r, cy - r, cx + r, cy + r), outline=fg, width=lw)
        d.pieslice((cx - r, cy - r, cx + r, cy + r), start=270, end=90, fill=fg)

    elif code == "street":
        # Силуэт городских домов
        d.rectangle((s * 0.19, s * 0.38, s * 0.45, s * 0.79), fill=fg)
        d.rectangle((s * 0.49, s * 0.23, s * 0.81, s * 0.79), fill=fg)
        w = s * 0.07
        for wx, wy in ((0.27, 0.46), (0.27, 0.59), (0.57, 0.33), (0.68, 0.33), (0.57, 0.47), (0.68, 0.47), (0.57, 0.61), (0.68, 0.61)):
            d.rectangle((s * wx, s * wy, s * wx + w, s * wy + w), fill=bg)

    elif code == "portrait":
        # Силуэт портрета (голова + плечи)
        hr = s * 0.14
        d.ellipse((cx - hr, s * 0.21, cx + hr, s * 0.21 + 2 * hr), fill=fg)
        d.pieslice((s * 0.21, s * 0.54, s * 0.79, s * 1.06), start=180, end=360, fill=fg)

    elif code == "landscape":
        # Горные вершины
        d.polygon([(s * 0.16, s * 0.76), (s * 0.43, s * 0.29), (s * 0.68, s * 0.76)], fill=fg)
        d.polygon([(s * 0.46, s * 0.76), (s * 0.66, s * 0.44), (s * 0.85, s * 0.76)], fill=fg)
        # Светлый акцент вершины
        d.polygon([(s * 0.43, s * 0.32), (s * 0.37, s * 0.44), (s * 0.43, s * 0.41), (s * 0.49, s * 0.44)], fill=bg)

    elif code == "architecture":
        # Классический портик (фронтон + 3 колонны + основание)
        d.polygon([(s * 0.18, s * 0.39), (cx, s * 0.20), (s * 0.82, s * 0.39)], fill=fg)
        for x_col in (0.28, 0.50, 0.72):
            d.line((s * x_col, s * 0.43, s * x_col, s * 0.71), fill=fg, width=lw)
        d.line((s * 0.18, s * 0.76, s * 0.82, s * 0.76), fill=fg, width=lw)

    elif code == "travel":
        # Компас
        r = s * 0.30
        d.ellipse((cx - r, cy - r, cx + r, cy + r), outline=fg, width=lw)
        d.polygon(
            [
                (cx + s * 0.16, cy - s * 0.16),
                (cx + s * 0.05, cy + s * 0.05),
                (cx - s * 0.16, cy + s * 0.16),
                (cx - s * 0.05, cy - s * 0.05),
            ],
            fill=fg,
        )
        dr = s * 0.045
        d.ellipse((cx - dr, cy - dr, cx + dr, cy + dr), fill=bg)

    elif code == "bw":
        # Контрастный круг Ч/Б
        r = s * 0.29
        d.ellipse((cx - r, cy - r, cx + r, cy + r), outline=fg, width=lw)
        d.pieslice((cx - r, cy - r, cx + r, cy + r), start=135, end=315, fill=fg)

    elif code == "warm":
        # Тёплое пламя / капля
        d.polygon(
            [
                (cx, s * 0.18),
                (s * 0.72, s * 0.52),
                (s * 0.67, s * 0.72),
                (cx, s * 0.82),
                (s * 0.33, s * 0.72),
                (s * 0.28, s * 0.52),
            ],
            fill=fg,
        )
        ir = s * 0.10
        d.ellipse((cx - ir, s * 0.55, cx + ir, s * 0.55 + 2 * ir), fill=bg)

    elif code == "cool":
        # Прохладный ромб-кристалл
        d.polygon([(cx, s * 0.18), (s * 0.74, cy), (cx, s * 0.82), (s * 0.26, cy)], outline=fg, width=lw)
        d.polygon([(cx, s * 0.34), (s * 0.62, cy), (cx, s * 0.66), (s * 0.38, cy)], fill=fg)

    elif code == "neutral":
        # Триада точек баланса цвета
        r = s * 0.115
        for px, py in ((cx, s * 0.32), (s * 0.33, s * 0.65), (s * 0.67, s * 0.65)):
            d.ellipse((px - r, py - r, px + r, py + r), fill=fg)

    elif code == "fast":
        # Молния (быстрая съёмка без задержек)
        d.polygon(
            [
                (s * 0.57, s * 0.16),
                (s * 0.27, s * 0.54),
                (s * 0.49, s * 0.54),
                (s * 0.42, s * 0.84),
                (s * 0.74, s * 0.45),
                (s * 0.52, s * 0.45),
            ],
            fill=fg,
        )

    elif code == "slow":
        # Песочные часы (пауза Clarity)
        d.line((s * 0.27, s * 0.20, s * 0.73, s * 0.20), fill=fg, width=lw)
        d.line((s * 0.27, s * 0.80, s * 0.73, s * 0.80), fill=fg, width=lw)
        d.polygon([(s * 0.31, s * 0.23), (s * 0.69, s * 0.23), (cx, cy)], fill=fg)
        d.polygon([(s * 0.31, s * 0.77), (s * 0.69, s * 0.77), (cx, cy)], outline=fg, width=lw)

    elif code == "summer":
        # Летняя волна + солнце
        sr = s * 0.12
        d.ellipse((s * 0.56, s * 0.20, s * 0.56 + 2 * sr, s * 0.20 + 2 * sr), fill=fg)
        d.arc((s * 0.16, s * 0.50, s * 0.54, s * 0.82), start=200, end=340, fill=fg, width=lw)
        d.arc((s * 0.46, s * 0.50, s * 0.84, s * 0.82), start=200, end=340, fill=fg, width=lw)
        d.arc((s * 0.16, s * 0.65, s * 0.54, s * 0.96), start=200, end=340, fill=fg, width=lw)
        d.arc((s * 0.46, s * 0.65, s * 0.84, s * 0.96), start=200, end=340, fill=fg, width=lw)

    elif code == "autumn":
        # Осенний лист
        d.polygon(
            [
                (s * 0.74, s * 0.24),
                (s * 0.72, s * 0.56),
                (s * 0.52, s * 0.72),
                (s * 0.30, s * 0.70),
                (s * 0.28, s * 0.48),
                (s * 0.44, s * 0.28),
            ],
            fill=fg,
        )
        d.line((s * 0.22, s * 0.78, s * 0.62, s * 0.38), fill=bg, width=max(_SS, lw - 1))
        d.line((s * 0.22, s * 0.78, s * 0.33, s * 0.67), fill=fg, width=lw)

    elif code == "winter":
        # Снежинка (6 лучей)
        for i in range(6):
            ang = math.radians(i * 60)
            r1 = s * 0.33
            x1 = cx + math.cos(ang) * r1
            y1 = cy + math.sin(ang) * r1
            d.line((cx, cy, x1, y1), fill=fg, width=lw)
            # Маленькие ответвления
            bx = cx + math.cos(ang) * (r1 * 0.62)
            by = cy + math.sin(ang) * (r1 * 0.62)
            for da in (-40, 40):
                a2 = ang + math.radians(da)
                d.line((bx, by, bx + math.cos(a2) * s * 0.10, by + math.sin(a2) * s * 0.10), fill=fg, width=max(_SS, lw - 1))


def get_usage_icon(code: str, *, master: tk.Misc, size: int = 24) -> tk.PhotoImage:
    """Возвращает кэшированный сглаженный графический значок для признака применения."""
    theme = get_active_theme()
    interp_id = _interp_token(master)
    key = (interp_id, theme, code, size)
    cached = _ICON_CACHE.get(key)
    if cached is not None:
        try:
            cached.width()
            return cached
        except (tk.TclError, RuntimeError):
            _ICON_CACHE.pop(key, None)

    # Очищаем кэш от уничтоженных Tk-интерпретаторов
    stale = [k for k in _ICON_CACHE if k[0] != interp_id]
    for k in stale:
        _ICON_CACHE.pop(k, None)

    light_fg, dark_fg, light_bg, dark_bg = _ICON_STYLES.get(
        code,
        ("#475569", "#94a3b8", "#e2e8f0", "#262f3d"),
    )
    dark = is_dark_theme()
    fg_hex = dark_fg if dark else light_fg
    bg_hex = dark_bg if dark else light_bg
    surface_hex = PALETTE["surface"]
    border_hex = PALETTE["border"]

    s = size * _SS
    img = Image.new("RGBA", (s, s), _hex_rgba(surface_hex))
    d = ImageDraw.Draw(img)
    pad = _SS // 2
    rad = int(s * 0.24)
    d.rounded_rectangle(
        (pad, pad, s - pad - 1, s - pad - 1),
        radius=rad,
        fill=_hex_rgba(bg_hex),
        outline=_hex_rgba(border_hex),
        width=max(1, _SS),
    )

    _draw_glyph(d, code, s, _hex_rgba(fg_hex), _hex_rgba(bg_hex))

    resized = img.resize((size, size), Image.Resampling.LANCZOS)
    buf = io.BytesIO()
    resized.save(buf, format="PNG")
    photo = tk.PhotoImage(data=buf.getvalue(), master=master)
    _ICON_CACHE[key] = photo
    return photo
