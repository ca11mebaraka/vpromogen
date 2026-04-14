"""Загрузка и валидация config.json в модели AppConfig."""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

from src.models import (
    AppConfig,
    CouponImageConfig,
    FontConfig,
    LayoutConfig,
    PdfStyleConfig,
    PromoCodesSourceConfig,
    QRContentConfig,
)

logger = logging.getLogger(__name__)

REQUIRED_TOP_KEYS: tuple[str, ...] = (
    "product_name",
    "brand_name",
    "subtitle",
    "extra_lines",
    "total_promo_codes",
    "total_coupons",
    "promo_codes_per_coupon",
    "promo_code_prefix",
    "promo_code_length",
    "code_alphabet",
    "coupon_prefix",
    "output_dir",
    "excel_filename",
    "pdf_filename",
    "coupons_per_pdf_file",
    "pdf_coupon_title_font_size",
    "pdf_brand_font_size",
    "add_qr",
    "qr_box_size",
    "qr_border",
    "page_margin_mm",
    "coupon_gap_mm",
    "inner_padding_mm",
    "log_level",
    "fonts",
    "qr_content",
    "layout",
    "coupon_image",
)


def _require_keys(obj: dict[str, Any], keys: tuple[str, ...], ctx: str) -> None:
    missing = [k for k in keys if k not in obj]
    if missing:
        raise ValueError(f"{ctx}: отсутствуют обязательные поля: {', '.join(missing)}")


def _parse_fonts(raw: dict[str, Any]) -> FontConfig:
    _require_keys(raw, ("regular_font_name", "bold_font_name", "regular_font_path", "bold_font_path"), "fonts")
    return FontConfig(
        regular_font_name=str(raw["regular_font_name"]),
        bold_font_name=str(raw["bold_font_name"]),
        regular_font_path=str(raw["regular_font_path"]),
        bold_font_path=str(raw["bold_font_path"]),
    )


def _parse_qr_content(raw: dict[str, Any]) -> QRContentConfig:
    _require_keys(raw, ("mode", "template"), "qr_content")
    mode = str(raw["mode"])
    if mode not in ("promo_code", "template"):
        raise ValueError("qr_content.mode должен быть 'promo_code' или 'template'.")
    return QRContentConfig(mode=mode, template=str(raw["template"]))


def _parse_layout(raw: dict[str, Any]) -> LayoutConfig:
    keys = (
        "promo_text_rotation",
        "promo_text_font_size",
        "promo_text_bottom_offset_mm",
        "promo_text_left_offset_mm",
        "qr_bottom_offset_mm",
        "qr_max_size_mm",
        "section_top_gap_mm",
    )
    _require_keys(raw, keys, "layout")
    rot = int(raw["promo_text_rotation"])
    if rot not in (0, 90):
        raise ValueError("layout.promo_text_rotation допускает только 0 или 90.")
    return LayoutConfig(
        promo_text_rotation=rot,
        promo_text_font_size=float(raw["promo_text_font_size"]),
        promo_text_bottom_offset_mm=float(raw["promo_text_bottom_offset_mm"]),
        promo_text_left_offset_mm=float(raw["promo_text_left_offset_mm"]),
        qr_bottom_offset_mm=float(raw["qr_bottom_offset_mm"]),
        qr_max_size_mm=float(raw["qr_max_size_mm"]),
        section_top_gap_mm=float(raw["section_top_gap_mm"]),
    )


def _parse_pdf_style(raw: dict[str, Any] | None) -> PdfStyleConfig:
    """Параметры внешнего вида PDF; неполный JSON дополняется значениями по умолчанию."""
    d: dict[str, Any] = dict(raw) if raw else {}
    defaults: dict[str, Any] = {
        "accent_color_hex": "#F27221",
        "red_color_hex": "#FF0000",
        "header_height_ratio": 0.30,
        "terms_height_ratio": 0.26,
        "header_logo_text": "Sj",
        "header_logo_font_size": 40.0,
        "header_logo_max_width_mm": 48.0,
        "header_product_font_size": 17.0,
        "header_subtitle_font_size": 13.0,
        "header_qr_size_mm": 52.0,
        "header_qr_accent_color": True,
        "header_logo_image_path": "",
        "header_use_coupon_image_left": False,
        "header_image_full_width": False,
        "terms_font_size": 8.0,
        "terms_leading_pt": 10.0,
        "terms_left_pad_mm": 1.5,
        "extra_lines_alignment": "left",
        "terms_markdown_bold": True,
        "tear_orange_bar_mm": 4.5,
        "tear_promo_font_size": 6.5,
        "tear_qr_box_size": 3,
        "tear_below_qr_line1": "",
        "tear_below_qr_line2": "",
        "tear_below_qr_gap_mm": 1.0,
        "tear_below_qr_font_size": 5.0,
        "tear_below_qr_leading_pt": 6.0,
    }
    for k, v in defaults.items():
        if k not in d:
            d[k] = v
    hr = float(d["header_height_ratio"])
    tr = float(d["terms_height_ratio"])
    if hr <= 0 or tr <= 0 or hr + tr >= 1.0:
        raise ValueError("pdf_style: header_height_ratio + terms_height_ratio должны быть < 1, каждый > 0.")
    align = str(d["extra_lines_alignment"]).lower().strip()
    if align not in ("left", "right", "center"):
        raise ValueError(
            "pdf_style.extra_lines_alignment: допустимо только left, right или center."
        )
    gap_below_qr = float(d["tear_below_qr_gap_mm"])
    if gap_below_qr < 0:
        raise ValueError("pdf_style.tear_below_qr_gap_mm не может быть отрицательным.")
    return PdfStyleConfig(
        accent_color_hex=str(d["accent_color_hex"]),
        red_color_hex=str(d["red_color_hex"]),
        header_height_ratio=hr,
        terms_height_ratio=tr,
        header_logo_text=str(d["header_logo_text"]),
        header_logo_font_size=float(d["header_logo_font_size"]),
        header_logo_max_width_mm=float(d["header_logo_max_width_mm"]),
        header_product_font_size=float(d["header_product_font_size"]),
        header_subtitle_font_size=float(d["header_subtitle_font_size"]),
        header_qr_size_mm=float(d["header_qr_size_mm"]),
        header_qr_accent_color=bool(d["header_qr_accent_color"]),
        header_logo_image_path=str(d["header_logo_image_path"]),
        header_use_coupon_image_left=bool(d["header_use_coupon_image_left"]),
        header_image_full_width=bool(d["header_image_full_width"]),
        terms_font_size=float(d["terms_font_size"]),
        terms_leading_pt=float(d["terms_leading_pt"]),
        terms_left_pad_mm=float(d["terms_left_pad_mm"]),
        extra_lines_alignment=align,
        terms_markdown_bold=bool(d["terms_markdown_bold"]),
        tear_orange_bar_mm=float(d["tear_orange_bar_mm"]),
        tear_promo_font_size=float(d["tear_promo_font_size"]),
        tear_qr_box_size=int(d["tear_qr_box_size"]),
        tear_below_qr_line1=str(d["tear_below_qr_line1"]),
        tear_below_qr_line2=str(d["tear_below_qr_line2"]),
        tear_below_qr_gap_mm=gap_below_qr,
        tear_below_qr_font_size=float(d["tear_below_qr_font_size"]),
        tear_below_qr_leading_pt=float(d["tear_below_qr_leading_pt"]),
    )


def _parse_coupon_image(raw: dict[str, Any]) -> CouponImageConfig:
    keys = (
        "enabled",
        "file_path",
        "missing_file_behavior",
        "max_width_mm",
        "max_height_mm",
        "top_offset_mm",
        "bottom_offset_mm",
    )
    _require_keys(raw, keys, "coupon_image")
    behavior = str(raw["missing_file_behavior"])
    if behavior not in ("error", "skip"):
        raise ValueError("coupon_image.missing_file_behavior: только 'error' или 'skip'.")
    return CouponImageConfig(
        enabled=bool(raw["enabled"]),
        file_path=str(raw["file_path"]),
        missing_file_behavior=behavior,
        max_width_mm=float(raw["max_width_mm"]),
        max_height_mm=float(raw["max_height_mm"]),
        top_offset_mm=float(raw["top_offset_mm"]),
        bottom_offset_mm=float(raw["bottom_offset_mm"]),
    )


def _parse_promo_codes_source(raw: dict[str, Any] | None) -> PromoCodesSourceConfig:
    """Источник промокодов: generate (по умолчанию) или file (внешний xlsx)."""
    if raw is None:
        return PromoCodesSourceConfig(
            mode="generate",
            file_path="",
            sheet_name="",
            column=1,
            has_header=False,
        )
    if not isinstance(raw, dict):
        raise ValueError("promo_codes_source должен быть объектом.")
    mode = str(raw.get("mode", "generate")).strip().lower()
    if mode not in ("generate", "file"):
        raise ValueError("promo_codes_source.mode должен быть 'generate' или 'file'.")
    file_path = str(raw.get("file_path", "")).strip()
    sheet_name = str(raw.get("sheet_name", ""))
    column = int(raw.get("column", 1))
    has_header = bool(raw.get("has_header", False))
    if mode == "file" and not file_path:
        raise ValueError("Для promo_codes_source.mode=file укажите непустой file_path.")
    if column < 1:
        raise ValueError("promo_codes_source.column должна быть >= 1.")
    return PromoCodesSourceConfig(
        mode=mode,
        file_path=file_path,
        sheet_name=sheet_name,
        column=column,
        has_header=has_header,
    )


def validate_and_build_config(data: dict[str, Any]) -> AppConfig:
    """Проверить словарь конфигурации и собрать AppConfig."""
    _require_keys(data, REQUIRED_TOP_KEYS, "корень")
    alphabet = str(data["code_alphabet"])
    if not alphabet:
        raise ValueError("code_alphabet не должен быть пустым.")
    plen = int(data["promo_code_length"])
    if plen <= 0:
        raise ValueError("promo_code_length должна быть > 0.")
    total_codes = int(data["total_promo_codes"])
    total_coupons = int(data["total_coupons"])
    per_coupon = int(data["promo_codes_per_coupon"])
    coupons_per_pdf = int(data["coupons_per_pdf_file"])
    if coupons_per_pdf < 0:
        raise ValueError("coupons_per_pdf_file не может быть отрицательным.")
    if total_coupons * per_coupon != total_codes:
        raise ValueError(
            "Нарушение баланса: total_coupons * promo_codes_per_coupon "
            f"({total_coupons}*{per_coupon}) должно равняться total_promo_codes ({total_codes})."
        )
    fonts = _parse_fonts(data["fonts"])
    qr_content = _parse_qr_content(data["qr_content"])
    layout = _parse_layout(data["layout"])
    coupon_image = _parse_coupon_image(data["coupon_image"])
    pdf_style = _parse_pdf_style(data.get("pdf_style"))
    promo_codes_source = _parse_promo_codes_source(data.get("promo_codes_source"))
    return AppConfig(
        product_name=str(data["product_name"]),
        brand_name=str(data["brand_name"]),
        subtitle=str(data["subtitle"]),
        extra_lines=[str(x) for x in data["extra_lines"]],
        total_promo_codes=total_codes,
        total_coupons=total_coupons,
        promo_codes_per_coupon=per_coupon,
        promo_code_prefix=str(data["promo_code_prefix"]),
        promo_code_length=plen,
        code_alphabet=alphabet,
        coupon_prefix=str(data["coupon_prefix"]),
        output_dir=str(data["output_dir"]),
        excel_filename=str(data["excel_filename"]),
        pdf_filename=str(data["pdf_filename"]),
        coupons_per_pdf_file=coupons_per_pdf,
        pdf_coupon_title_font_size=float(data["pdf_coupon_title_font_size"]),
        pdf_brand_font_size=float(data["pdf_brand_font_size"]),
        add_qr=bool(data["add_qr"]),
        qr_box_size=int(data["qr_box_size"]),
        qr_border=int(data["qr_border"]),
        page_margin_mm=float(data["page_margin_mm"]),
        coupon_gap_mm=float(data["coupon_gap_mm"]),
        inner_padding_mm=float(data["inner_padding_mm"]),
        log_level=str(data["log_level"]),
        fonts=fonts,
        qr_content=qr_content,
        layout=layout,
        coupon_image=coupon_image,
        pdf_style=pdf_style,
        promo_codes_source=promo_codes_source,
    )


def load_config(path: Path) -> AppConfig:
    """Прочитать JSON с диска и вернуть валидированный AppConfig."""
    logger.info("Загрузка конфигурации: %s", path)
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as e:
        logger.error("Не удалось прочитать файл конфигурации: %s", e)
        raise
    try:
        raw = json.loads(text)
    except json.JSONDecodeError as e:
        logger.error("Некорректный JSON: %s", e)
        raise ValueError(f"Файл конфигурации не является корректным JSON: {e}") from e
    if not isinstance(raw, dict):
        raise ValueError("Корень config.json должен быть объектом.")
    try:
        cfg = validate_and_build_config(raw)
    except Exception as e:
        logger.error("Ошибка валидации конфигурации: %s", e)
        raise
    logger.info("Конфигурация успешно проверена.")
    return cfg
