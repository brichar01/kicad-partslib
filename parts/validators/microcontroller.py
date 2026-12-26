"""Validators and value helpers for the microcontroller-specific fields."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any, TypeGuard

from django.core.exceptions import ValidationError

NUMBER_TYPES = (int, float)

#: Peripherals whose entry must also state a resolution in bits.
PRECISION_PERIPHERALS = ("ADC", "DAC")

#: Keys an entry of the ``peripherals`` array may carry.
PERIPHERAL_KEYS = ("name", "count", "precision_bits")


def is_number(value: object) -> TypeGuard[float | int]:
    """Narrow ``value`` to a real number (bools are not numbers here)."""
    return isinstance(value, NUMBER_TYPES) and not isinstance(value, bool)


def is_integer(value: object) -> TypeGuard[float | int]:
    """Narrow ``value`` to an int or a float with no fractional part."""
    return is_number(value) and float(value).is_integer()


def _text_validator(field: str, value: object) -> None:
    if not isinstance(value, str) or not value.strip():
        raise ValidationError(
            f"{field} must be a non-empty string.", code=f"empty_{field}"
        )


def _whole_number_validator(
    field: str, value: object, *, minimum: int, maximum: int
) -> None:
    if not is_integer(value) or not minimum <= value <= maximum:
        raise ValidationError(
            f"{field} must be a whole number between {minimum} and {maximum}.",
            code=f"invalid_{field}",
        )


def processor_validator(value: object) -> None:
    _text_validator("processor", value)


def processor_count_validator(value: object) -> None:
    _whole_number_validator("processor_count", value, minimum=1, maximum=16)


def speed_mhz_validator(value: object) -> None:
    if not is_number(value) or not 0 < value <= 5_000:
        raise ValidationError(
            "speed_mhz must be greater than 0 and at most 5000 MHz.",
            code="invalid_speed",
        )


def program_memory_kb_validator(value: object) -> None:
    if not is_number(value) or not 0 < value <= 1_000_000:
        raise ValidationError(
            "program_memory_kb must be greater than 0 and at most 1000000 KB.",
            code="invalid_program_memory",
        )


def ram_kb_validator(value: object) -> None:
    if not is_number(value) or not 0 < value <= 1_000_000:
        raise ValidationError(
            "ram_kb must be greater than 0 and at most 1000000 KB.",
            code="invalid_ram",
        )


def uart_count_validator(value: object) -> None:
    _whole_number_validator("uart_count", value, minimum=0, maximum=64)


def gpio_count_validator(value: object) -> None:
    _whole_number_validator("gpio_count", value, minimum=0, maximum=2_048)


def oscillator_validator(value: object) -> None:
    _text_validator("oscillator", value)


def package_validator(value: object) -> None:
    _text_validator("package", value)


def clean_peripherals(value: object) -> list[dict[str, Any]]:
    """Validate the ``peripherals`` array and return its normalized entries.

    Each entry carries ``name`` and ``count``; ADC and DAC entries also carry
    ``precision_bits``. Every problem is reported at once, keyed by position.
    """
    if not isinstance(value, Sequence) or isinstance(value, (str, bytes)):
        raise ValidationError(
            "peripherals must be an array of peripheral objects.",
            code="invalid_peripherals",
        )

    cleaned: list[dict[str, Any]] = []
    errors: list[str] = []

    for index, entry in enumerate(value):
        position = f"peripherals[{index}]"
        if not isinstance(entry, Mapping):
            errors.append(f"{position} must be an object.")
            continue

        unknown = sorted(set(entry) - set(PERIPHERAL_KEYS))
        if unknown:
            errors.append(
                f"{position} has unknown key(s): {', '.join(map(str, unknown))}."
            )

        name = entry.get("name")
        if not isinstance(name, str) or not name.strip():
            errors.append(f"{position}.name must be a non-empty string.")
            continue
        name = name.strip()

        count = entry.get("count")
        if not is_integer(count) or not 1 <= count <= 64:
            errors.append(f"{position}.count must be a whole number between 1 and 64.")
            continue

        cleaned_entry: dict[str, Any] = {"name": name, "count": int(count)}
        if name.upper() in PRECISION_PERIPHERALS:
            precision = entry.get("precision_bits")
            if not is_integer(precision) or not 1 <= precision <= 64:
                errors.append(
                    f"{position}.precision_bits is required for {name} and must be "
                    "a whole number between 1 and 64."
                )
            else:
                cleaned_entry["precision_bits"] = int(precision)
        elif "precision_bits" in entry:
            errors.append(f"{position}.precision_bits only applies to ADC and DAC.")

        cleaned.append(cleaned_entry)

    if errors:
        raise ValidationError(errors, code="invalid_peripherals")

    return cleaned


def peripherals_validator(value: object) -> None:
    clean_peripherals(value)


def format_peripherals(peripherals: object) -> str:
    """Readable one-line summary for a KiCad symbol field."""
    if not isinstance(peripherals, Sequence) or isinstance(peripherals, (str, bytes)):
        return ""

    summaries: list[str] = []
    for entry in peripherals:
        if not isinstance(entry, Mapping):
            continue
        name = entry.get("name")
        count = entry.get("count")
        if not isinstance(name, str) or not name:
            continue
        summary = f"{count}x {name}" if count else name
        precision = entry.get("precision_bits")
        if precision:
            summary += f" ({precision}-bit)"
        summaries.append(summary)

    return ", ".join(summaries)
