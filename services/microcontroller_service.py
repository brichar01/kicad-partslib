"""Queries and CRUD for microcontrollers.

Every microcontroller is a part (multi-table inheritance), so each function
here works with the ``parts_part`` and ``parts_microcontroller`` rows together.
Payloads use the same field names as the model, except ``peripherals`` which is
an array of peripheral entries.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import Any

from django.core.exceptions import ValidationError
from django.db import transaction

from parts.models import Microcontroller, Part
from parts.validators.microcontroller import (
    clean_peripherals,
    gpio_count_validator,
    is_integer,
    is_number,
    oscillator_validator,
    package_validator,
    processor_count_validator,
    processor_validator,
    program_memory_kb_validator,
    ram_kb_validator,
    speed_mhz_validator,
    uart_count_validator,
)
from parts.validators.part import (
    clean_non_empty_string,
    footprint_validator,
    schematic_validator,
)

REQUIRED_TEXT_FIELDS = (
    "pn",
    "mfn",
    "mfn_pn",
    "datasheet",
    "description",
    "schematic",
    "footprint",
    "processor",
    "oscillator",
    "package",
)
OPTIONAL_TEXT_FIELDS = ("source",)
TEXT_VALIDATORS = (
    ("processor", processor_validator),
    ("oscillator", oscillator_validator),
    ("package", package_validator),
)
KICAD_ID_FIELDS = (
    ("schematic", schematic_validator),
    ("footprint", footprint_validator),
)
INTEGER_FIELDS = (
    ("processor_count", processor_count_validator),
    ("uart_count", uart_count_validator),
    ("gpio_count", gpio_count_validator),
)
NUMBER_FIELDS = (
    ("speed_mhz", speed_mhz_validator),
    ("program_memory_kb", program_memory_kb_validator),
    ("ram_kb", ram_kb_validator),
)

#: Fields that :func:`filter_microcontrollers` accepts.
FILTERABLE_FIELDS = (
    "pn",
    "mfn",
    "mfn_pn",
    "processor",
    "processor_count",
    "speed_mhz",
    "program_memory_kb",
    "ram_kb",
    "uart_count",
    "gpio_count",
    "peripherals",
    "oscillator",
    "package",
    "datasheet",
    "description",
    "schematic",
    "footprint",
    "source",
)


def _collect_errors(
    errors: dict[str, list[str]], field: str, exc: ValidationError
) -> None:
    errors.setdefault(field, []).extend(exc.messages)


def _clean_integer(raw: object, validator: Callable[[object], None]) -> int:
    """Return ``raw`` as an int after the field validator accepts it."""
    if not is_integer(raw):
        raise ValidationError("Must be a whole number.", code="invalid")
    number = int(raw)
    validator(number)
    return number


def clean_microcontroller_payload(
    payload: Mapping[str, Any], *, partial: bool = False
) -> dict[str, Any]:
    """Validate a microcontroller payload and return the model-ready values.

    Raises ``ValidationError`` keyed by field name so callers can report every
    problem at once. With ``partial=True`` only the supplied keys are checked.
    """
    if not isinstance(payload, Mapping):
        raise ValidationError({"__all__": ["Payload must be a JSON object."]})

    errors: dict[str, list[str]] = {}
    cleaned: dict[str, Any] = {}

    for field in REQUIRED_TEXT_FIELDS:
        if partial and field not in payload:
            continue
        text: str | None = None
        try:
            text = clean_non_empty_string(payload.get(field))
        except ValidationError as exc:
            _collect_errors(errors, field, exc)
        if text is not None:
            cleaned[field] = text

    for field in OPTIONAL_TEXT_FIELDS:
        if field not in payload:
            continue
        raw = payload.get(field)
        if raw is None or raw == "":
            cleaned[field] = ""
            continue
        text = None
        try:
            text = clean_non_empty_string(raw)
        except ValidationError as exc:
            _collect_errors(errors, field, exc)
        if text is not None:
            cleaned[field] = text

    for field, validator in TEXT_VALIDATORS:
        if field not in cleaned:
            continue
        try:
            validator(cleaned[field])
        except ValidationError as exc:
            _collect_errors(errors, field, exc)

    for field, validator in KICAD_ID_FIELDS:
        if cleaned.get(field, ""):
            try:
                validator(cleaned[field])
            except ValidationError as exc:
                _collect_errors(errors, field, exc)

    for field, validator in INTEGER_FIELDS:
        if partial and field not in payload:
            continue
        count: int | None = None
        try:
            count = _clean_integer(payload.get(field), validator)
        except ValidationError as exc:
            _collect_errors(errors, field, exc)
        if count is not None:
            cleaned[field] = count

    for field, validator in NUMBER_FIELDS:
        if partial and field not in payload:
            continue
        raw = payload.get(field)
        number: float | None = None
        try:
            if not is_number(raw):
                raise ValidationError("Must be a number.", code="invalid")
            validator(raw)
            number = float(raw)
        except ValidationError as exc:
            _collect_errors(errors, field, exc)
        if number is not None:
            cleaned[field] = number

    if "peripherals" in payload:
        try:
            cleaned["peripherals"] = clean_peripherals(payload["peripherals"])
        except ValidationError as exc:
            _collect_errors(errors, "peripherals", exc)

    if errors:
        raise ValidationError(errors)

    return cleaned


def _full_clean(microcontroller: Microcontroller) -> None:
    """Run model validation, skipping the auto-created parent link field."""
    auto_created = [
        field.name for field in Microcontroller._meta.fields if field.auto_created
    ]
    microcontroller.full_clean(exclude=auto_created)


@transaction.atomic
def create_microcontroller(payload: Mapping[str, Any]) -> Microcontroller:
    """Validate and persist a new microcontroller (and its part row)."""
    microcontroller = Microcontroller(**clean_microcontroller_payload(payload))
    _full_clean(microcontroller)
    microcontroller.save()
    return microcontroller


def get_microcontroller(pn: str) -> Microcontroller:
    """Return one microcontroller; raises ``Microcontroller.DoesNotExist``."""
    return Microcontroller.objects.get(pk=pn)


def list_microcontrollers(**filters: Any) -> list[Microcontroller]:
    """Return microcontrollers matching the fields, ordered by part number."""
    return list(Microcontroller.objects.filter(**filters).order_by("pn"))


def filter_microcontrollers(payload: Mapping[str, Any]) -> list[Microcontroller]:
    """Return the microcontrollers matching every supplied field exactly."""
    if not isinstance(payload, Mapping):
        raise ValidationError({"__all__": ["Filter must be a JSON object."]})

    unknown = sorted(set(payload) - set(FILTERABLE_FIELDS))
    if unknown:
        raise ValidationError(
            {"__all__": [f"Unknown filter field(s): {', '.join(unknown)}."]}
        )

    filters = clean_microcontroller_payload(payload, partial=True)
    return list(Microcontroller.objects.filter(**filters).order_by("pn"))


@transaction.atomic
def update_microcontroller(
    pn: str, payload: Mapping[str, Any], *, partial: bool = True
) -> Microcontroller:
    """Validate and apply changes to an existing microcontroller."""
    microcontroller = get_microcontroller(pn)
    for field, value in clean_microcontroller_payload(payload, partial=partial).items():
        setattr(microcontroller, field, value)
    _full_clean(microcontroller)
    microcontroller.save()
    return microcontroller


@transaction.atomic
def delete_microcontroller(pn: str) -> None:
    """Delete a microcontroller together with its part row."""
    get_microcontroller(pn)
    Microcontroller.objects.filter(pk=pn).delete()
    Part.objects.filter(pk=pn).delete()


def microcontroller_to_dict(microcontroller: Microcontroller) -> dict[str, Any]:
    """Serialize a microcontroller for HTTP responses."""
    return {
        "pn": microcontroller.pn,
        "mfn": microcontroller.mfn,
        "mfn_pn": microcontroller.mfn_pn,
        "processor": microcontroller.processor,
        "processor_count": microcontroller.processor_count,
        "speed_mhz": microcontroller.speed_mhz,
        "program_memory_kb": microcontroller.program_memory_kb,
        "ram_kb": microcontroller.ram_kb,
        "uart_count": microcontroller.uart_count,
        "gpio_count": microcontroller.gpio_count,
        "peripherals": microcontroller.peripherals,
        "oscillator": microcontroller.oscillator,
        "package": microcontroller.package,
        "datasheet": microcontroller.datasheet,
        "description": microcontroller.description,
        "schematic": microcontroller.schematic,
        "footprint": microcontroller.footprint,
        "source": microcontroller.source,
    }
