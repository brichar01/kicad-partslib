"""Queries and CRUD for resistors.

Every resistor is a part (multi-table inheritance), so each function here works
with the ``parts_part`` and ``parts_resistor`` rows together. Payloads use the
same field names as the model, except ``value`` which accepts a resistor string
such as ``"10k"`` and is stored as ohms.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from django.core.exceptions import ValidationError
from django.db import transaction

from parts.models import Part, Resistor
from parts.validators.part import (
    clean_non_empty_string,
    footprint_validator,
    schematic_validator,
)
from parts.validators.resistor import (
    is_number,
    parse_resistance,
    power_w_validator,
    temperature_coef_ppm_validator,
    tolerance_pc_validator,
)

REQUIRED_TEXT_FIELDS = (
    "pn",
    "mfn",
    "mfn_pn",
    "datasheet",
    "description",
    "schematic",
    "footprint",
)
KICAD_ID_FIELDS = (
    ("schematic", schematic_validator),
    ("footprint", footprint_validator),
)
OPTIONAL_TEXT_FIELDS = ("source",)
REQUIRED_NUMBER_FIELDS = (
    ("power_w", power_w_validator),
    ("tolerance_pc", tolerance_pc_validator),
    ("temperature_coef_ppm", temperature_coef_ppm_validator),
)

#: Fields that :func:`filter_resistors` accepts.
FILTERABLE_FIELDS = (
    "pn",
    "mfn",
    "mfn_pn",
    "value",
    "datasheet",
    "description",
    "schematic",
    "footprint",
    "source",
    "power_w",
    "tolerance_pc",
    "temperature_coef_ppm",
)


def _collect_errors(
    errors: dict[str, list[str]], field: str, exc: ValidationError
) -> None:
    errors.setdefault(field, []).extend(exc.messages)


def clean_resistor_payload(
    payload: Mapping[str, Any], *, partial: bool = False
) -> dict[str, Any]:
    """Validate a resistor payload and return the model-ready values.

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

    for field, validator in KICAD_ID_FIELDS:
        if field not in cleaned:
            continue
        try:
            validator(cleaned[field])
        except ValidationError as exc:
            _collect_errors(errors, field, exc)

    source_value = payload.get("value")
    if "value" in payload or not partial:
        try:
            cleaned["value"] = parse_resistance(source_value)
        except ValidationError as exc:
            _collect_errors(errors, "value", exc)

    for field, validator in REQUIRED_NUMBER_FIELDS:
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

    if errors:
        raise ValidationError(errors)

    return cleaned


def _full_clean(resistor: Resistor) -> None:
    """Run model validation, skipping the auto-created parent link field."""
    auto_created = [field.name for field in Resistor._meta.fields if field.auto_created]
    resistor.full_clean(exclude=auto_created)


@transaction.atomic
def create_resistor(payload: Mapping[str, Any]) -> Resistor:
    """Validate and persist a new resistor (and its part row)."""
    resistor = Resistor(**clean_resistor_payload(payload))
    _full_clean(resistor)
    resistor.save()
    return resistor


def get_resistor(pn: str) -> Resistor:
    """Return one resistor; raises ``Resistor.DoesNotExist``."""
    return Resistor.objects.get(pk=pn)


def list_resistors(**filters: Any) -> list[Resistor]:
    """Return resistors matching the given exact-match fields, ordered by part number."""
    return list(Resistor.objects.filter(**filters).order_by("pn"))


def filter_resistors(payload: Mapping[str, Any]) -> list[Resistor]:
    """Return the resistors matching every supplied field exactly.

    The payload is a subset of the resistor fields; unknown fields and invalid
    values raise ``ValidationError``. Resistances may be given as strings such
    as ``"10k"`` and are matched against the stored ohms.
    """
    if not isinstance(payload, Mapping):
        raise ValidationError({"__all__": ["Filter must be a JSON object."]})

    unknown = sorted(set(payload) - set(FILTERABLE_FIELDS))
    if unknown:
        raise ValidationError(
            {"__all__": [f"Unknown filter field(s): {', '.join(unknown)}."]}
        )

    filters = clean_resistor_payload(payload, partial=True)
    return list(Resistor.objects.filter(**filters).order_by("pn"))


@transaction.atomic
def update_resistor(
    pn: str, payload: Mapping[str, Any], *, partial: bool = True
) -> Resistor:
    """Validate and apply changes to an existing resistor."""
    resistor = get_resistor(pn)
    for field, value in clean_resistor_payload(payload, partial=partial).items():
        setattr(resistor, field, value)
    _full_clean(resistor)
    resistor.save()
    return resistor


@transaction.atomic
def delete_resistor(pn: str) -> None:
    """Delete a resistor together with its part row; raises ``Resistor.DoesNotExist``."""
    get_resistor(pn)
    Resistor.objects.filter(pk=pn).delete()
    Part.objects.filter(pk=pn).delete()


def resistor_to_dict(resistor: Resistor) -> dict[str, Any]:
    """Serialize a resistor for HTTP responses."""
    return {
        "pn": resistor.pn,
        "mfn": resistor.mfn,
        "mfn_pn": resistor.mfn_pn,
        "value": resistor.value,
        "datasheet": resistor.datasheet,
        "description": resistor.description,
        "schematic": resistor.schematic,
        "footprint": resistor.footprint,
        "source": resistor.source,
        "power_w": resistor.power_w,
        "tolerance_pc": resistor.tolerance_pc,
        "temperature_coef_ppm": resistor.temperature_coef_ppm,
    }
