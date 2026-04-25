"""Интеграционные тесты создания Excel и PDF."""

from __future__ import annotations

from pathlib import Path

import openpyxl
import pytest
from pypdf import PdfReader

from src.config_loader import validate_and_build_config
from src.excel_exporter import write_registry_excel
from main import apply_test_mode_overrides
from src.pdf_exporter import build_coupons_pdf
from src.promo_generator import generate_unique_promo_codes
from src.registry_builder import build_coupons, build_promo_code_rows, build_registry_rows

ARIAL = Path(r"C:\Windows\Fonts\arial.ttf")
ARIALBD = Path(r"C:\Windows\Fonts\arialbd.ttf")

requires_windows_fonts = pytest.mark.skipif(
    not ARIAL.is_file() or not ARIALBD.is_file(),
    reason="Нужны системные шрифты Windows (Arial)",
)


@requires_windows_fonts
def test_excel_and_pdf_created(tmp_path: Path, valid_config_dict: dict, project_root: Path) -> None:
    d = dict(valid_config_dict)
    d["output_dir"] = str(tmp_path / "out")
    d["excel_filename"] = "reg.xlsx"
    d["pdf_filename"] = "c.pdf"
    d["coupon_image"] = {
        **d["coupon_image"],
        "file_path": str(project_root / "assets" / "coupon_center_image.png"),
    }
    cfg = validate_and_build_config(d)
    codes = generate_unique_promo_codes(
        cfg.total_promo_codes,
        cfg.promo_code_prefix,
        cfg.promo_code_length,
        cfg.code_alphabet,
    )
    coupons = build_coupons(cfg, codes)
    reg_rows = build_registry_rows(coupons)
    promo_rows = build_promo_code_rows(reg_rows)
    xlsx = tmp_path / "out" / "reg.xlsx"
    pdf = tmp_path / "out" / "c.pdf"
    tmp_path.joinpath("out").mkdir(parents=True, exist_ok=True)
    write_registry_excel(xlsx, reg_rows, promo_rows)
    build_coupons_pdf(cfg, coupons, pdf)
    assert xlsx.is_file()
    assert pdf.is_file()
    assert pdf.stat().st_size > 1000
    wb = openpyxl.load_workbook(xlsx)
    assert "Реестр" in wb.sheetnames
    assert "Промокоды" in wb.sheetnames


@requires_windows_fonts
def test_pdf_one_page_in_test_mode(tmp_path: Path, valid_config_dict: dict, project_root: Path) -> None:
    d = dict(valid_config_dict)
    d["total_promo_codes"] = 5000
    d["total_coupons"] = 500
    d["promo_codes_per_coupon"] = 10
    d["output_dir"] = str(tmp_path / "out")
    d["excel_filename"] = "r.xlsx"
    d["pdf_filename"] = "p.pdf"
    d["coupon_image"] = {
        **d["coupon_image"],
        "file_path": str(project_root / "assets" / "coupon_center_image.png"),
    }
    cfg = validate_and_build_config(d)
    cfg = apply_test_mode_overrides(cfg)
    assert cfg.total_coupons == 2 and cfg.total_promo_codes == 20
    codes = generate_unique_promo_codes(
        cfg.total_promo_codes,
        cfg.promo_code_prefix,
        cfg.promo_code_length,
        cfg.code_alphabet,
    )
    coupons = build_coupons(cfg, codes)
    pdf = tmp_path / "out" / "p.pdf"
    tmp_path.joinpath("out").mkdir(parents=True, exist_ok=True)
    build_coupons_pdf(cfg, coupons, pdf)
    reader = PdfReader(str(pdf))
    assert len(reader.pages) == 1


@requires_windows_fonts
def test_pdf_created_with_barcode_mode(
    tmp_path: Path, valid_config_dict: dict, project_root: Path
) -> None:
    d = dict(valid_config_dict)
    d["output_dir"] = str(tmp_path / "out")
    d["pdf_filename"] = "barcode.pdf"
    d["code_render"] = {
        "kind": "barcode",
        "barcode_type": "code128",
        "barcode_module_width_mm": 0.35,
        "barcode_module_height_mm": 16.0,
        "barcode_quiet_zone_mm": 1.5,
        "barcode_write_text": False,
    }
    d["coupon_image"] = {
        **d["coupon_image"],
        "file_path": str(project_root / "assets" / "coupon_center_image.png"),
    }
    cfg = validate_and_build_config(d)
    codes = generate_unique_promo_codes(
        cfg.total_promo_codes,
        cfg.promo_code_prefix,
        cfg.promo_code_length,
        cfg.code_alphabet,
    )
    coupons = build_coupons(cfg, codes)
    pdf = tmp_path / "out" / "barcode.pdf"
    tmp_path.joinpath("out").mkdir(parents=True, exist_ok=True)
    build_coupons_pdf(cfg, coupons, pdf)
    assert pdf.is_file()
    assert pdf.stat().st_size > 1000
