"""Построение купонов и строк реестра из списка промокодов."""

from __future__ import annotations

import logging

from src.models import (
    AppConfig,
    Coupon,
    RegistryRow,
    coupon_id_for_number,
    flatten_promo_rows,
    registry_row_from_coupon,
)
from src.promo_generator import validate_promo_codes

logger = logging.getLogger(__name__)


def build_coupons(config: AppConfig, promo_codes: list[str]) -> list[Coupon]:
    """
    Разбить промокоды на купоны по promo_codes_per_coupon штук.

    Порядок сохраняется: первые N кодов — первый купон и т.д.
    """
    n = config.total_coupons
    per = config.promo_codes_per_coupon
    if len(promo_codes) != n * per:
        raise ValueError(
            f"Ожидалось {n * per} промокодов, получено {len(promo_codes)}."
        )
    validate_promo_codes(
        promo_codes,
        config.promo_code_prefix,
        config.code_alphabet,
        config.promo_code_length,
    )
    coupons: list[Coupon] = []
    idx = 0
    for num in range(1, n + 1):
        chunk = promo_codes[idx : idx + per]
        idx += per
        cid = coupon_id_for_number(config.coupon_prefix, num, n)
        coupons.append(
            Coupon(
                coupon_id=cid,
                coupon_number=num,
                promo_codes=chunk,
                product_name=config.product_name,
                brand_name=config.brand_name,
            )
        )
    logger.info("Построено купонов: %s", len(coupons))
    return coupons


def build_registry_rows(coupons: list[Coupon]) -> list[RegistryRow]:
    """Сформировать строки листа «Реестр»."""
    return [registry_row_from_coupon(c) for c in coupons]


def build_promo_code_rows(registry_rows: list[RegistryRow]) -> list[PromoCodeRow]:
    """Развернуть реестр в строки листа «Промокоды»."""
    return flatten_promo_rows(registry_rows)
