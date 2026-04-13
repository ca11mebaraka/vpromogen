"""Точка входа: загрузка конфигурации, генерация промокодов, Excel и PDF."""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

from src.config_loader import load_config
from src.excel_exporter import write_registry_excel
from src.models import AppConfig
from src.pdf_exporter import build_coupons_pdf
from src.pdf_volumes import chunk_coupons_by_volume, pdf_output_paths_for_volumes
from src.promo_codes_file import load_promo_codes_from_xlsx
from src.promo_generator import generate_unique_promo_codes, validate_promo_codes
from src.registry_builder import build_coupons, build_promo_code_rows, build_registry_rows
from src.utils import ensure_dir, setup_logging, write_minimal_coupon_png_if_missing

logger = logging.getLogger(__name__)


def _resolve_promo_codes_file_path(cfg: AppConfig, config_path: Path) -> Path:
    """Путь к xlsx: абсолютный как есть, относительный — от каталога config.json."""
    p = Path(cfg.promo_codes_source.file_path)
    if not p.is_absolute():
        p = (config_path.parent / p).resolve()
    return p


def apply_test_mode_overrides(cfg: AppConfig) -> AppConfig:
    """Уменьшить объёмы для быстрой проверки: 2 купона, 20 промокодов."""
    from dataclasses import replace

    return replace(
        cfg,
        total_coupons=2,
        total_promo_codes=20,
        promo_codes_per_coupon=10,
    )


def run_pipeline(config_path: Path, test_mode: bool, log_file: Path | None) -> None:
    """Полный цикл генерации."""
    setup_logging("INFO", log_file)
    cfg = load_config(config_path)
    if test_mode:
        logger.info("Режим test-mode: 2 купона, 20 промокодов.")
        cfg = apply_test_mode_overrides(cfg)

    setup_logging(cfg.log_level, log_file)

    asset_path = Path(cfg.coupon_image.file_path)
    write_minimal_coupon_png_if_missing(asset_path)

    out_dir = Path(cfg.output_dir)
    ensure_dir(out_dir)

    src = cfg.promo_codes_source
    if src.mode == "file":
        xlsx_path = _resolve_promo_codes_file_path(cfg, config_path)
        logger.info("Загрузка промокодов из внешнего файла...")
        codes = load_promo_codes_from_xlsx(
            xlsx_path,
            cfg.total_promo_codes,
            sheet_name=src.sheet_name,
            column=src.column,
            has_header=src.has_header,
        )
        validate_promo_codes(
            codes,
            cfg.promo_code_prefix,
            cfg.code_alphabet,
            cfg.promo_code_length,
        )
    else:
        logger.info("Генерация промокодов...")
        codes = generate_unique_promo_codes(
            cfg.total_promo_codes,
            cfg.promo_code_prefix,
            cfg.promo_code_length,
            cfg.code_alphabet,
        )

    logger.info("Построение реестра купонов...")
    coupons = build_coupons(cfg, codes)
    reg_rows = build_registry_rows(coupons)
    promo_rows = build_promo_code_rows(reg_rows)

    excel_path = out_dir / cfg.excel_filename
    pdf_base = out_dir / cfg.pdf_filename

    logger.info("Запись Excel...")
    write_registry_excel(excel_path, reg_rows, promo_rows)

    n_coupons = len(coupons)
    per_vol = cfg.coupons_per_pdf_file
    chunks = chunk_coupons_by_volume(coupons, per_vol)
    pdf_paths = pdf_output_paths_for_volumes(pdf_base, n_coupons, per_vol)
    n_pdf = len(pdf_paths)

    if n_coupons == 0:
        logger.warning("Нет купонов — PDF не создаётся.")
    elif n_pdf <= 1:
        logger.info(
            "Запись PDF (один файл, купонов: %s; лимит на файл: %s — без разбиения).",
            n_coupons,
            per_vol if per_vol > 0 else 0,
        )
    else:
        logger.info(
            "Запись PDF: %s файлов (всего купонов %s, не более %s на файл).",
            n_pdf,
            n_coupons,
            per_vol,
        )

    for part_idx, (chunk, pdf_path) in enumerate(zip(chunks, pdf_paths, strict=True), start=1):
        logger.info("PDF часть %s/%s → %s", part_idx, len(pdf_paths), pdf_path)
        build_coupons_pdf(cfg, chunk, pdf_path)

    pdf_done = ", ".join(str(p) for p in pdf_paths) if pdf_paths else "(нет)"
    logger.info("Готово. Excel: %s; PDF: %s", excel_path, pdf_done)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Генератор промокодов и PDF-купонов.")
    parser.add_argument(
        "--config",
        type=Path,
        default=Path("config.json"),
        help="Путь к config.json",
    )
    parser.add_argument(
        "--test-mode",
        action="store_true",
        help="Сократить до 2 купонов и 20 кодов для быстрого теста.",
    )
    parser.add_argument(
        "--log-file",
        type=Path,
        default=None,
        help="Дополнительный файл лога (помимо консоли).",
    )
    args = parser.parse_args(argv)

    try:
        run_pipeline(args.config, args.test_mode, args.log_file)
    except Exception as e:
        logging.getLogger(__name__).exception("Ошибка выполнения: %s", e)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
