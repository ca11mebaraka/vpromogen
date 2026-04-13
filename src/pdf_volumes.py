"""Разбиение списка купонов на несколько PDF по лимиту купонов в файле."""

from __future__ import annotations

from pathlib import Path

from src.models import Coupon


def chunk_coupons_by_volume(coupons: list[Coupon], coupons_per_pdf_file: int) -> list[list[Coupon]]:
    """
    Разбить купоны на группы.

    Если coupons_per_pdf_file <= 0 — одна группа (все купоны в одном PDF).
    Иначе — не более coupons_per_pdf_file купонов в группе (последняя может быть меньше).
    """
    if not coupons:
        return []
    if coupons_per_pdf_file <= 0:
        return [coupons]
    out: list[list[Coupon]] = [
        coupons[i : i + coupons_per_pdf_file] for i in range(0, len(coupons), coupons_per_pdf_file)
    ]
    return out


def pdf_output_paths_for_volumes(base_pdf_path: Path, total_coupons: int, coupons_per_pdf_file: int) -> list[Path]:
    """
    Имена выходных PDF.

    Один файл — как в конфиге (base_pdf_path). Несколько — stem_part01-of-NN.pdf.
    """
    if total_coupons <= 0:
        return []
    if coupons_per_pdf_file <= 0 or total_coupons <= coupons_per_pdf_file:
        return [base_pdf_path]
    n_volumes = (total_coupons + coupons_per_pdf_file - 1) // coupons_per_pdf_file
    stem = base_pdf_path.stem
    suf = base_pdf_path.suffix
    parent = base_pdf_path.parent
    return [parent / f"{stem}_part{i:02d}-of-{n_volumes:02d}{suf}" for i in range(1, n_volumes + 1)]


def count_pdf_volumes(total_coupons: int, coupons_per_pdf_file: int) -> int:
    """Число PDF-файлов при заданном лимите (минимум 1 при total_coupons > 0)."""
    if total_coupons <= 0:
        return 0
    if coupons_per_pdf_file <= 0 or total_coupons <= coupons_per_pdf_file:
        return 1
    return (total_coupons + coupons_per_pdf_file - 1) // coupons_per_pdf_file
