"""Загрузка центрального изображения купона и расчёт масштаба."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from PIL import Image

logger = logging.getLogger(__name__)

ImageBehavior = Literal["error", "skip"]


@dataclass(frozen=True)
class ScaledImage:
    """
    Изображение для PDF: растр без уменьшения разрешения.

    Вектор на странице задаётся при отрисовке (мм → pt); исходные пиксели сохраняются,
    чтобы не терять DPI при вписывании в рамку.
    """

    image: Image.Image
    width_px: int
    height_px: int


@dataclass(frozen=True)
class SafeImageArea:
    """Доступная прямоугольная область для картинки (мм, локальные координаты блока)."""

    x_mm: float
    y_mm: float
    width_mm: float
    height_mm: float


def image_path_exists(file_path: Path) -> bool:
    """Проверить существование файла изображения."""
    return file_path.is_file()


def load_image_file(file_path: Path) -> Image.Image:
    """Загрузить PNG/JPG/JPEG через Pillow."""
    suffix = file_path.suffix.lower()
    if suffix not in (".png", ".jpg", ".jpeg"):
        raise ValueError(f"Неподдерживаемый формат изображения: {suffix}")
    img = Image.open(file_path)
    if img.mode not in ("RGB", "RGBA"):
        img = img.convert("RGBA")
    return img


def compute_scaled_dimensions(
    width_px: int,
    height_px: int,
    max_width_mm: float,
    max_height_mm: float,
) -> tuple[float, float]:
    """
    Вычислить итоговые размеры в мм с сохранением пропорций, вписываясь в max размеры.

    Масштаб s = min(max_w/width_px, max_h/height_px); итоговые мм = px * s.
    """
    if width_px <= 0 or height_px <= 0:
        raise ValueError("Размеры изображения должны быть положительными.")
    if max_width_mm <= 0 or max_height_mm <= 0:
        raise ValueError("max_width_mm и max_height_mm должны быть положительными.")
    scale_w = max_width_mm / float(width_px)
    scale_h = max_height_mm / float(height_px)
    scale = min(scale_w, scale_h)
    out_w = width_px * scale
    out_h = height_px * scale
    return out_w, out_h


def package_image_for_pdf(image: Image.Image) -> ScaledImage:
    """Упаковать изображение без изменения пиксельного разрешения."""
    w, h = image.size
    return ScaledImage(image=image, width_px=w, height_px=h)


def compute_safe_image_placement_area(
    block_width_mm: float,
    block_height_mm: float,
    top_offset_mm: float,
    bottom_offset_mm: float,
) -> SafeImageArea:
    """
    Вычислить прямоугольник размещения картинки внутри центрального блока.

    Отступы уменьшают доступную высоту; x центрируется по ширине блока при рисовании в PDF.
    """
    inner_h = block_height_mm - top_offset_mm - bottom_offset_mm
    if inner_h <= 0:
        raise ValueError("После отступов высота центрального блока неположительна.")
    if block_width_mm <= 0:
        raise ValueError("Ширина блока должна быть положительной.")
    return SafeImageArea(
        x_mm=0.0,
        y_mm=top_offset_mm,
        width_mm=block_width_mm,
        height_mm=inner_h,
    )


def load_coupon_center_image(
    file_path: Path,
    max_width_mm: float,
    max_height_mm: float,
    missing_behavior: ImageBehavior,
) -> ScaledImage | None:
    """
    Загрузить и масштабировать центральное изображение или вернуть None при skip.

    При missing_behavior='error' и отсутствии файла — FileNotFoundError.
    """
    if not image_path_exists(file_path):
        msg = f"Файл изображения не найден: {file_path}"
        if missing_behavior == "error":
            logger.error(msg)
            raise FileNotFoundError(msg)
        logger.warning("%s — пропуск (missing_file_behavior=skip).", msg)
        return None
    logger.info("Загрузка изображения: %s", file_path)
    img = load_image_file(file_path)
    packaged = package_image_for_pdf(img)
    dw_mm, dh_mm = compute_scaled_dimensions(
        packaged.width_px, packaged.height_px, max_width_mm, max_height_mm
    )
    logger.info(
        "Исходное разрешение %sx%s px; на купоне до %.2f×%.2f мм (без даунсэмплинга).",
        packaged.width_px,
        packaged.height_px,
        dw_mm,
        dh_mm,
    )
    return packaged
