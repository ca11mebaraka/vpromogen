"""Чистая геометрия вёрстки купона (мм): тестируемые расчёты без ReportLab."""

from __future__ import annotations

from dataclasses import dataclass

from src.models import LayoutConfig
from src.utils import clamp_positive


@dataclass(frozen=True)
class PageGeometry:
    """Размеры страницы A4 портрет (мм)."""

    width_mm: float = 210.0
    height_mm: float = 297.0


@dataclass(frozen=True)
class CouponSlotOnPage:
    """Два слота купонов на странице (координаты левого нижнего угла в системе страницы, мм)."""

    margin_mm: float
    coupon_width_mm: float
    coupon_height_mm: float
    gap_mm: float
    lower_slot_bottom_mm: float
    lower_slot_left_mm: float
    upper_slot_bottom_mm: float
    upper_slot_left_mm: float


@dataclass(frozen=True)
class CouponBlockHeights:
    """Высоты верхнего, центрального и нижнего блоков внутри купона (мм)."""

    upper_mm: float
    center_mm: float
    lower_mm: float


@dataclass(frozen=True)
class SectionLayoutResult:
    """
    Геометрия одной секции нижнего блока.

    Ось Y от нижней границы секции вверх (низ = 0).
    """

    section_width_mm: float
    section_height_mm: float
    qr_size_mm: float
    qr_left_mm: float
    qr_bottom_y_mm: float
    text_anchor_x_mm: float
    text_baseline_y_mm: float
    text_rotation: int
    promo_font_size_pt: float


def compute_coupon_slots_on_page(
    page: PageGeometry,
    margin_mm: float,
    coupon_gap_mm: float,
) -> CouponSlotOnPage:
    """
    Два равных купона по вертикали: (высота - 2*margin - gap) / 2.

    Нижний слот ближе к низу страницы, верхний — над ним.
    Система координат: origin внизу слева страницы, Y вверх.
    """
    inner_h = page.height_mm - 2 * margin_mm
    ch = (inner_h - coupon_gap_mm) / 2.0
    cw = page.width_mm - 2 * margin_mm
    lower_bottom = margin_mm
    upper_bottom = margin_mm + ch + coupon_gap_mm
    return CouponSlotOnPage(
        margin_mm=margin_mm,
        coupon_width_mm=cw,
        coupon_height_mm=ch,
        gap_mm=coupon_gap_mm,
        lower_slot_bottom_mm=lower_bottom,
        lower_slot_left_mm=margin_mm,
        upper_slot_bottom_mm=upper_bottom,
        upper_slot_left_mm=margin_mm,
    )


def estimate_promo_text_vertical_extent_mm(
    promo_code: str,
    font_size_pt: float,
    rotation_deg: int,
) -> float:
    """
    Оценить «высоту» текста промокода в мм вдоль вертикали секции (занимаемая полоса снизу).

    Для rotation 0: одна строка — высота ~ font_size * 1.15 в pt -> мм.
    Для rotation 90: строка идёт вверх, вертикальный габарит ~ длина строки * средняя ширина глифа.
    """
    fs_mm = font_size_pt * (25.4 / 72.0)
    if rotation_deg == 0:
        return fs_mm * 1.2
    if rotation_deg == 90:
        char_w = fs_mm * 0.62
        return len(promo_code) * char_w + fs_mm * 0.25
    raise ValueError("rotation_deg должен быть 0 или 90.")


def compute_lower_section_layout(
    section_width_mm: float,
    section_height_mm: float,
    layout: LayoutConfig,
    promo_code: str,
) -> SectionLayoutResult:
    """
    Рассчитать размер и положение QR и текста в одной секции нижнего блока.

    Низ секции y=0. Текст у нижнего края, QR выше текста.
    Инварианты: QR и текст остаются в пределах [0, section_height_mm].
    """
    if section_width_mm <= 0 or section_height_mm <= 0:
        raise ValueError("Секция должна иметь положительные размеры.")
    rot = layout.promo_text_rotation
    font_pt = layout.promo_text_font_size
    text_extent = estimate_promo_text_vertical_extent_mm(promo_code, font_pt, rot)

    text_bottom_pad = layout.promo_text_bottom_offset_mm
    qr_bottom_y = layout.qr_bottom_offset_mm
    top_gap = layout.section_top_gap_mm

    text_top_y = text_bottom_pad + text_extent
    if text_top_y > section_height_mm + 1e-6:
        raise ValueError("Текст промокода выходит за верхнюю границу секции (слишком высокий блок текста).")

    gap_qr_text = 1.0
    if qr_bottom_y < text_top_y + gap_qr_text:
        raise ValueError("Недопустимая геометрия: нижний край QR должен быть выше текста.")

    max_qr_height = section_height_mm - top_gap - qr_bottom_y
    max_qr_by_width = section_width_mm * 0.98
    qr_size = min(layout.qr_max_size_mm, max_qr_by_width, max_qr_height)
    qr_size = clamp_positive(qr_size, 0.01)

    qr_top_y = qr_bottom_y + qr_size
    if qr_top_y > section_height_mm - top_gap + 1e-6:
        raise ValueError("QR выходит за верхнюю границу секции.")

    text_baseline_y = text_bottom_pad + (0.75 * text_extent if rot == 0 else 0.5 * text_extent)
    if text_baseline_y > section_height_mm + 1e-3:
        raise ValueError("Текст промокода выходит за нижнюю границу секции.")

    qr_left = (section_width_mm - qr_size) / 2.0

    lo = layout.promo_text_left_offset_mm
    if lo < 0:
        text_anchor_x = section_width_mm / 2.0
    else:
        text_anchor_x = min(max(lo, 0.01), section_width_mm - 0.01)

    return SectionLayoutResult(
        section_width_mm=section_width_mm,
        section_height_mm=section_height_mm,
        qr_size_mm=qr_size,
        qr_left_mm=qr_left,
        qr_bottom_y_mm=qr_bottom_y,
        text_anchor_x_mm=text_anchor_x,
        text_baseline_y_mm=text_baseline_y,
        text_rotation=rot,
        promo_font_size_pt=font_pt,
    )


def split_coupon_vertical_blocks(
    coupon_height_mm: float,
    upper_estimate_mm: float,
    lower_estimate_mm: float,
) -> CouponBlockHeights:
    """
    Разделить высоту купона на три блока: верх, центр, низ.

    Центр получает остаток после вычета оценок верхнего и нижнего.
    """
    if coupon_height_mm <= 0:
        raise ValueError("Высота купона должна быть положительной.")
    center = coupon_height_mm - upper_estimate_mm - lower_estimate_mm
    if center <= 1.0:
        raise ValueError("Недостаточно места для центрального блока.")
    return CouponBlockHeights(
        upper_mm=upper_estimate_mm,
        center_mm=center,
        lower_mm=lower_estimate_mm,
    )


def center_image_fits_safe_area(
    image_w_mm: float,
    image_h_mm: float,
    area_width_mm: float,
    area_height_mm: float,
) -> bool:
    """Проверить, что масштабированное изображение помещается в безопасную область."""
    return image_w_mm <= area_width_mm + 1e-6 and image_h_mm <= area_height_mm + 1e-6


def image_vertical_clearance(
    center_top_mm: float,
    center_bottom_mm: float,
    image_bottom_mm: float,
    image_top_mm: float,
) -> bool:
    """Проверить, что картинка не пересекает верхний и нижний блоки (по Y внутри купона)."""
    return image_bottom_mm >= center_bottom_mm - 1e-6 and image_top_mm <= center_top_mm + 1e-6


def compute_section_width(
    inner_width_mm: float,
    num_sections: int,
) -> float:
    """Ширина одной секции при равном делении."""
    if num_sections <= 0:
        raise ValueError("num_sections должен быть положительным.")
    return inner_width_mm / float(num_sections)
