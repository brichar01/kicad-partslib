"""Validators for the resistor-specific fields."""

from __future__ import annotations

import re
from typing import TypeGuard

from django.core.exceptions import ValidationError

#: Resistor values such as ``0``, ``3.3``, ``330``, ``10k``, ``1M``.
RESISTOR_VALUE_PATTERN = r"^[0-9]+(?:\.[0-9]+)?[kKM]?$"
RESISTOR_VALUE_RE = re.compile(RESISTOR_VALUE_PATTERN)

_MULTIPLIERS = {"": 1.0, "k": 1e3, "K": 1e3, "M": 1e6}

NUMBER_TYPES = (int, float)


def is_number(value: object) -> TypeGuard[float | int]:
    """Narrow ``value`` to a real number (bools are not numbers here)."""
    return isinstance(value, NUMBER_TYPES) and not isinstance(value, bool)


def resistor_value_validator(value: object) -> None:
    if not isinstance(value, str) or not RESISTOR_VALUE_RE.match(value.strip()):
        raise ValidationError(
            f"{value!r} is not a resistor value (expected e.g. 0, 3.3, 330, 10k, 1M).",
            code="invalid_resistor_value",
        )


def parse_resistance(value: object) -> float:
    """Return the resistance in ohms for a resistor value string such as ``10k``."""
    resistor_value_validator(value)
    text = str(value).strip()
    suffix = text[-1] if text[-1] in _MULTIPLIERS and not text[-1].isdigit() else ""
    number = text[: -len(suffix)] if suffix else text
    return float(number) * _MULTIPLIERS[suffix]


def format_resistance(ohms: float | None) -> str:
    """Inverse of :func:`parse_resistance`; ``10000`` becomes ``"10k"``."""
    if ohms is None:
        return ""
    value = float(ohms)
    for suffix, scale in (("M", 1e6), ("k", 1e3)):
        if value >= scale:
            return f"{value / scale:.6g}{suffix}"
    return f"{value:.6g}"


def power_w_validator(value: object) -> None:
    if not is_number(value) or not 0 < value <= 100:
        raise ValidationError(
            "power_w must be greater than 0 and at most 100 W.",
            code="invalid_power",
        )


def tolerance_pc_validator(value: object) -> None:
    if not is_number(value) or not 0 < value <= 10:
        raise ValidationError(
            "tolerance_pc must be greater than 0 and at most 10 %.",
            code="invalid_tolerance",
        )


def temperature_coef_ppm_validator(value: object) -> None:
    if not is_number(value) or not value > 0:
        raise ValidationError(
            "temperature_coef_ppm must be greater than 0.",
            code="invalid_temperature_coef",
        )
