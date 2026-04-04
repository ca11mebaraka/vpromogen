"""Тесты build_qr_payload."""

from __future__ import annotations

from src.config_loader import validate_and_build_config
from src.models import Coupon
from src.qr_builder import build_qr_payload


def _coupon() -> Coupon:
    return Coupon(
        coupon_id="CPN0001",
        coupon_number=1,
        promo_codes=["PKAAAAAAAA"] * 10,
        product_name="Продукт",
        brand_name="Бренд",
    )


def test_promo_code_mode(valid_config_dict: dict) -> None:
    d = dict(valid_config_dict)
    d["qr_content"] = {"mode": "promo_code", "template": "CODE={promo_code}"}
    cfg = validate_and_build_config(d)
    out = build_qr_payload(cfg, _coupon(), "PK12345678")
    assert out == "CODE=PK12345678"


def test_template_mode_substitution(valid_config_dict: dict) -> None:
    d = dict(valid_config_dict)
    d["qr_content"] = {
        "mode": "template",
        "template": "u={promo_code}&n={coupon_number}&p={product_name}&b={brand_name}&id={coupon_id}",
    }
    cfg = validate_and_build_config(d)
    out = build_qr_payload(cfg, _coupon(), "PKZZZZZZZZ")
    assert "PKZZZZZZZZ" in out
    assert "0001" in out
    assert "Продукт" in out
    assert "Бренд" in out
    assert "CPN0001" in out
