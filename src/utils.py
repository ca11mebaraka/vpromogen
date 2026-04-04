"""Вспомогательные функции: единицы измерения, логирование, генерация тестового PNG."""

from __future__ import annotations

import logging
import math
from pathlib import Path
from typing import Final

from PIL import Image, ImageDraw

MM_PER_INCH: Final[float] = 25.4
POINTS_PER_INCH: Final[float] = 72.0


def mm_to_pt(mm: float) -> float:
    """Перевод миллиметров в пункты ReportLab (1 дюйм = 72 pt)."""
    return mm * (POINTS_PER_INCH / MM_PER_INCH)


def pt_to_mm(pt: float) -> float:
    """Перевод пунктов в миллиметры."""
    return pt * (MM_PER_INCH / POINTS_PER_INCH)


def ensure_dir(path: Path) -> None:
    """Создать директорию, если её нет."""
    path.mkdir(parents=True, exist_ok=True)


def setup_logging(log_level: str, log_file: Path | None = None) -> None:
    """
    Настроить корневой логгер: уровень из строки, опционально файл.

    Формат: время, уровень, сообщение.
    """
    level = getattr(logging, log_level.upper(), logging.INFO)
    handlers: list[logging.Handler] = [logging.StreamHandler()]
    if log_file is not None:
        ensure_dir(log_file.parent)
        handlers.append(logging.FileHandler(log_file, encoding="utf-8"))
    logging.basicConfig(
        level=level,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
        handlers=handlers,
        force=True,
    )


def write_minimal_coupon_png_if_missing(target_path: Path) -> None:
    """
    Если файла нет, записать небольшой PNG через Pillow.

    Используется для assets/coupon_center_image.png при отсутствии файла.
    """
    ensure_dir(target_path.parent)
    if target_path.exists():
        return
    img = Image.new("RGB", (400, 240), color=(245, 248, 252))
    draw = ImageDraw.Draw(img)
    draw.rectangle([12, 12, 388, 228], outline=(40, 80, 160), width=4)
    draw.text((140, 100), "Coupon", fill=(30, 30, 30))
    img.save(target_path, format="PNG")


def clamp_positive(value: float, minimum: float = 1e-6) -> float:
    """Вернуть значение не ниже minimum."""
    return max(minimum, value)


def ceil_int(value: float) -> int:
    """Безопасное округление вверх."""
    return int(math.ceil(value))


def hex_to_rgb01(hex_color: str) -> tuple[float, float, float]:
    """#RRGGBB → компоненты 0..1 для ReportLab."""
    h = hex_color.strip()
    if h.startswith("#"):
        h = h[1:]
    if len(h) != 6:
        raise ValueError(f"Ожидается #RRGGBB, получено: {hex_color!r}")
    r = int(h[0:2], 16) / 255.0
    g = int(h[2:4], 16) / 255.0
    b = int(h[4:6], 16) / 255.0
    return r, g, b
