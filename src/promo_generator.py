"""Генерация уникальных промокодов через secrets."""

from __future__ import annotations

import logging
import secrets
from typing import Iterable

logger = logging.getLogger(__name__)


def generate_promo_code(prefix: str, random_part_length: int, alphabet: str) -> str:
    """
    Сгенерировать один промокод: prefix + случайная часть заданной длины.

    Символы случайной части выбираются из alphabet с помощью secrets.choice.
    """
    if random_part_length <= 0:
        raise ValueError("random_part_length должна быть положительной.")
    if not alphabet:
        raise ValueError("alphabet не должен быть пустым.")
    part = "".join(secrets.choice(alphabet) for _ in range(random_part_length))
    return f"{prefix}{part}"


def generate_unique_promo_codes(
    count: int,
    prefix: str,
    random_part_length: int,
    alphabet: str,
    max_attempts_factor: int = 50,
) -> list[str]:
    """
    Сгенерировать count уникальных промокодов.

    При коллизии повторяет попытку до count * max_attempts_factor раз.
    """
    if count <= 0:
        raise ValueError("count должен быть положительным.")
    seen: set[str] = set()
    result: list[str] = []
    max_attempts = count * max_attempts_factor
    attempts = 0
    while len(result) < count:
        attempts += 1
        if attempts > max_attempts:
            raise RuntimeError(
                f"Не удалось собрать {count} уникальных кодов за {max_attempts} попыток."
            )
        code = generate_promo_code(prefix, random_part_length, alphabet)
        if code not in seen:
            seen.add(code)
            result.append(code)
    logger.info("Сгенерировано уникальных промокодов: %s", len(result))
    return result


def validate_promo_codes(
    codes: Iterable[str],
    prefix: str,
    alphabet: str,
    random_part_length: int,
) -> None:
    """
    Проверить, что все коды уникальны, начинаются с prefix,
    случайная часть нужной длины и только из alphabet.
    """
    codes_list = list(codes)
    if len(set(codes_list)) != len(codes_list):
        raise ValueError("Обнаружены дубликаты промокодов.")
    for code in codes_list:
        if not code.startswith(prefix):
            raise ValueError(f"Код не начинается с префикса {prefix!r}: {code!r}")
        rest = code[len(prefix) :]
        if len(rest) != random_part_length:
            raise ValueError(
                f"Неверная длина случайной части у {code!r}: ожидалось {random_part_length}, получено {len(rest)}."
            )
        for ch in rest:
            if ch not in alphabet:
                raise ValueError(f"Символ {ch!r} в коде {code!r} не входит в алфавит.")
