"""Загрузка списка промокодов из внешнего Excel."""

from __future__ import annotations

import logging
from pathlib import Path

from openpyxl import load_workbook

logger = logging.getLogger(__name__)


def load_promo_codes_from_xlsx(
    path: Path,
    count: int,
    *,
    sheet_name: str,
    column: int,
    has_header: bool,
) -> list[str]:
    """
    Прочитать ровно count непустых значений из одной колонки xlsx (сверху вниз).

    column — номер колонки, 1 = A. Пустая sheet_name: первый лист книги.
    """
    if count <= 0:
        raise ValueError("count должен быть положительным.")
    if not path.is_file():
        raise FileNotFoundError(f"Файл со списком промокодов не найден: {path}")

    codes: list[str] = []
    start_row = 2 if has_header else 1

    logger.info(
        "Чтение промокодов из %s (лист=%r, колонка=%s, с строки %s)...",
        path,
        sheet_name or "(первый лист)",
        column,
        start_row,
    )

    wb = load_workbook(path, read_only=True, data_only=True)
    try:
        if sheet_name.strip():
            if sheet_name not in wb.sheetnames:
                raise ValueError(
                    f"Лист {sheet_name!r} не найден. Доступны: {wb.sheetnames!r}"
                )
            ws = wb[sheet_name]
        else:
            ws = wb.worksheets[0]

        for row in ws.iter_rows(
            min_row=start_row,
            min_col=column,
            max_col=column,
            values_only=True,
        ):
            val = row[0]
            if val is None:
                continue
            s = str(val).strip()
            if not s:
                continue
            codes.append(s)
            if len(codes) >= count:
                break
    finally:
        wb.close()

    if len(codes) < count:
        raise ValueError(
            f"В файле недостаточно промокодов: нужно {count}, удалось прочитать {len(codes)}."
        )
    logger.info("Загружено промокодов из файла: %s", len(codes))
    return codes
