"""Тесты разбиения купонов на несколько PDF."""

from __future__ import annotations

from pathlib import Path

import pytest

from src.models import Coupon
from src.pdf_volumes import (
    chunk_coupons_by_volume,
    count_pdf_volumes,
    pdf_output_paths_for_volumes,
)


def _coupon(n: int) -> Coupon:
    return Coupon(
        coupon_id=f"C{n}",
        coupon_number=n,
        promo_codes=["P"] * 10,
        product_name="P",
        brand_name="B",
    )


def test_chunk_single_volume_when_per_zero() -> None:
    c = [_coupon(i) for i in range(1, 4)]
    out = chunk_coupons_by_volume(c, 0)
    assert len(out) == 1 and len(out[0]) == 3


def test_chunk_sizes() -> None:
    c = [_coupon(i) for i in range(1, 6)]
    out = chunk_coupons_by_volume(c, 2)
    assert [len(x) for x in out] == [2, 2, 1]


def test_paths_single_file() -> None:
    base = Path("/out/x.pdf")
    assert pdf_output_paths_for_volumes(base, 10, 0) == [base]
    assert pdf_output_paths_for_volumes(base, 5, 10) == [base]


def test_paths_multiple() -> None:
    base = Path("out/coupons.pdf")
    paths = pdf_output_paths_for_volumes(base, 5, 2)
    assert len(paths) == 3
    assert paths[0].name == "coupons_part01-of-03.pdf"
    assert paths[2].name == "coupons_part03-of-03.pdf"


def test_count_volumes() -> None:
    assert count_pdf_volumes(2000, 500) == 4
    assert count_pdf_volumes(10, 100) == 1
    assert count_pdf_volumes(0, 500) == 0


def test_empty_coupons_chunk() -> None:
    assert chunk_coupons_by_volume([], 5) == []


def test_empty_total_paths() -> None:
    assert pdf_output_paths_for_volumes(Path("a.pdf"), 0, 5) == []
