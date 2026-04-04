"""Формирование строки содержимого QR по настройкам."""

from __future__ import annotations

from src.models import AppConfig, Coupon


def build_qr_payload(config: AppConfig, coupon: Coupon, promo_code: str) -> str:
    """
    Построить текст для QR-кода в зависимости от qr_content.mode.

    Режимы:
    - promo_code: подстановка в template (по умолчанию только {promo_code}).
    - template: подстановка всех переменных в template.

    Переменные: {promo_code}, {coupon_id}, {coupon_number}, {product_name}, {brand_name}.
    """
    mode = config.qr_content.mode
    template = config.qr_content.template
    num_str = str(coupon.coupon_number).zfill(4)
    mapping = {
        "promo_code": promo_code,
        "coupon_id": coupon.coupon_id,
        "coupon_number": num_str,
        "product_name": coupon.product_name,
        "brand_name": coupon.brand_name,
    }
    if mode == "promo_code":
        try:
            return template.format(**mapping)
        except KeyError as e:
            raise ValueError(f"В шаблоне QR неизвестный плейсхолдер: {e}") from e
    if mode == "template":
        try:
            return template.format(**mapping)
        except KeyError as e:
            raise ValueError(f"В шаблоне QR неизвестный плейсхолдер: {e}") from e
    raise ValueError(f"Неизвестный режим qr_content.mode: {mode!r}")
