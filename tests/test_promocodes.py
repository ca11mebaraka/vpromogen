"""Тесты генерации промокодов."""

from __future__ import annotations

import pytest

from src.promo_generator import (
    generate_promo_code,
    generate_unique_promo_codes,
    validate_promo_codes,
)


def test_count_and_uniqueness() -> None:
    alphabet = "23456789ABCDEFGHJKLMNPQRSTUVWXYZ"
    codes = generate_unique_promo_codes(100, "PK", 8, alphabet)
    assert len(codes) == 100
    assert len(set(codes)) == 100


def test_prefix_and_alphabet() -> None:
    alphabet = "ABC"
    codes = generate_unique_promo_codes(20, "X", 4, alphabet)
    for c in codes:
        assert c.startswith("X")
        assert len(c) == 1 + 4
        for ch in c[1:]:
            assert ch in alphabet


def test_validate_ok() -> None:
    alphabet = "23AB"
    codes = generate_unique_promo_codes(5, "P", 3, alphabet)
    validate_promo_codes(codes, "P", alphabet, 3)


def test_validate_duplicate_raises() -> None:
    alphabet = "AB"
    with pytest.raises(ValueError, match="дубликат"):
        validate_promo_codes(["PA", "PA"], "P", alphabet, 1)


def test_validate_bad_prefix() -> None:
    alphabet = "AB"
    with pytest.raises(ValueError, match="префикс"):
        validate_promo_codes(["XB"], "P", alphabet, 1)


def test_single_generation_length() -> None:
    c = generate_promo_code("ZZ", 5, "0123456789")
    assert c.startswith("ZZ")
    assert len(c) == 2 + 5
