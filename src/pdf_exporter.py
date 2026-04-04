"""Генерация PDF купонов через ReportLab (A4, 2 купона на страницу)."""

from __future__ import annotations

import io
import logging
from pathlib import Path
from typing import Callable

import qrcode
from PIL import Image as PILImage
from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

from src.image_loader import ScaledImage, compute_scaled_dimensions, load_coupon_center_image
from src.layout import (
    PageGeometry,
    compute_coupon_slots_on_page,
    compute_lower_section_layout,
    compute_section_width,
    split_coupon_vertical_blocks,
)
from src.models import AppConfig, Coupon
from src.qr_builder import build_qr_payload
from src.utils import mm_to_pt

logger = logging.getLogger(__name__)


def register_pdf_fonts(config: AppConfig) -> None:
    """Зарегистрировать TTF из конфигурации. При отсутствии файла — понятная ошибка."""
    reg = config.fonts.regular_font_path
    bold = config.fonts.bold_font_path
    for label, p in (("regular", reg), ("bold", bold)):
        path = Path(p)
        if not path.is_file():
            msg = f"Файл шрифта ({label}) не найден: {path}"
            logger.error(msg)
            raise FileNotFoundError(msg)
    existing = set(pdfmetrics.getRegisteredFontNames())
    if config.fonts.regular_font_name not in existing:
        pdfmetrics.registerFont(
            TTFont(config.fonts.regular_font_name, reg),
        )
    if config.fonts.bold_font_name not in existing:
        pdfmetrics.registerFont(
            TTFont(config.fonts.bold_font_name, bold),
        )
    logger.info(
        "Шрифты зарегистрированы: %s, %s",
        config.fonts.regular_font_name,
        config.fonts.bold_font_name,
    )


def _make_qr_image(payload: str, box_size: int, border: int) -> PILImage.Image:
    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=box_size,
        border=border,
    )
    qr.add_data(payload)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white").convert("RGB")
    return img


def _estimate_upper_block_mm(config: AppConfig) -> float:
    """Грубая оценка высоты верхнего текстового блока (мм)."""
    line_h = 4.5
    n_extra = len(config.extra_lines)
    return (
        config.pdf_coupon_title_font_size * 0.45
        + config.pdf_brand_font_size * 0.45
        + line_h
        + n_extra * line_h
        + 5.0
        + 6.0
    )


def _estimate_lower_block_mm(config: AppConfig, promo_sample: str) -> float:
    """Высота нижнего блока с секциями (мм)."""
    inner_w = 210.0 - 2 * config.page_margin_mm - 2 * config.inner_padding_mm
    sw = compute_section_width(inner_w, 10)
    layout = config.layout
    sec = compute_lower_section_layout(sw, 40.0, layout, promo_sample)
    return max(28.0, sec.qr_size_mm + layout.qr_bottom_offset_mm + layout.section_top_gap_mm + 2.0)


def draw_single_coupon(
    cnv: canvas.Canvas,
    config: AppConfig,
    coupon: Coupon,
    slot_left_mm: float,
    slot_bottom_mm: float,
    slot_width_mm: float,
    slot_height_mm: float,
    center_image: ScaledImage | None,
) -> None:
    """
    Нарисовать один купон: сверху вниз — верхний блок (текст), центр (картинка), низ (QR).

    Координаты: origin страницы — левый нижний угол, Y вверх.
    """
    pad = config.inner_padding_mm
    inner_w = slot_width_mm - 2 * pad
    inner_h = slot_height_mm - 2 * pad
    base_x = slot_left_mm + pad
    base_y = slot_bottom_mm + pad

    promo_sample = coupon.promo_codes[0] if coupon.promo_codes else config.promo_code_prefix + "X"
    upper_mm = _estimate_upper_block_mm(config)
    lower_mm = _estimate_lower_block_mm(config, promo_sample)
    blocks = split_coupon_vertical_blocks(inner_h, upper_mm, lower_mm)

    lower_bottom = base_y
    lower_top = base_y + blocks.lower_mm
    center_top = lower_top + blocks.center_mm
    inner_top = base_y + inner_h

    bold = config.fonts.bold_font_name
    reg = config.fonts.regular_font_name

    cx = base_x + inner_w / 2.0
    ty = inner_top - 4.0
    cnv.setFillColorRGB(0, 0, 0)
    cnv.setFont(bold, config.pdf_coupon_title_font_size)
    cnv.drawCentredString(mm_to_pt(cx), mm_to_pt(ty), config.product_name)
    ty -= config.pdf_coupon_title_font_size * 0.45 + 2.0
    cnv.setFont(reg, config.pdf_brand_font_size)
    cnv.drawCentredString(mm_to_pt(cx), mm_to_pt(ty), config.brand_name)
    ty -= config.pdf_brand_font_size * 0.45 + 2.0
    cnv.setFont(bold, 11)
    cnv.drawCentredString(mm_to_pt(cx), mm_to_pt(ty), config.subtitle)
    ty -= 5.0
    cnv.setFont(reg, 9)
    for line in config.extra_lines:
        cnv.drawCentredString(mm_to_pt(cx), mm_to_pt(ty), line)
        ty -= 4.5
    ty -= 2.0
    cnv.setFont(reg, 9)
    cnv.drawCentredString(mm_to_pt(cx), mm_to_pt(ty), f"ID: {coupon.coupon_id}")

    if config.coupon_image.enabled and center_image is not None:
        max_w = min(config.coupon_image.max_width_mm, inner_w)
        max_h = min(config.coupon_image.max_height_mm, blocks.center_mm)
        iw, ih = center_image.image.size
        dw_mm, dh_mm = compute_scaled_dimensions(iw, ih, max_w, max_h)
        cx_img = base_x + inner_w / 2.0
        cy_bottom = lower_top + (blocks.center_mm - dh_mm) / 2.0
        img_reader = ImageReader(center_image.image)
        cnv.drawImage(
            img_reader,
            mm_to_pt(cx_img - dw_mm / 2.0),
            mm_to_pt(cy_bottom),
            width=mm_to_pt(dw_mm),
            height=mm_to_pt(dh_mm),
            preserveAspectRatio=True,
            mask="auto",
        )

    section_w = compute_section_width(inner_w, 10)
    for idx, code in enumerate(coupon.promo_codes):
        x0 = base_x + idx * section_w
        sl = compute_lower_section_layout(section_w, blocks.lower_mm, config.layout, code)
        qr_size_pt = mm_to_pt(sl.qr_size_mm)
        qx = x0 + sl.qr_left_mm
        qr_bottom_y_abs = lower_bottom + sl.qr_bottom_y_mm
        if config.add_qr:
            payload = build_qr_payload(config, coupon, code)
            pil = _make_qr_image(payload, config.qr_box_size, config.qr_border)
            bio = io.BytesIO()
            pil.save(bio, format="PNG")
            bio.seek(0)
            cnv.drawImage(
                ImageReader(bio),
                mm_to_pt(qx),
                mm_to_pt(qr_bottom_y_abs),
                width=qr_size_pt,
                height=qr_size_pt,
                preserveAspectRatio=True,
                mask="auto",
            )
        cnv.setFont(reg, sl.promo_font_size_pt)
        tx = x0 + sl.text_anchor_x_mm
        ty_text = lower_bottom + sl.text_baseline_y_mm
        cnv.saveState()
        if sl.text_rotation == 90:
            cnv.translate(mm_to_pt(tx), mm_to_pt(ty_text))
            cnv.rotate(90)
            cnv.drawRightString(0, 0, code)
        else:
            cnv.drawCentredString(mm_to_pt(tx), mm_to_pt(ty_text), code)
        cnv.restoreState()
        if idx < 9:
            cnv.setStrokeColorRGB(0.6, 0.6, 0.6)
            cnv.setLineWidth(0.3)
            cnv.line(
                mm_to_pt(x0 + section_w),
                mm_to_pt(lower_bottom),
                mm_to_pt(x0 + section_w),
                mm_to_pt(lower_top),
            )
    cnv.setDash(3, 2)
    cnv.setStrokeColorRGB(0.4, 0.4, 0.4)
    cnv.line(
        mm_to_pt(slot_left_mm),
        mm_to_pt(slot_bottom_mm + 2),
        mm_to_pt(slot_left_mm + slot_width_mm),
        mm_to_pt(slot_bottom_mm + 2),
    )
    cnv.setDash()


def build_coupons_pdf(
    config: AppConfig,
    coupons: list[Coupon],
    output_path: Path,
    image_loader: Callable[[], ScaledImage | None] | None = None,
) -> None:
    """
    Собрать PDF со всеми купонами.

    image_loader: опционально функция без аргументов, возвращающая ScaledImage или None.
    """
    logger.info("Создание PDF: %s", output_path)
    register_pdf_fonts(config)

    def default_image() -> ScaledImage | None:
        if not config.coupon_image.enabled:
            return None
        p = Path(config.coupon_image.file_path)
        return load_coupon_center_image(
            p,
            config.coupon_image.max_width_mm,
            config.coupon_image.max_height_mm,
            config.coupon_image.missing_file_behavior,  # type: ignore[arg-type]
        )

    loader = image_loader if image_loader is not None else default_image
    center_img = loader()

    page = PageGeometry()
    slots = compute_coupon_slots_on_page(page, config.page_margin_mm, config.coupon_gap_mm)
    cnv = canvas.Canvas(str(output_path), pagesize=A4)

    pair: list[Coupon] = []
    for c in coupons:
        pair.append(c)
        if len(pair) == 2:
            draw_single_coupon(
                cnv,
                config,
                pair[0],
                slots.lower_slot_left_mm,
                slots.lower_slot_bottom_mm,
                slots.coupon_width_mm,
                slots.coupon_height_mm,
                center_img,
            )
            draw_single_coupon(
                cnv,
                config,
                pair[1],
                slots.lower_slot_left_mm,
                slots.upper_slot_bottom_mm,
                slots.coupon_width_mm,
                slots.coupon_height_mm,
                center_img,
            )
            cnv.showPage()
            pair = []
    if pair:
        draw_single_coupon(
            cnv,
            config,
            pair[0],
            slots.lower_slot_left_mm,
            slots.lower_slot_bottom_mm,
            slots.coupon_width_mm,
            slots.coupon_height_mm,
            center_img,
        )
        cnv.showPage()

    cnv.save()
    logger.info("PDF сохранён: %s", output_path)
