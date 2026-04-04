"""Тесты загрузки и масштабирования изображений."""

from __future__ import annotations

from pathlib import Path

import pytest
from PIL import Image

from src.image_loader import (
    compute_scaled_dimensions,
    load_coupon_center_image,
    load_image_file,
    package_image_for_pdf,
)


def test_png_loads(tmp_path: Path) -> None:
    p = tmp_path / "t.png"
    Image.new("RGB", (80, 60), color=(255, 0, 0)).save(p)
    img = load_image_file(p)
    assert img.size == (80, 60)


def test_jpg_loads(tmp_path: Path) -> None:
    p = tmp_path / "t.jpg"
    Image.new("RGB", (60, 80), color=(0, 255, 0)).save(p, format="JPEG")
    img = load_image_file(p)
    assert img.size == (60, 80)


def test_missing_error_behavior(tmp_path: Path) -> None:
    missing = tmp_path / "nope.png"
    with pytest.raises(FileNotFoundError):
        load_coupon_center_image(missing, 80.0, 45.0, "error")


def test_missing_skip_behavior(tmp_path: Path) -> None:
    missing = tmp_path / "nope.png"
    assert load_coupon_center_image(missing, 80.0, 45.0, "skip") is None


def test_scaling_preserves_ratio() -> None:
    w, h = compute_scaled_dimensions(100, 50, 80.0, 100.0)
    assert abs(w / h - 2.0) < 1e-6
    img = Image.new("RGB", (100, 50), color=(1, 2, 3))
    sc = package_image_for_pdf(img)
    assert sc.width_px == 100 and sc.height_px == 50
    dw, dh = compute_scaled_dimensions(sc.width_px, sc.height_px, 40.0, 40.0)
    assert abs(dw / dh - 2.0) < 1e-6
