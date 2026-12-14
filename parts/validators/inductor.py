"""Validators and value helpers for the inductor-specific fields."""

from __future__ import annotations

import re

from django.core.exceptions import ValidationError

from parts.validators.part import is_number

#: Inductor values such as ``10n``, ``2.2u``, ``4.7u`` or ``1m``.
INDUCTANCE_VALUE_PATTERN = r"^[0-9]+(?:\.[0-9]+)?[pnuµm]?H?$"
INDUCTANCE_VALUE_RE = re.compile(INDUCTANCE_VALUE_PATTERN)

_MULTIPLIERS = {
    "p": 1e-12,
    "n": 1e-9,
    "u": 1e-6,
    "µ": 1e-6,
    "m": 1e-3,
    "": 1.0,
}

#: Engineering suffixes used when formatting an inductance, largest first.
_FORMAT_SUFFIXES = (("m", 1e-3), ("u", 1e-6), ("n", 1e-9), ("p", 1e-12))


def inductance_value_validator(value: object) -> None:
    if not isinstance(value, str) or not INDUCTANCE_VALUE_RE.match(value.strip()):
        raise ValidationError(
            f"{value!r} is not an inductor value (expected e.g. 10n, 2.2u, 1m).",
            code="invalid_inductance_value",
        )


def parse_inductance(value: object) -> float:
    """Return the inductance in henries for a value string such as ``2.2u``."""
    inductance_value_validator(value)
    text = str(value).strip().rstrip("Hh")
    suffix = text[-1] if text[-1] in _MULTIPLIERS and not text[-1].isdigit() else ""
    number = text[: -len(suffix)] if suffix else text
    return float(number) * _MULTIPLIERS[suffix]


def format_inductance(henries: float | None) -> str:
    """Inverse of :func:`parse_inductance`; ``2.2e-6`` becomes ``"2.2u"``."""
    if henries is None:
        return ""
    value = float(henries)
    for suffix, scale in _FORMAT_SUFFIXES:
        if value >= scale * 0.999:
            return f"{value / scale:.6g}{suffix}"
    return f"{value:.6g}"


def inductance_h_validator(value: object) -> None:
    if not is_number(value) or not 0 < value <= 1:
        raise ValidationError(
            "inductance_h must be greater than 0 and at most 1 H.",
            code="invalid_inductance",
        )


def tolerance_pc_validator(value: object) -> None:
    if not is_number(value) or not 0 < value <= 100:
        raise ValidationError(
            "tolerance_pc must be greater than 0 and at most 100 %.",
            code="invalid_tolerance",
        )


def current_a_validator(value: object) -> None:
    if not is_number(value) or not 0 < value <= 1_000:
        raise ValidationError(
            "current must be greater than 0 and at most 1000 A.",
            code="invalid_current",
        )


def dcr_ohm_validator(value: object) -> None:
    if not is_number(value) or not 0 < value <= 1_000_000:
        raise ValidationError(
            "dcr_ohm must be greater than 0 and at most 1 MΩ.",
            code="invalid_dcr",
        )


def frequency_hz_validator(value: object) -> None:
    if not is_number(value) or not 0 < value <= 1_000_000_000_000:
        raise ValidationError(
            "frequency must be greater than 0 and at most 1 THz.",
            code="invalid_frequency",
        )


def temperature_c_validator(value: object) -> None:
    if not is_number(value) or not -273.15 <= value <= 1_000:
        raise ValidationError(
            "temperature must be at least -273.15 °C and at most 1000 °C.",
            code="invalid_temperature",
        )


def terminal_count_validator(value: object) -> None:
    if not isinstance(value, int) or isinstance(value, bool) or not 1 <= value <= 16:
        raise ValidationError(
            "terminal_count must be a whole number between 1 and 16.",
            code="invalid_terminal_count",
        )


def package_validator(value: object) -> None:
    if not isinstance(value, str) or not value.strip():
        raise ValidationError("Must be a non-empty string.", code="empty")
