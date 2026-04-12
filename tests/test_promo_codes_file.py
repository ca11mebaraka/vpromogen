"""Тесты загрузки промокодов из внешнего Excel."""

from __future__ import annotations

from pathlib import Path

import pytest
from openpyxl import Workbook

from src.promo_codes_file import load_promo_codes_from_xlsx
from src.promo_generator import validate_promo_codes


def _write_codes_xlsx(
    path: Path,
    codes: list[str],
    *,
    sheet_title: str = "Codes",
    header: bool = False,
) -> None:
    wb = Workbook()
    ws = wb.active
    ws.title = sheet_title
    row = 1
    if header:
        ws.cell(row=row, column=1, value="code")
        row += 1
    for c in codes:
        ws.cell(row=row, column=1, value=c)
        row += 1
    wb.save(path)
    wb.close()


def test_load_basic(tmp_path: Path) -> None:
    p = tmp_path / "codes.xlsx"
    _write_codes_xlsx(p, [f"PK{i:08d}" for i in range(30)])
    out = load_promo_codes_from_xlsx(
        p, 5, sheet_name="", column=1, has_header=False
    )
    assert len(out) == 5
    assert out[0] == "PK00000000"
    validate_promo_codes(out, "PK", "0123456789", 8)


def test_load_named_sheet(tmp_path: Path) -> None:
    p = tmp_path / "codes.xlsx"
    _write_codes_xlsx(p, ["AAA1", "AAA2"], sheet_title="MySheet")
    out = load_promo_codes_from_xlsx(
        p, 2, sheet_name="MySheet", column=1, has_header=False
    )
    assert out == ["AAA1", "AAA2"]


def test_load_with_header(tmp_path: Path) -> None:
    p = tmp_path / "codes.xlsx"
    _write_codes_xlsx(p, ["X1", "X2", "X3"], header=True)
    out = load_promo_codes_from_xlsx(
        p, 2, sheet_name="", column=1, has_header=True
    )
    assert out == ["X1", "X2"]


def test_not_enough_rows_raises(tmp_path: Path) -> None:
    p = tmp_path / "codes.xlsx"
    _write_codes_xlsx(p, ["A", "B"])
    with pytest.raises(ValueError, match="недостаточно"):
        load_promo_codes_from_xlsx(p, 10, sheet_name="", column=1, has_header=False)


def test_missing_file_raises(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        load_promo_codes_from_xlsx(
            tmp_path / "nope.xlsx", 1, sheet_name="", column=1, has_header=False
        )


def test_unknown_sheet_raises(tmp_path: Path) -> None:
    p = tmp_path / "codes.xlsx"
    _write_codes_xlsx(p, ["A"])
    with pytest.raises(ValueError, match="не найден"):
        load_promo_codes_from_xlsx(
            p, 1, sheet_name="Missing", column=1, has_header=False
        )
