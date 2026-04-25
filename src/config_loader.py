"""Загрузка и валидация config.json в модели AppConfig."""

from __future__ import annotations

import json
import logging
import sys
from pathlib import Path
from typing import Any

from src.models import (
    AppConfig,
    CodeRenderConfig,
    CouponImageConfig,
    FontConfig,
    HeaderContentConfig,
    LayoutConfig,
    PdfStyleConfig,
    PromoCodesSourceConfig,
    QRContentConfig,
)

logger = logging.getLogger(__name__)

BARCODE_TYPE_ALIASES: dict[str, str] = {
    "code128": "code128",
    "code-128": "code128",
    "code39": "code39",
    "code-39": "code39",
    "ean13": "ean13",
    "ean-13": "ean13",
    "ean8": "ean8",
    "ean-8": "ean8",
    "upca": "upca",
    "upc": "upca",
    "upc-a": "upca",
}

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


def _deep_merge_dicts(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    """Рекурсивно слить словари (override поверх base)."""
    out: dict[str, Any] = dict(base)
    for key, value in override.items():
        base_value = out.get(key)
        if isinstance(base_value, dict) and isinstance(value, dict):
            out[key] = _deep_merge_dicts(base_value, value)
        else:
            out[key] = value
    return out


def _normalize_platform_profile(raw: str) -> str:
    v = raw.strip().lower()
    aliases = {
        "auto": "auto",
        "windows": "windows",
        "win": "windows",
        "win32": "windows",
        "macos": "macos",
        "mac": "macos",
        "darwin": "macos",
    }
    if v not in aliases:
        raise ValueError("platform_profile должен быть auto, windows или macos.")
    return aliases[v]


def _current_platform_profile() -> str:
    if sys.platform.startswith("win"):
        return "windows"
    if sys.platform == "darwin":
        return "macos"
    return "windows"


def _apply_platform_overrides(raw: dict[str, Any]) -> tuple[dict[str, Any], str]:
    """
    Применить platform_overrides для windows/macos.

    platform_profile:
    - auto (по умолчанию): выбрать по текущей ОС
    - windows/macos: выбрать явно
    """
    selected_profile = _normalize_platform_profile(str(raw.get("platform_profile", "auto")))
    effective_profile = _current_platform_profile() if selected_profile == "auto" else selected_profile
    overrides = raw.get("platform_overrides")
    if overrides is None:
        return dict(raw), effective_profile
    if not isinstance(overrides, dict):
        raise ValueError("platform_overrides должен быть объектом.")
    profile_override = overrides.get(effective_profile)
    if profile_override is None:
        return dict(raw), effective_profile
    if not isinstance(profile_override, dict):
        raise ValueError(f"platform_overrides.{effective_profile} должен быть объектом.")
    return _deep_merge_dicts(dict(raw), profile_override), effective_profile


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


def _parse_code_render(raw: dict[str, Any] | None) -> CodeRenderConfig:
    """
    Настройки рендера кода на купоне.

    По умолчанию остаётся QR для обратной совместимости.
    """
    d: dict[str, Any] = dict(raw) if raw else {}
    defaults: dict[str, Any] = {
        "kind": "qr",
        "barcode_type": "code128",
        "barcode_module_width_mm": 0.35,
        "barcode_module_height_mm": 16.0,
        "barcode_quiet_zone_mm": 1.5,
        "barcode_write_text": False,
        "barcode_rotation_deg": 0,
    }
    for k, v in defaults.items():
        if k not in d:
            d[k] = v
    kind = str(d["kind"]).strip().lower()
    if kind not in ("qr", "barcode"):
        raise ValueError("code_render.kind должен быть 'qr' или 'barcode'.")
    barcode_type_raw = str(d["barcode_type"]).strip().lower()
    barcode_type = BARCODE_TYPE_ALIASES.get(barcode_type_raw)
    if barcode_type is None:
        supported = ", ".join(sorted(set(BARCODE_TYPE_ALIASES.values())))
        raise ValueError(f"code_render.barcode_type: поддерживаются только {supported}.")
    module_w = float(d["barcode_module_width_mm"])
    module_h = float(d["barcode_module_height_mm"])
    quiet_zone = float(d["barcode_quiet_zone_mm"])
    if module_w <= 0:
        raise ValueError("code_render.barcode_module_width_mm должна быть > 0.")
    if module_h <= 0:
        raise ValueError("code_render.barcode_module_height_mm должна быть > 0.")
    if quiet_zone < 0:
        raise ValueError("code_render.barcode_quiet_zone_mm не может быть отрицательной.")
    rot = int(d["barcode_rotation_deg"])
    if rot not in (0, 90):
        raise ValueError("code_render.barcode_rotation_deg должен быть 0 или 90.")
    return CodeRenderConfig(
        kind=kind,
        barcode_type=barcode_type,
        barcode_module_width_mm=module_w,
        barcode_module_height_mm=module_h,
        barcode_quiet_zone_mm=quiet_zone,
        barcode_write_text=bool(d["barcode_write_text"]),
        barcode_rotation_deg=rot,
    )


def _parse_header_content(
    raw: dict[str, Any] | None,
    code_render: CodeRenderConfig,
) -> HeaderContentConfig:
    """Настройки правой части шапки: QR, штрихкод, картинка или пустота."""
    d: dict[str, Any] = dict(raw) if raw else {}
    defaults: dict[str, Any] = {
        "kind": code_render.kind,
        "image_path": "",
        "image_missing_file_behavior": "skip",
    }
    for k, v in defaults.items():
        if k not in d:
            d[k] = v
    kind = str(d["kind"]).strip().lower()
    if kind not in ("qr", "barcode", "image", "empty"):
        raise ValueError("header_content.kind должен быть 'qr', 'barcode', 'image' или 'empty'.")
    behavior = str(d["image_missing_file_behavior"]).strip().lower()
    if behavior not in ("error", "skip"):
        raise ValueError("header_content.image_missing_file_behavior: только 'error' или 'skip'.")
    image_path = str(d["image_path"]).strip()
    if kind == "image" and not image_path:
        raise ValueError("Для header_content.kind=image укажите непустой image_path.")
    return HeaderContentConfig(
        kind=kind,
        image_path=image_path,
        image_missing_file_behavior=behavior,
    )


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
    code_render = _parse_code_render(data.get("code_render"))
    header_content = _parse_header_content(data.get("header_content"), code_render)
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
        code_render=code_render,
        header_content=header_content,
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
        prepared, effective_profile = _apply_platform_overrides(raw)
        logger.info("Профиль конфигурации платформы: %s", effective_profile)
        cfg = validate_and_build_config(prepared)
    except Exception as e:
        logger.error("Ошибка валидации конфигурации: %s", e)
        raise
    logger.info("Конфигурация успешно проверена.")
    return cfg
