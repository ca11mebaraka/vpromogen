"""Экспорт Excel-реестра (openpyxl): два листа, оформление, freeze panes."""

from __future__ import annotations

import logging
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from src.models import PromoCodeRow, RegistryRow

logger = logging.getLogger(__name__)

HEADER_FILL = PatternFill("solid", fgColor="FF4472C4")
HEADER_FONT = Font(bold=True, color="FFFFFFFF", size=11)
THIN = Side(style="thin", color="FFAAAAAA")


def _auto_width(sheet, min_w: float = 10.0, max_w: float = 55.0) -> None:
    """Подобрать ширину колонок по содержимому (грубая оценка)."""
    for col in sheet.columns:
        letter = get_column_letter(col[0].column)
        max_len = 0
        for cell in col:
            val = cell.value
            if val is None:
                continue
            max_len = max(max_len, len(str(val)))
        w = min(max_w, max(min_w, max_len + 2))
        sheet.column_dimensions[letter].width = w


def _apply_border_table(sheet, nrows: int, ncols: int) -> None:
    border = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
    for r in range(1, nrows + 1):
        for c in range(1, ncols + 1):
            cell = sheet.cell(row=r, column=c)
            cell.border = border


def write_registry_excel(path: Path, registry_rows: list[RegistryRow], promo_rows: list[PromoCodeRow]) -> None:
    """Записать два листа: «Реестр» и «Промокоды»."""
    logger.info("Создание Excel: %s", path)
    wb = Workbook()
    ws1 = wb.active
    ws1.title = "Реестр"

    headers1 = [
        "ID купона",
        "Номер купона",
        "Препарат",
        "Сайт / бренд",
        *[f"Промокод {i}" for i in range(1, 11)],
        "Закрепленный врач",
        "Дата выдачи врачу",
        "Статус купона",
        "Комментарий",
    ]
    for col, h in enumerate(headers1, start=1):
        c = ws1.cell(row=1, column=col, value=h)
        c.fill = HEADER_FILL
        c.font = HEADER_FONT
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)

    for i, row in enumerate(registry_rows, start=2):
        vals = [
            row.coupon_id,
            row.coupon_number_display,
            row.product_name,
            row.brand_name,
            *row.promo_codes,
            row.assigned_doctor,
            row.issue_date_to_doctor,
            row.coupon_status,
            row.comment,
        ]
        for col, v in enumerate(vals, start=1):
            cell = ws1.cell(row=i, column=col, value=v)
            cell.alignment = Alignment(vertical="top", wrap_text=True)

    ws1.freeze_panes = "A2"
    _apply_border_table(ws1, len(registry_rows) + 1, len(headers1))
    _auto_width(ws1)

    ws2 = wb.create_sheet("Промокоды")
    headers2 = [
        "ID купона",
        "Номер купона",
        "Промокод",
        "Закрепленный врач",
        "Статус промокода",
        "Дата продажи / использования",
        "Комментарий",
    ]
    for col, h in enumerate(headers2, start=1):
        c = ws2.cell(row=1, column=col, value=h)
        c.fill = HEADER_FILL
        c.font = HEADER_FONT
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)

    for i, prow in enumerate(promo_rows, start=2):
        vals = [
            prow.coupon_id,
            prow.coupon_number_display,
            prow.promo_code,
            prow.assigned_doctor,
            prow.promo_status,
            prow.sale_or_use_date,
            prow.comment,
        ]
        for col, v in enumerate(vals, start=1):
            cell = ws2.cell(row=i, column=col, value=v)
            cell.alignment = Alignment(vertical="top", wrap_text=True)

    ws2.freeze_panes = "A2"
    _apply_border_table(ws2, len(promo_rows) + 1, len(headers2))
    _auto_width(ws2)

    path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(path)
    logger.info("Excel сохранён: %s", path)
