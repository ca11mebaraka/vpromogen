"""Общие фикстуры: ассет изображения, базовый config."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from src.utils import write_minimal_coupon_png_if_missing


@pytest.fixture(scope="session", autouse=True)
def ensure_coupon_asset() -> None:
    """Гарантировать наличие assets/coupon_center_image.png для тестов и примера."""
    root = Path(__file__).resolve().parents[1]
    target = root / "assets" / "coupon_center_image.png"
    write_minimal_coupon_png_if_missing(target)


@pytest.fixture
def project_root() -> Path:
    return Path(__file__).resolve().parents[1]


@pytest.fixture
def valid_config_dict(project_root: Path) -> dict:
    """Словарь конфигурации с путями к системным шрифтам Windows."""
    return {
        "product_name": "ТестПрепарат",
        "brand_name": "ТестБренд",
        "subtitle": "ПОДЗАГОЛОВОК",
        "extra_lines": ["Строка 1"],
        "total_promo_codes": 20,
        "total_coupons": 2,
        "promo_codes_per_coupon": 10,
        "promo_code_prefix": "PK",
        "promo_code_length": 8,
        "code_alphabet": "23456789ABCDEFGHJKLMNPQRSTUVWXYZ",
        "coupon_prefix": "CPN",
        "output_dir": "output",
        "excel_filename": "t_registry.xlsx",
        "pdf_filename": "t_coupons.pdf",
        "coupons_per_pdf_file": 0,
        "pdf_coupon_title_font_size": 14,
        "pdf_brand_font_size": 12,
        "add_qr": True,
        "qr_box_size": 3,
        "qr_border": 1,
        "page_margin_mm": 10,
        "coupon_gap_mm": 8,
        "inner_padding_mm": 5,
        "log_level": "INFO",
        "fonts": {
            "regular_font_name": "CouponRegular",
            "bold_font_name": "CouponBold",
            "regular_font_path": r"C:\Windows\Fonts\arial.ttf",
            "bold_font_path": r"C:\Windows\Fonts\arialbd.ttf",
        },
        "qr_content": {
            "mode": "template",
            "template": "https://x.test/?c={promo_code}&id={coupon_id}",
        },
        "layout": {
            "promo_text_rotation": 0,
            "promo_text_font_size": 7,
            "promo_text_bottom_offset_mm": 3.0,
            "promo_text_left_offset_mm": -1,
            "qr_bottom_offset_mm": 11.0,
            "qr_max_size_mm": 18.0,
            "section_top_gap_mm": 3.0,
        },
        "coupon_image": {
            "enabled": True,
            "file_path": str(project_root / "assets" / "coupon_center_image.png"),
            "missing_file_behavior": "error",
            "max_width_mm": 80,
            "max_height_mm": 45,
            "top_offset_mm": 0,
            "bottom_offset_mm": 0,
        },
        "promo_codes_source": {
            "mode": "generate",
            "file_path": "",
            "sheet_name": "",
            "column": 1,
            "has_header": False,
        },
    }


@pytest.fixture
def valid_config_path(tmp_path: Path, valid_config_dict: dict, project_root: Path) -> Path:
    """Записать валидный JSON во временный файл."""
    d = dict(valid_config_dict)
    d["output_dir"] = str(tmp_path / "out")
    d["coupon_image"] = {
        **d["coupon_image"],
        "file_path": str(project_root / "assets" / "coupon_center_image.png"),
    }
    p = tmp_path / "cfg.json"
    p.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    return p
