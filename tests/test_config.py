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


def test_code_render_default_qr(valid_config_dict: dict) -> None:
    d = dict(valid_config_dict)
    d.pop("code_render", None)
    cfg = validate_and_build_config(d)
    assert cfg.code_render.kind == "qr"


def test_code_render_barcode(valid_config_dict: dict) -> None:
    d = dict(valid_config_dict)
    d["code_render"] = {
        "kind": "barcode",
        "barcode_type": "code128",
        "barcode_module_width_mm": 0.3,
        "barcode_module_height_mm": 14.0,
        "barcode_quiet_zone_mm": 1.0,
        "barcode_write_text": False,
        "barcode_rotation_deg": 90,
    }
    cfg = validate_and_build_config(d)
    assert cfg.code_render.kind == "barcode"
    assert cfg.code_render.barcode_type == "code128"
    assert cfg.code_render.barcode_rotation_deg == 90


@pytest.mark.parametrize(
    ("raw_type", "normalized_type"),
    [
        ("code128", "code128"),
        ("code-39", "code39"),
        ("ean-13", "ean13"),
        ("ean8", "ean8"),
        ("upc-a", "upca"),
    ],
)
def test_code_render_supported_barcode_types(
    valid_config_dict: dict,
    raw_type: str,
    normalized_type: str,
) -> None:
    d = dict(valid_config_dict)
    d["code_render"] = {"kind": "barcode", "barcode_type": raw_type}
    cfg = validate_and_build_config(d)
    assert cfg.code_render.barcode_type == normalized_type


def test_code_render_invalid_barcode_type(valid_config_dict: dict) -> None:
    d = dict(valid_config_dict)
    d["code_render"] = {"kind": "barcode", "barcode_type": "pdf417"}
    with pytest.raises(ValueError, match="barcode_type"):
        validate_and_build_config(d)


def test_code_render_invalid_kind(valid_config_dict: dict) -> None:
    d = dict(valid_config_dict)
    d["code_render"] = {"kind": "datamatrix"}
    with pytest.raises(ValueError, match="code_render.kind"):
        validate_and_build_config(d)


def test_code_render_invalid_rotation(valid_config_dict: dict) -> None:
    d = dict(valid_config_dict)
    d["code_render"] = {"kind": "barcode", "barcode_rotation_deg": 45}
    with pytest.raises(ValueError, match="barcode_rotation_deg"):
        validate_and_build_config(d)


def test_header_content_defaults_to_code_render_kind(valid_config_dict: dict) -> None:
    d = dict(valid_config_dict)
    d["code_render"] = {"kind": "barcode"}
    d.pop("header_content", None)
    cfg = validate_and_build_config(d)
    assert cfg.header_content.kind == "barcode"


def test_header_content_image(valid_config_dict: dict) -> None:
    d = dict(valid_config_dict)
    d["header_content"] = {
        "kind": "image",
        "image_path": "assets/logo.png",
        "image_missing_file_behavior": "skip",
    }
    cfg = validate_and_build_config(d)
    assert cfg.header_content.kind == "image"
    assert cfg.header_content.image_path == "assets/logo.png"


def test_header_content_empty(valid_config_dict: dict) -> None:
    d = dict(valid_config_dict)
    d["header_content"] = {"kind": "empty"}
    cfg = validate_and_build_config(d)
    assert cfg.header_content.kind == "empty"


def test_header_content_invalid_kind(valid_config_dict: dict) -> None:
    d = dict(valid_config_dict)
    d["header_content"] = {"kind": "text"}
    with pytest.raises(ValueError, match="header_content.kind"):
        validate_and_build_config(d)


def test_header_content_image_requires_path(valid_config_dict: dict) -> None:
    d = dict(valid_config_dict)
    d["header_content"] = {"kind": "image", "image_path": ""}
    with pytest.raises(ValueError, match="image_path"):
        validate_and_build_config(d)


def test_platform_overrides_explicit_macos_profile(
    tmp_path: Path, valid_config_dict: dict
) -> None:
    d = dict(valid_config_dict)
    d["fonts"] = {
        "regular_font_name": "CouponRegular",
        "bold_font_name": "CouponBold",
        "regular_font_path": r"C:\Windows\Fonts\arial.ttf",
        "bold_font_path": r"C:\Windows\Fonts\arialbd.ttf",
    }
    d["platform_profile"] = "macos"
    d["platform_overrides"] = {
        "macos": {
            "fonts": {
                "regular_font_name": "CouponRegularMac",
                "bold_font_name": "CouponBoldMac",
                "regular_font_path": "/System/Library/Fonts/Supplemental/Arial.ttf",
                "bold_font_path": "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
            }
        }
    }
    p = tmp_path / "cfg_profile_macos.json"
    p.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    cfg = load_config(p)
    assert cfg.fonts.regular_font_name == "CouponRegularMac"
    assert cfg.fonts.bold_font_name == "CouponBoldMac"


def test_platform_overrides_auto_uses_current_os(
    tmp_path: Path, valid_config_dict: dict, monkeypatch: pytest.MonkeyPatch
) -> None:
    d = dict(valid_config_dict)
    d["platform_profile"] = "auto"
    d["platform_overrides"] = {
        "windows": {
            "fonts": {
                "regular_font_name": "WinRegular",
                "bold_font_name": "WinBold",
                "regular_font_path": r"C:\Windows\Fonts\arial.ttf",
                "bold_font_path": r"C:\Windows\Fonts\arialbd.ttf",
            }
        },
        "macos": {
            "fonts": {
                "regular_font_name": "MacRegular",
                "bold_font_name": "MacBold",
                "regular_font_path": "/System/Library/Fonts/Supplemental/Arial.ttf",
                "bold_font_path": "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
            }
        },
    }
    monkeypatch.setattr("src.config_loader.sys.platform", "darwin")
    p = tmp_path / "cfg_profile_auto.json"
    p.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    cfg = load_config(p)
    assert cfg.fonts.regular_font_name == "MacRegular"


def test_platform_profile_invalid_value(tmp_path: Path, valid_config_dict: dict) -> None:
    d = dict(valid_config_dict)
    d["platform_profile"] = "linux"
    p = tmp_path / "cfg_bad_profile.json"
    p.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    with pytest.raises(ValueError, match="platform_profile"):
        load_config(p)
