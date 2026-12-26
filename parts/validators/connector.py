"""Validators and value helpers for the connector-specific fields."""

from __future__ import annotations

import re

from django.core.exceptions import ValidationError

from parts.validators.part import is_number, non_empty_string_validator

#: Connector families catalogued by the house library: the board-side bodies.
FAMILIES = (
    "HEADER",
    "SOCKET",
    "TERMINAL_BLOCK",
    "USB",
    "BARREL_JACK",
    "FFC_FPC",
    "CIRCULAR",
    "DSUB",
    "MODULAR",
    "CARD_EDGE",
)

#: Mounting styles as they appear on a land pattern.
MOUNTINGS = ("THT", "SMT", "PANEL")

#: Body orientation relative to the board.
ORIENTATIONS = ("STRAIGHT", "RIGHT_ANGLE")

#: Ingress protection codes such as ``IP67``.
IP_RATING_PATTERN = r"^IP[0-9]{2}$"
IP_RATING_RE = re.compile(IP_RATING_PATTERN)


def _vocabulary_validator(
    value: object, vocabulary: tuple[str, ...], *, label: str, code: str
) -> None:
    if not isinstance(value, str) or value.strip().upper() not in vocabulary:
        raise ValidationError(
            f"{value!r} is not a known {label} "
            f"(expected one of {', '.join(vocabulary)}).",
            code=code,
        )


def family_validator(value: object) -> None:
    _vocabulary_validator(
        value, FAMILIES, label="connector family", code="unknown_family"
    )


def mounting_validator(value: object) -> None:
    _vocabulary_validator(
        value, MOUNTINGS, label="connector mounting", code="unknown_mounting"
    )


def orientation_validator(value: object) -> None:
    _vocabulary_validator(
        value, ORIENTATIONS, label="connector orientation", code="unknown_orientation"
    )


def positions_validator(value: object) -> None:
    if not isinstance(value, int) or isinstance(value, bool) or not 1 <= value <= 200:
        raise ValidationError(
            "positions must be a whole number between 1 and 200.",
            code="invalid_positions",
        )


def rows_validator(value: object) -> None:
    if not isinstance(value, int) or isinstance(value, bool) or not 1 <= value <= 4:
        raise ValidationError(
            "rows must be a whole number between 1 and 4.",
            code="invalid_rows",
        )


def levels_validator(value: object) -> None:
    if not isinstance(value, int) or isinstance(value, bool) or not 1 <= value <= 4:
        raise ValidationError(
            "levels must be a whole number between 1 and 4.",
            code="invalid_levels",
        )


def pitch_mm_validator(value: object) -> None:
    if not is_number(value) or not 0 < value <= 20:
        raise ValidationError(
            "pitch_mm must be greater than 0 and at most 20 mm.",
            code="invalid_pitch",
        )


def current_a_validator(value: object) -> None:
    if not is_number(value) or not 0 < value <= 100:
        raise ValidationError(
            "current must be greater than 0 and at most 100 A.",
            code="invalid_current",
        )


def voltage_v_validator(value: object) -> None:
    if not is_number(value) or not 0 < value <= 1_000:
        raise ValidationError(
            "voltage must be greater than 0 and at most 1000 V.",
            code="invalid_voltage",
        )


def mating_cycles_validator(value: object) -> None:
    if not isinstance(value, int) or isinstance(value, bool) or value < 100:
        raise ValidationError(
            "mating_cycles must be a whole number of at least 100.",
            code="invalid_mating_cycles",
        )


def temperature_c_validator(value: object) -> None:
    if not is_number(value) or not -273.15 <= value <= 1_000:
        raise ValidationError(
            "temperature must be at least -273.15 °C and at most 1000 °C.",
            code="invalid_temperature",
        )


def awg_validator(value: object) -> None:
    if not isinstance(value, int) or isinstance(value, bool) or not 0 <= value <= 44:
        raise ValidationError(
            "wire gauge must be a whole number between 0 and 44 AWG.",
            code="invalid_awg",
        )


def ip_rating_validator(value: object) -> None:
    if not isinstance(value, str) or not IP_RATING_RE.match(value.strip()):
        raise ValidationError(
            f"{value!r} is not an IP rating (expected e.g. IP67).",
            code="invalid_ip_rating",
        )


def package_validator(value: object) -> None:
    non_empty_string_validator(value)
