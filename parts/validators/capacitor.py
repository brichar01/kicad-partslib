"""Validators and value helpers for the capacitor-specific fields."""

from __future__ import annotations

import re

from django.core.exceptions import ValidationError

from parts.validators.part import is_number

#: Capacitor values such as ``100p``, ``4.7n``, ``100n``, ``1u`` or ``0.1uF``.
CAPACITANCE_VALUE_PATTERN = r"^[0-9]+(?:\.[0-9]+)?[pnuµm]?F?$"
CAPACITANCE_VALUE_RE = re.compile(CAPACITANCE_VALUE_PATTERN)

_MULTIPLIERS = {
    "p": 1e-12,
    "n": 1e-9,
    "u": 1e-6,
    "µ": 1e-6,
    "m": 1e-3,
    "": 1.0,
}

#: Engineering suffixes used when formatting a capacitance, largest first.
_FORMAT_SUFFIXES = (("m", 1e-3), ("u", 1e-6), ("n", 1e-9), ("p", 1e-12))

#: Dielectrics catalogued by the house library: the ceramic classes, then the
#: capacitor types the house rules name alongside them.
DIELECTRICS = (
    "C0G",
    "NP0",
    "X5R",
    "X7R",
    "X8R",
    "Y5V",
    "Z5U",
    "ELECTROLYTIC",
    "TANTALUM",
)


def capacitance_value_validator(value: object) -> None:
    if not isinstance(value, str) or not CAPACITANCE_VALUE_RE.match(value.strip()):
        raise ValidationError(
            f"{value!r} is not a capacitor value (expected e.g. 100p, 4.7n, 100n, 1u).",
            code="invalid_capacitance_value",
        )


def parse_capacitance(value: object) -> float:
    """Return the capacitance in farads for a value string such as ``100n``."""
    capacitance_value_validator(value)
    text = str(value).strip().rstrip("Ff")
    suffix = text[-1] if text[-1] in _MULTIPLIERS and not text[-1].isdigit() else ""
    number = text[: -len(suffix)] if suffix else text
    return float(number) * _MULTIPLIERS[suffix]


def format_capacitance(farads: float | None) -> str:
    """Inverse of :func:`parse_capacitance`; ``1e-7`` becomes ``"100n"``."""
    if farads is None:
        return ""
    value = float(farads)
    for suffix, scale in _FORMAT_SUFFIXES:
        if value >= scale * 0.999:
            return f"{value / scale:.6g}{suffix}"
    return f"{value:.6g}"


def capacitance_code(farads: float | None) -> str:
    """Upper-case engineering code for part numbers; ``4.7e-6`` becomes ``"4U7"``."""
    text = format_capacitance(farads)
    if not text:
        return ""
    mantissa, suffix = text[:-1], text[-1]
    if "." in mantissa:
        return f"{mantissa.replace('.', suffix.upper())}"
    return f"{mantissa}{suffix.upper()}"


def capacitance_f_validator(value: object) -> None:
    if not is_number(value) or not 0 < value <= 1:
        raise ValidationError(
            "capacitance_f must be greater than 0 and at most 1 F.",
            code="invalid_capacitance",
        )


def voltage_v_validator(value: object) -> None:
    if not is_number(value) or not 0 < value <= 10_000:
        raise ValidationError(
            "voltage_v must be greater than 0 and at most 10000 V.",
            code="invalid_voltage",
        )


def capacitance_tolerance_pc_validator(value: object) -> None:
    if not is_number(value) or not 0 < value <= 100:
        raise ValidationError(
            "tolerance_pc must be greater than 0 and at most 100 %.",
            code="invalid_tolerance",
        )


def dielectric_validator(value: object) -> None:
    if not isinstance(value, str) or value.strip().upper() not in DIELECTRICS:
        raise ValidationError(
            f"{value!r} is not a known dielectric "
            f"(expected one of {', '.join(DIELECTRICS)}).",
            code="unknown_dielectric",
        )


#: Ceramic dielectrics, the capacitor types that generalise by parameter.
CERAMIC_DIELECTRICS = ("C0G", "NP0", "X5R", "X7R", "X8R", "Y5V", "Z5U")


def esr_ohm_validator(value: object) -> None:
    if not is_number(value) or not 0 < value <= 1_000_000:
        raise ValidationError(
            "esr_ohm must be greater than 0 and at most 1 MΩ.",
            code="invalid_esr",
        )


def height_mm_validator(value: object) -> None:
    if not is_number(value) or not 0 < value <= 1_000:
        raise ValidationError(
            "height_mm must be greater than 0 and at most 1000 mm.",
            code="invalid_height",
        )


def ripple_current_a_validator(value: object) -> None:
    if not is_number(value) or not 0 < value <= 1_000:
        raise ValidationError(
            "ripple_current_a must be greater than 0 and at most 1000 A.",
            code="invalid_ripple_current",
        )


def endurance_hours_validator(value: object) -> None:
    if (
        not isinstance(value, int)
        or isinstance(value, bool)
        or not 1 <= value <= 1_000_000
    ):
        raise ValidationError(
            "endurance_hours must be a whole number between 1 and 1000000.",
            code="invalid_endurance_hours",
        )


def temperature_c_validator(value: object) -> None:
    if not is_number(value) or not -273.15 <= value <= 1_000:
        raise ValidationError(
            "temperature must be at least -273.15 °C and at most 1000 °C.",
            code="invalid_temperature",
        )


def package_validator(value: object) -> None:
    if not isinstance(value, str) or not value.strip():
        raise ValidationError("Must be a non-empty string.", code="empty")
