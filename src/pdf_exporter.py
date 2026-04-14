"""Генерация PDF купонов через ReportLab (A4, 2 купона на страницу, макет флаера)."""

from __future__ import annotations

import io
import logging
from pathlib import Path
from typing import Callable

import qrcode
from PIL import Image as PILImage
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas
from reportlab.platypus import Paragraph

from src.image_loader import ScaledImage, compute_scaled_dimensions, load_coupon_center_image
from src.layout import PageGeometry, compute_coupon_slots_on_page
from src.models import AppConfig, Coupon, PdfStyleConfig
from src.qr_builder import build_qr_payload
from src.utils import hex_to_rgb01, mm_to_pt

logger = logging.getLogger(__name__)


def _terms_alignment_constant(alignment: str):
    """ReportLab TA_* для pdf_style.extra_lines_alignment."""
    m = {
        "left": TA_LEFT,
        "right": TA_RIGHT,
        "center": TA_CENTER,
    }
    return m[alignment]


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


def _xml_escape(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _parse_bold_segments(line: str) -> list[tuple[str, bool]]:
    """Разбор строки с фрагментами **жирный**."""
    if "**" not in line:
        return [(line, False)]
    out: list[tuple[str, bool]] = []
    bold = False
    i = 0
    n = len(line)
    while i < n:
        if line.startswith("**", i):
            bold = not bold
            i += 2
            continue
        j = i
        while j < n and not line.startswith("**", j):
            j += 1
        if j > i:
            out.append((line[i:j], bold))
        i = j
    return out if out else [("", False)]


def _build_terms_paragraph_xml(
    lines: list[str],
    style_cfg: PdfStyleConfig,
    reg_name: str,
    bold_name: str,
    coupon_id: str,
) -> str:
    parts: list[str] = []
    for line in lines:
        if style_cfg.terms_markdown_bold:
            segs = _parse_bold_segments(line)
            row = "".join(
                f'<font name="{bold_name}">{_xml_escape(t)}</font>'
                if b
                else f'<font name="{reg_name}">{_xml_escape(t)}</font>'
                for t, b in segs
            )
        else:
            row = f'<font name="{reg_name}">{_xml_escape(line)}</font>'
        parts.append(row + "<br/>")
    parts.append(f'<font name="{reg_name}"><br/>ID купона: {_xml_escape(coupon_id)}</font>')
    return "".join(parts)


def _make_qr_image_bw(payload: str, box_size: int, border: int) -> PILImage.Image:
    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=box_size,
        border=border,
    )
    qr.add_data(payload)
    qr.make(fit=True)
    return qr.make_image(fill_color="black", back_color="white").convert("RGB")


def _make_qr_image_accent(
    payload: str,
    box_size: int,
    border: int,
    accent_hex: str,
) -> PILImage.Image:
    """QR в цвете бренда (оранжевый на белом)."""
    h = accent_hex.strip().lstrip("#")
    fill_rgb = (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))
    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=box_size,
        border=border,
    )
    qr.add_data(payload)
    qr.make(fit=True)
    return qr.make_image(fill_color=fill_rgb, back_color="white").convert("RGB")


def _resolve_header_left_image_path(config: AppConfig) -> Path | None:
    st = config.pdf_style
    if st.header_logo_image_path and Path(st.header_logo_image_path).is_file():
        return Path(st.header_logo_image_path)
    if st.header_use_coupon_image_left and config.coupon_image.enabled:
        p = Path(config.coupon_image.file_path)
        if p.is_file():
            return p
    return None


def draw_single_coupon(
    cnv: canvas.Canvas,
    config: AppConfig,
    coupon: Coupon,
    slot_left_mm: float,
    slot_bottom_mm: float,
    slot_width_mm: float,
    slot_height_mm: float,
    header_left_image: ScaledImage | None,
) -> None:
    """
    Макет: шапка 3 колонки (лого | название | крупный QR), блок условий, 10 отрывных колонок.

    Координаты: origin — левый нижний угол страницы, Y вверх.
    """
    pad = config.inner_padding_mm
    inner_w = slot_width_mm - 2 * pad
    inner_h = slot_height_mm - 2 * pad
    base_x = slot_left_mm + pad
    base_y = slot_bottom_mm + pad
    inner_top = base_y + inner_h

    st = config.pdf_style
    reg = config.fonts.regular_font_name
    bold = config.fonts.bold_font_name
    accent = hex_to_rgb01(st.accent_color_hex)

    header_h = inner_h * st.header_height_ratio
    terms_h = inner_h * st.terms_height_ratio
    tear_h = inner_h - header_h - terms_h

    header_bottom = base_y + tear_h + terms_h
    terms_bottom = base_y + tear_h

    col_left_w = inner_w * 0.22
    col_mid_w = inner_w * 0.56
    col_right_w = inner_w * 0.22
    x_left = base_x
    x_mid = base_x + col_left_w
    x_right = base_x + col_left_w + col_mid_w

    header_mid_y = (header_bottom + inner_top) / 2.0

    img_path = _resolve_header_left_image_path(config)

    if (
        st.header_image_full_width
        and header_left_image is not None
        and img_path is not None
    ):
        iw, ih = header_left_image.image.size
        dw_mm, dh_mm = compute_scaled_dimensions(
            iw, ih, max(1.0, inner_w - 1.0), max(1.0, header_h - 1.0)
        )
        lx = base_x + (inner_w - dw_mm) / 2.0
        ly = header_bottom + (header_h - dh_mm) / 2.0
        cnv.drawImage(
            ImageReader(header_left_image.image),
            mm_to_pt(lx),
            mm_to_pt(ly),
            width=mm_to_pt(dw_mm),
            height=mm_to_pt(dh_mm),
            preserveAspectRatio=True,
            mask="auto",
        )

    first_code = coupon.promo_codes[0] if coupon.promo_codes else config.promo_code_prefix + "X"
    header_payload = build_qr_payload(config, coupon, first_code)
    if config.add_qr:
        if st.header_qr_accent_color:
            pil_h = _make_qr_image_accent(
                header_payload,
                max(2, config.qr_box_size),
                config.qr_border,
                st.accent_color_hex,
            )
        else:
            pil_h = _make_qr_image_bw(
                header_payload,
                max(2, config.qr_box_size),
                config.qr_border,
            )
        bio = io.BytesIO()
        pil_h.save(bio, format="PNG")
        bio.seek(0)
        hq_mm = min(st.header_qr_size_mm, col_right_w - 2.0, header_h - 4.0)
        hq_pt = mm_to_pt(hq_mm)
        rx = x_right + (col_right_w - hq_mm) / 2.0
        ry = header_mid_y - hq_mm / 2.0
        cnv.drawImage(
            ImageReader(bio),
            mm_to_pt(rx),
            mm_to_pt(ry),
            width=hq_pt,
            height=hq_pt,
            preserveAspectRatio=True,
            mask="auto",
        )

    if not st.header_image_full_width:
        if header_left_image is not None and img_path is not None:
            iw, ih = header_left_image.image.size
            max_w = min(st.header_logo_max_width_mm, col_left_w - 2.0)
            max_h = min(header_h - 4.0, st.header_logo_max_width_mm * 1.2)
            dw_mm, dh_mm = compute_scaled_dimensions(iw, ih, max_w, max_h)
            lx = x_left + (col_left_w - dw_mm) / 2.0
            ly = header_mid_y - dh_mm / 2.0
            cnv.drawImage(
                ImageReader(header_left_image.image),
                mm_to_pt(lx),
                mm_to_pt(ly),
                width=mm_to_pt(dw_mm),
                height=mm_to_pt(dh_mm),
                preserveAspectRatio=True,
                mask="auto",
            )
        else:
            cnv.setFillColorRGB(*accent)
            cnv.setFont(bold, st.header_logo_font_size)
            tw_pt = pdfmetrics.stringWidth(st.header_logo_text, bold, st.header_logo_font_size)
            lx_pt = mm_to_pt(x_left) + (mm_to_pt(col_left_w) - tw_pt) / 2.0
            ly_pt = mm_to_pt(header_mid_y) - st.header_logo_font_size * 0.35
            cnv.drawString(lx_pt, ly_pt, st.header_logo_text)

    cnv.setFillColorRGB(*accent)
    cnv.setFont(bold, st.header_product_font_size)
    title = config.product_name
    cnv.drawCentredString(mm_to_pt(x_mid + col_mid_w / 2.0), mm_to_pt(header_mid_y + 5.0), title)
    sub = config.subtitle.strip() if config.subtitle else config.brand_name
    cnv.setFont(reg, st.header_subtitle_font_size)
    cnv.drawCentredString(mm_to_pt(x_mid + col_mid_w / 2.0), mm_to_pt(header_mid_y - 3.0), sub)

    terms_xml = _build_terms_paragraph_xml(config.extra_lines, st, reg, bold, coupon.coupon_id)
    pstyle = ParagraphStyle(
        name="terms",
        fontName=reg,
        fontSize=st.terms_font_size,
        leading=st.terms_leading_pt,
        alignment=_terms_alignment_constant(st.extra_lines_alignment),
        textColor=colors.black,
    )
    para = Paragraph(terms_xml, pstyle)
    avail_w = mm_to_pt(inner_w - 2 * st.terms_left_pad_mm)
    avail_h = mm_to_pt(max(8.0, terms_h - 2.0))
    _w, ph = para.wrap(avail_w, avail_h)
    y_para_bottom = mm_to_pt(terms_bottom + 1.0)
    para.drawOn(cnv, mm_to_pt(base_x + st.terms_left_pad_mm), y_para_bottom)

    section_w = inner_w / 10.0
    h_orange = st.tear_orange_bar_mm
    margin = 1.0
    qr_box = st.tear_qr_box_size
    gap_qr_sub_mm = st.tear_below_qr_gap_mm
    leading_sub_mm = st.tear_below_qr_leading_pt * (25.4 / 72.0)
    sub_lines: list[str] = []
    if st.tear_below_qr_line1.strip():
        sub_lines.append(st.tear_below_qr_line1.strip())
    if st.tear_below_qr_line2.strip():
        sub_lines.append(st.tear_below_qr_line2.strip())
    reserve_sub_mm = (
        gap_qr_sub_mm + len(sub_lines) * leading_sub_mm if sub_lines else 0.0
    )

    for i in range(10):
        code = coupon.promo_codes[i]
        x0 = base_x + i * section_w
        x1 = x0 + section_w
        cx = (x0 + x1) / 2.0

        qr_mm = min(
            config.layout.qr_max_size_mm,
            section_w - 2 * margin,
            tear_h - h_orange - 12.0 - reserve_sub_mm,
        )
        qr_mm = max(8.0, qr_mm)
        qr_top = terms_bottom - margin
        qr_bottom = qr_top - qr_mm

        y_orange_top = base_y + h_orange
        text_zone_bottom = (
            qr_bottom - gap_qr_sub_mm - len(sub_lines) * leading_sub_mm
            if sub_lines
            else qr_bottom
        )
        y_mid_mm = (y_orange_top + text_zone_bottom) / 2.0

        cnv.setFillColorRGB(*accent)
        cnv.rect(
            mm_to_pt(x0 + 0.2),
            mm_to_pt(base_y),
            mm_to_pt(section_w - 0.4),
            mm_to_pt(h_orange),
            stroke=0,
            fill=1,
        )

        cnv.setFillColorRGB(0, 0, 0)
        cnv.setFont(reg, st.tear_promo_font_size)
        pw_pt = pdfmetrics.stringWidth(code, reg, st.tear_promo_font_size)
        lo = config.layout.promo_text_left_offset_mm
        if lo < 0:
            promo_anchor_x = cx
        else:
            promo_anchor_x = x0 + min(max(lo, 0.0), section_w - 2 * margin)
        promo_x_pt = mm_to_pt(promo_anchor_x)
        y_c_pt = mm_to_pt(y_mid_mm)
        cnv.saveState()
        cnv.translate(promo_x_pt, y_c_pt)
        cnv.rotate(90)
        cnv.drawString(-pw_pt / 2.0, 0, code)
        cnv.restoreState()

        if config.add_qr:
            payload = build_qr_payload(config, coupon, code)
            pil = _make_qr_image_bw(payload, qr_box, config.qr_border)
            bio = io.BytesIO()
            pil.save(bio, format="PNG")
            bio.seek(0)
            qx = cx - qr_mm / 2.0
            cnv.drawImage(
                ImageReader(bio),
                mm_to_pt(qx),
                mm_to_pt(qr_bottom),
                width=mm_to_pt(qr_mm),
                height=mm_to_pt(qr_mm),
                preserveAspectRatio=True,
                mask="auto",
            )

        if sub_lines:
            cnv.setFillColorRGB(0, 0, 0)
            cnv.setFont(reg, st.tear_below_qr_font_size)
            y_line = qr_bottom - gap_qr_sub_mm
            for sub in sub_lines:
                cnv.drawCentredString(mm_to_pt(cx), mm_to_pt(y_line), sub)
                y_line -= leading_sub_mm

        cnv.saveState()
        cnv.setStrokeColorRGB(0.33, 0.33, 0.33)
        cnv.setLineWidth(0.22)
        cnv.setDash(0.7, 1.1)
        cnv.rect(
            mm_to_pt(x0),
            mm_to_pt(base_y),
            mm_to_pt(section_w),
            mm_to_pt(tear_h),
            stroke=1,
            fill=0,
        )
        cnv.restoreState()

    cnv.setStrokeColorRGB(0.35, 0.35, 0.35)
    cnv.setLineWidth(0.3)
    cnv.setDash(4, 3)
    cnv.line(
        mm_to_pt(slot_left_mm),
        mm_to_pt(slot_bottom_mm + 1.5),
        mm_to_pt(slot_left_mm + slot_width_mm),
        mm_to_pt(slot_bottom_mm + 1.5),
    )
    cnv.setDash()


def build_coupons_pdf(
    config: AppConfig,
    coupons: list[Coupon],
    output_path: Path,
    image_loader: Callable[[], ScaledImage | None] | None = None,
) -> None:
    """Собрать PDF со всеми купонами."""
    logger.info("Создание PDF: %s", output_path)
    register_pdf_fonts(config)

    page = PageGeometry()
    slots = compute_coupon_slots_on_page(page, config.page_margin_mm, config.coupon_gap_mm)
    pad = config.inner_padding_mm
    inner_w_mm = slots.coupon_width_mm - 2 * pad
    inner_h_mm = slots.coupon_height_mm - 2 * pad
    header_band_mm = inner_h_mm * config.pdf_style.header_height_ratio

    def default_image() -> ScaledImage | None:
        path = _resolve_header_left_image_path(config)
        if path is None:
            return None
        if config.pdf_style.header_image_full_width:
            max_w, max_h = inner_w_mm, header_band_mm
        else:
            max_w = config.pdf_style.header_logo_max_width_mm
            max_h = (
                config.coupon_image.max_height_mm
                if config.coupon_image.enabled
                else 35.0
            )
        return load_coupon_center_image(
            path,
            max_w,
            max_h,
            config.coupon_image.missing_file_behavior,  # type: ignore[arg-type]
        )

    loader = image_loader if image_loader is not None else default_image
    header_img = loader()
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
                header_img,
            )
            draw_single_coupon(
                cnv,
                config,
                pair[1],
                slots.lower_slot_left_mm,
                slots.upper_slot_bottom_mm,
                slots.coupon_width_mm,
                slots.coupon_height_mm,
                header_img,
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
            header_img,
        )
        cnv.showPage()

    cnv.save()
    logger.info("PDF сохранён: %s", output_path)
