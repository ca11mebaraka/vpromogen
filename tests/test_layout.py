"""Тесты геометрии layout (без PDF)."""

from __future__ import annotations

from src.image_loader import compute_safe_image_placement_area, compute_scaled_dimensions
from src.layout import (
    PageGeometry,
    center_image_fits_safe_area,
    compute_coupon_slots_on_page,
    compute_lower_section_layout,
    estimate_promo_text_vertical_extent_mm,
    image_vertical_clearance,
    split_coupon_vertical_blocks,
)
from src.models import LayoutConfig


def _layout_cfg(rotation: int = 0, qr_max: float = 18.0) -> LayoutConfig:
    return LayoutConfig(
        promo_text_rotation=rotation,
        promo_text_font_size=7.0,
        promo_text_bottom_offset_mm=3.0,
        promo_text_left_offset_mm=-1.0,
        qr_bottom_offset_mm=11.0,
        qr_max_size_mm=qr_max,
        section_top_gap_mm=3.0,
    )


def test_promo_text_stays_in_section() -> None:
    lc = _layout_cfg(0)
    sl = compute_lower_section_layout(18.0, 35.0, lc, "PK12345678")
    assert sl.text_baseline_y_mm <= 35.0 + 1e-3
    assert sl.qr_bottom_y_mm + sl.qr_size_mm <= 35.0 + 1e-3


def test_qr_fits_section() -> None:
    lc = _layout_cfg(0)
    sl = compute_lower_section_layout(18.0, 40.0, lc, "PK12345678")
    assert sl.qr_size_mm <= 18.0 + 1e-3
    assert sl.qr_left_mm >= 0.0


def test_promo_left_offset_shifts_anchor() -> None:
    base = _layout_cfg(0)
    centered = compute_lower_section_layout(18.0, 40.0, base, "PK12345678")
    assert centered.text_anchor_x_mm == 9.0
    shifted = LayoutConfig(
        promo_text_rotation=0,
        promo_text_font_size=7.0,
        promo_text_bottom_offset_mm=3.0,
        promo_text_left_offset_mm=3.0,
        qr_bottom_offset_mm=11.0,
        qr_max_size_mm=18.0,
        section_top_gap_mm=3.0,
    )
    sl = compute_lower_section_layout(18.0, 40.0, shifted, "PK12345678")
    assert sl.text_anchor_x_mm == 3.0


def test_qr_max_size_affects_result() -> None:
    lc_small = _layout_cfg(0, qr_max=10.0)
    lc_big = _layout_cfg(0, qr_max=18.0)
    a = compute_lower_section_layout(18.0, 40.0, lc_small, "PK12345678")
    b = compute_lower_section_layout(18.0, 40.0, lc_big, "PK12345678")
    assert a.qr_size_mm < b.qr_size_mm


def test_rotation_0_and_90() -> None:
    code = "PK12345678"
    s0 = compute_lower_section_layout(20.0, 40.0, _layout_cfg(0), code)
    lc90 = LayoutConfig(
        promo_text_rotation=90,
        promo_text_font_size=7.0,
        promo_text_bottom_offset_mm=3.0,
        promo_text_left_offset_mm=-1.0,
        qr_bottom_offset_mm=24.0,
        qr_max_size_mm=18.0,
        section_top_gap_mm=3.0,
    )
    s90 = compute_lower_section_layout(20.0, 70.0, lc90, code)
    assert s0.text_rotation == 0
    assert s90.text_rotation == 90
    h0 = estimate_promo_text_vertical_extent_mm(code, 7.0, 0)
    h90 = estimate_promo_text_vertical_extent_mm(code, 7.0, 90)
    assert h90 > h0


def test_center_image_safe_area() -> None:
    inner_h = 80.0
    upper = 20.0
    lower = 15.0
    blocks = split_coupon_vertical_blocks(inner_h, upper, lower)
    area = compute_safe_image_placement_area(100.0, blocks.center_mm, 0.0, 0.0)
    dw, dh = compute_scaled_dimensions(800, 400, 80.0, blocks.center_mm)
    assert center_image_fits_safe_area(dw, dh, area.width_mm, area.height_mm)
    lower_bottom = 0.0
    lower_top = lower_bottom + blocks.lower_mm
    center_top = lower_top + blocks.center_mm
    img_bottom = lower_top + 2.0
    img_top = img_bottom + dh
    assert image_vertical_clearance(center_top, lower_top, img_bottom, img_top)


def test_page_two_slots() -> None:
    pg = PageGeometry()
    s = compute_coupon_slots_on_page(pg, 10.0, 8.0)
    assert s.lower_slot_bottom_mm == 10.0
    assert s.upper_slot_bottom_mm > s.lower_slot_bottom_mm
