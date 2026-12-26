"""Validators for the resistor-specific fields."""

from __future__ import annotations

import re

from django.core.exceptions import ValidationError

from parts.validators.part import is_number

#: Resistor values such as ``0``, ``3.3``, ``330``, ``10k``, ``1M``.
RESISTOR_VALUE_PATTERN = r"^[0-9]+(?:\.[0-9]+)?[kKM]?$"
RESISTOR_VALUE_RE = re.compile(RESISTOR_VALUE_PATTERN)

_MULTIPLIERS = {"": 1.0, "k": 1e3, "K": 1e3, "M": 1e6}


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


#: Resistor constructions catalogued by the house library: the technology
#: classes that may not stand in for one another.
CONSTRUCTIONS = (
    "THICK_FILM",
    "THIN_FILM",
    "METAL_FILM",
    "METAL_OXIDE",
    "WIREWOUND",
    "CURRENT_SENSE",
    "ANTI_SURGE",
    "HIGH_VOLTAGE",
)


def construction_validator(value: object) -> None:
    if not isinstance(value, str) or value.strip().upper() not in CONSTRUCTIONS:
        raise ValidationError(
            f"{value!r} is not a known resistor construction "
            f"(expected one of {', '.join(CONSTRUCTIONS)}).",
            code="unknown_construction",
        )


def package_validator(value: object) -> None:
    if not isinstance(value, str) or not value.strip():
        raise ValidationError("Must be a non-empty string.", code="empty")
