"""Модели данных: купон, строки реестра, вложенные настройки."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class FontConfig:
    """Пути и имена TTF для ReportLab."""

    regular_font_name: str
    bold_font_name: str
    regular_font_path: str
    bold_font_path: str


@dataclass(frozen=True)
class QRContentConfig:
    """Режим и шаблон содержимого QR."""

    mode: str
    template: str


@dataclass(frozen=True)
class CodeRenderConfig:
    """Параметры отрисовки машиночитаемого кода (QR или штрихкод)."""

    kind: str
    barcode_type: str
    barcode_module_width_mm: float
    barcode_module_height_mm: float
    barcode_quiet_zone_mm: float
    barcode_write_text: bool
    barcode_rotation_deg: int


@dataclass(frozen=True)
class HeaderContentConfig:
    """Что рисовать в правой части верхнего блока купона."""

    kind: str
    image_path: str
    image_missing_file_behavior: str


@dataclass(frozen=True)
class LayoutConfig:
    """Геометрия нижнего блока купона (мм и пункты шрифта)."""

    promo_text_rotation: int
    promo_text_font_size: float
    promo_text_bottom_offset_mm: float
    promo_text_left_offset_mm: float
    qr_bottom_offset_mm: float
    qr_max_size_mm: float
    section_top_gap_mm: float


@dataclass(frozen=True)
class CouponImageConfig:
    """Центральное изображение купона."""

    enabled: bool
    file_path: str
    missing_file_behavior: str
    max_width_mm: float
    max_height_mm: float
    top_offset_mm: float
    bottom_offset_mm: float


@dataclass(frozen=True)
class PromoCodesSourceConfig:
    """Источник списка промокодов: генерация или внешний Excel."""

    mode: str
    file_path: str
    sheet_name: str
    column: int
    has_header: bool


@dataclass(frozen=True)
class PdfStyleConfig:
    """Визуальный стиль PDF (макет «флаер / отрывной купон»)."""

    accent_color_hex: str
    red_color_hex: str
    header_height_ratio: float
    terms_height_ratio: float
    header_logo_text: str
    header_logo_font_size: float
    header_logo_max_width_mm: float
    header_product_font_size: float
    header_subtitle_font_size: float
    header_qr_size_mm: float
    header_qr_accent_color: bool
    header_logo_image_path: str
    header_use_coupon_image_left: bool
    header_image_full_width: bool
    terms_font_size: float
    terms_leading_pt: float
    terms_left_pad_mm: float
    extra_lines_alignment: str
    terms_markdown_bold: bool
    tear_orange_bar_mm: float
    tear_promo_font_size: float
    tear_qr_box_size: int
    tear_below_qr_line1: str
    tear_below_qr_line2: str
    tear_below_qr_gap_mm: float
    tear_below_qr_font_size: float
    tear_below_qr_leading_pt: float


@dataclass(frozen=True)
class AppConfig:
    """Полная конфигурация приложения после загрузки и валидации."""

    product_name: str
    brand_name: str
    subtitle: str
    extra_lines: list[str]
    total_promo_codes: int
    total_coupons: int
    promo_codes_per_coupon: int
    promo_code_prefix: str
    promo_code_length: int
    code_alphabet: str
    coupon_prefix: str
    output_dir: str
    excel_filename: str
    pdf_filename: str
    coupons_per_pdf_file: int
    pdf_coupon_title_font_size: float
    pdf_brand_font_size: float
    add_qr: bool
    qr_box_size: int
    qr_border: int
    page_margin_mm: float
    coupon_gap_mm: float
    inner_padding_mm: float
    log_level: str
    fonts: FontConfig
    qr_content: QRContentConfig
    code_render: CodeRenderConfig
    header_content: HeaderContentConfig
    layout: LayoutConfig
    coupon_image: CouponImageConfig
    pdf_style: PdfStyleConfig
    promo_codes_source: PromoCodesSourceConfig


@dataclass
class Coupon:
    """Купон с набором промокодов."""

    coupon_id: str
    coupon_number: int
    promo_codes: list[str]
    product_name: str
    brand_name: str


@dataclass
class RegistryRow:
    """Одна строка листа «Реестр» в Excel."""

    coupon_id: str
    coupon_number_display: str
    product_name: str
    brand_name: str
    promo_codes: list[str]
    assigned_doctor: str
    issue_date_to_doctor: str
    coupon_status: str
    comment: str

    def __post_init__(self) -> None:
        if len(self.promo_codes) != 10:
            raise ValueError("В реестре ожидается ровно 10 промокодов на купон.")


@dataclass
class PromoCodeRow:
    """Одна строка листа «Промокоды» (один промокод)."""

    coupon_id: str
    coupon_number_display: str
    promo_code: str
    assigned_doctor: str
    promo_status: str
    sale_or_use_date: str
    comment: str


def registry_row_from_coupon(
    coupon: Coupon,
    assigned_doctor: str = "",
    issue_date: str = "",
    status: str = "",
    comment: str = "",
) -> RegistryRow:
    """Построить строку реестра из купона с пустыми полями учёта по умолчанию."""
    num_str = str(coupon.coupon_number).zfill(4)
    return RegistryRow(
        coupon_id=coupon.coupon_id,
        coupon_number_display=num_str,
        product_name=coupon.product_name,
        brand_name=coupon.brand_name,
        promo_codes=list(coupon.promo_codes),
        assigned_doctor=assigned_doctor,
        issue_date_to_doctor=issue_date,
        coupon_status=status,
        comment=comment,
    )


def flatten_promo_rows(rows: list[RegistryRow]) -> list[PromoCodeRow]:
    """Развернуть реестр в список строк по одному промокоду."""
    out: list[PromoCodeRow] = []
    for r in rows:
        for code in r.promo_codes:
            out.append(
                PromoCodeRow(
                    coupon_id=r.coupon_id,
                    coupon_number_display=r.coupon_number_display,
                    promo_code=code,
                    assigned_doctor=r.assigned_doctor,
                    promo_status="",
                    sale_or_use_date="",
                    comment=r.comment,
                )
            )
    return out


def coupon_id_for_number(prefix: str, number: int, total_coupons: int) -> str:
    """Сформировать ID купона с учётом ширины нумерации."""
    width = max(4, len(str(total_coupons)))
    return f"{prefix}{number:0{width}d}"
