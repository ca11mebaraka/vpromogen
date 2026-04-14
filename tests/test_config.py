"""Тесты загрузки и валидации конфигурации."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from src.config_loader import load_config, validate_and_build_config


def test_valid_config(valid_config_path: Path) -> None:
    cfg = load_config(valid_config_path)
    assert cfg.total_promo_codes == 20
    assert cfg.qr_content.mode == "template"


def test_broken_json(tmp_path: Path) -> None:
    p = tmp_path / "bad.json"
    p.write_text("{ not json", encoding="utf-8")
    with pytest.raises(ValueError, match="JSON"):
        load_config(p)


def test_invalid_counts(valid_config_dict: dict) -> None:
    d = dict(valid_config_dict)
    d["total_promo_codes"] = 100
    d["total_coupons"] = 2
    d["promo_codes_per_coupon"] = 10
    with pytest.raises(ValueError, match="баланс"):
        validate_and_build_config(d)


def test_invalid_qr_mode(valid_config_dict: dict) -> None:
    d = dict(valid_config_dict)
    d["qr_content"] = {"mode": "wrong", "template": "x"}
    with pytest.raises(ValueError, match="promo_code"):
        validate_and_build_config(d)


def test_invalid_rotation(valid_config_dict: dict) -> None:
    d = dict(valid_config_dict)
    d["layout"] = dict(d["layout"])
    d["layout"]["promo_text_rotation"] = 45
    with pytest.raises(ValueError, match="rotation"):
        validate_and_build_config(d)


def test_missing_required_field(valid_config_dict: dict) -> None:
    d = dict(valid_config_dict)
    del d["product_name"]
    with pytest.raises(ValueError, match="отсутствуют"):
        validate_and_build_config(d)


def test_invalid_missing_file_behavior(valid_config_dict: dict) -> None:
    d = dict(valid_config_dict)
    d["coupon_image"] = dict(d["coupon_image"])
    d["coupon_image"]["missing_file_behavior"] = "ignore"
    with pytest.raises(ValueError, match="missing_file_behavior"):
        validate_and_build_config(d)


def test_empty_alphabet(valid_config_dict: dict) -> None:
    d = dict(valid_config_dict)
    d["code_alphabet"] = ""
    with pytest.raises(ValueError, match="code_alphabet"):
        validate_and_build_config(d)


def test_zero_promo_length(valid_config_dict: dict) -> None:
    d = dict(valid_config_dict)
    d["promo_code_length"] = 0
    with pytest.raises(ValueError, match="promo_code_length"):
        validate_and_build_config(d)


def test_invalid_extra_lines_alignment(valid_config_dict: dict) -> None:
    d = dict(valid_config_dict)
    d["pdf_style"] = {
        "extra_lines_alignment": "justify",
    }
    with pytest.raises(ValueError, match="extra_lines_alignment"):
        validate_and_build_config(d)


def test_extra_lines_alignment_center(valid_config_dict: dict) -> None:
    d = dict(valid_config_dict)
    d["pdf_style"] = {"extra_lines_alignment": "center"}
    cfg = validate_and_build_config(d)
    assert cfg.pdf_style.extra_lines_alignment == "center"


def test_promo_codes_source_default_missing(valid_config_dict: dict) -> None:
    d = dict(valid_config_dict)
    del d["promo_codes_source"]
    cfg = validate_and_build_config(d)
    assert cfg.promo_codes_source.mode == "generate"


def test_promo_codes_source_invalid_mode(valid_config_dict: dict) -> None:
    d = dict(valid_config_dict)
    d["promo_codes_source"] = {"mode": "cloud", "file_path": "x.xlsx"}
    with pytest.raises(ValueError, match="generate"):
        validate_and_build_config(d)


def test_promo_codes_source_file_requires_path(valid_config_dict: dict) -> None:
    d = dict(valid_config_dict)
    d["promo_codes_source"] = {"mode": "file", "file_path": "  "}
    with pytest.raises(ValueError, match="file_path"):
        validate_and_build_config(d)


def test_negative_coupons_per_pdf_file(valid_config_dict: dict) -> None:
    d = dict(valid_config_dict)
    d["coupons_per_pdf_file"] = -1
    with pytest.raises(ValueError, match="coupons_per_pdf_file"):
        validate_and_build_config(d)


def test_negative_tear_below_qr_gap_mm(valid_config_dict: dict) -> None:
    d = dict(valid_config_dict)
    d["pdf_style"] = {"tear_below_qr_gap_mm": -0.5}
    with pytest.raises(ValueError, match="tear_below_qr_gap_mm"):
        validate_and_build_config(d)
