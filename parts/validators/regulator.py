"""Validators and value helpers for the regulator-specific fields."""

from __future__ import annotations

from django.core.exceptions import ValidationError

from parts.validators.part import is_number, non_empty_string_validator

#: Regulator topologies catalogued by the house library.
TOPOLOGIES = (
    "BUCK",
    "BOOST",
    "BUCK_BOOST",
    "LDO",
    "CHARGE_PUMP",
    "FLYBACK",
    "SEPIC",
    "CUK",
    "LINEAR",
)


def topology_validator(value: object) -> None:
    if not isinstance(value, str) or value.strip().upper() not in TOPOLOGIES:
        raise ValidationError(
            f"{value!r} is not a known regulator topology "
            f"(expected one of {', '.join(TOPOLOGIES)}).",
            code="unknown_topology",
        )


def voltage_v_validator(value: object) -> None:
    if not is_number(value) or not 0 < value <= 10_000:
        raise ValidationError(
            "voltage must be greater than 0 and at most 10000 V.",
            code="invalid_voltage",
        )


def current_a_validator(value: object) -> None:
    if not is_number(value) or not 0 < value <= 1_000:
        raise ValidationError(
            "current must be greater than 0 and at most 1000 A.",
            code="invalid_current",
        )


def quiescent_current_a_validator(value: object) -> None:
    if not is_number(value) or not 0 < value <= 10:
        raise ValidationError(
            "quiescent current must be greater than 0 and at most 10 A.",
            code="invalid_quiescent_current",
        )


def efficiency_pc_validator(value: object) -> None:
    if not is_number(value) or not 0 < value <= 100:
        raise ValidationError(
            "efficiency_pc must be greater than 0 and at most 100 %.",
            code="invalid_efficiency",
        )


def switching_frequency_hz_validator(value: object) -> None:
    if not is_number(value) or not 0 < value <= 1_000_000_000:
        raise ValidationError(
            "switching_frequency_hz must be greater than 0 and at most 1 GHz.",
            code="invalid_switching_frequency",
        )


def dropout_voltage_v_validator(value: object) -> None:
    if not is_number(value) or not 0 <= value <= 1_000:
        raise ValidationError(
            "dropout_voltage_v must be between 0 and 1000 V.",
            code="invalid_dropout_voltage",
        )


def output_count_validator(value: object) -> None:
    if not isinstance(value, int) or isinstance(value, bool) or not 1 <= value <= 16:
        raise ValidationError(
            "output_count must be a whole number between 1 and 16.",
            code="invalid_output_count",
        )


def package_validator(value: object) -> None:
    non_empty_string_validator(value)
