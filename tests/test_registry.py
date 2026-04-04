"""Тесты построения реестра купонов."""

from __future__ import annotations

import pytest

from src.config_loader import validate_and_build_config
from src.promo_generator import generate_unique_promo_codes
from src.registry_builder import build_coupons


@pytest.fixture
def small_config(valid_config_dict: dict):
    d = dict(valid_config_dict)
    return validate_and_build_config(d)


def test_coupon_count_and_codes_per_coupon(small_config) -> None:
    codes = generate_unique_promo_codes(
        small_config.total_promo_codes,
        small_config.promo_code_prefix,
        small_config.promo_code_length,
        small_config.code_alphabet,
    )
    coupons = build_coupons(small_config, codes)
    assert len(coupons) == small_config.total_coupons
    for c in coupons:
        assert len(c.promo_codes) == small_config.promo_codes_per_coupon


def test_no_duplicates_across_coupons(small_config) -> None:
    codes = generate_unique_promo_codes(
        small_config.total_promo_codes,
        small_config.promo_code_prefix,
        small_config.promo_code_length,
        small_config.code_alphabet,
    )
    coupons = build_coupons(small_config, codes)
    flat = [p for c in coupons for p in c.promo_codes]
    assert len(flat) == len(set(flat))


def test_full_distribution(small_config) -> None:
    codes = generate_unique_promo_codes(
        small_config.total_promo_codes,
        small_config.promo_code_prefix,
        small_config.promo_code_length,
        small_config.code_alphabet,
    )
    coupons = build_coupons(small_config, codes)
    merged = []
    for c in coupons:
        merged.extend(c.promo_codes)
    assert merged == codes
