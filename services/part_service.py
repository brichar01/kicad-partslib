"""Queries and CRUD for generic parts.

A part row carries the fields shared by every part type. Resistors,
capacitors and microcontrollers add a one-to-one child row for their own
attributes; this service only touches the shared ``Part`` fields, so it can
inspect, edit or delete a part of any type. Use
:mod:`services.resistor_service`, :mod:`services.capacitor_service` or
:mod:`services.microcontroller_service` to create a typed part.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypeGuard

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import QuerySet

from parts.models import Part
from parts.validators.part import (
    clean_non_empty_string,
    footprint_validator,
    schematic_validator,
)

#: Text fields that may be supplied for a part.
TEXT_FIELDS = (
    "pn",
    "mfn",
    "mfn_pn",
    "datasheet",
    "description",
    "schematic",
    "footprint",
    "source",
)
KICAD_ID_FIELDS = (
    ("schematic", schematic_validator),
    ("footprint", footprint_validator),
)

#: Part type discriminator as returned by :func:`part_to_dict`.
PART_TYPES = ("part", "resistor", "capacitor", "microcontroller")

#: Fields that :func:`filter_parts` accepts.
FILTERABLE_FIELDS = (*TEXT_FIELDS, "value", "type")


def _is_number(value: object) -> TypeGuard[float | int]:
    """Narrow ``value`` to a real number (bools are not numbers here)."""
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _collect_errors(
    errors: dict[str, list[str]], field: str, exc: ValidationError
) -> None:
    errors.setdefault(field, []).extend(exc.messages)


def clean_part_payload(
    payload: Mapping[str, Any], *, partial: bool = False
) -> dict[str, Any]:
    """Validate a part payload and return the model-ready values.

    Raises ``ValidationError`` keyed by field name so callers can report every
    problem at once. With ``partial=True`` only the supplied keys are checked.

    ``type`` is a read-only discriminator: creating a resistor, capacitor or
    microcontroller has to go through its own endpoint so the child row is
    written too.
    """
    if not isinstance(payload, Mapping):
        raise ValidationError({"__all__": ["Payload must be a JSON object."]})
    if "type" in payload:
        raise ValidationError(
            {
                "type": [
                    (
                        "Part type is read-only; use the resistor, capacitor or "
                        "microcontroller endpoint to create a typed part."
                    )
                ]
            }
        )

    errors: dict[str, list[str]] = {}
    cleaned: dict[str, Any] = {}

    for field in TEXT_FIELDS:
        if field == "pn":
            if partial and field not in payload:
                continue
            try:
                cleaned["pn"] = clean_non_empty_string(payload.get("pn"))
            except ValidationError as exc:
                _collect_errors(errors, "pn", exc)
            continue

        if field not in payload:
            continue
        raw = payload.get(field)
        if raw is None or raw == "":
            cleaned[field] = ""
            continue
        text: str | None = None
        try:
            text = clean_non_empty_string(raw)
        except ValidationError as exc:
            _collect_errors(errors, field, exc)
        if text is not None:
            cleaned[field] = text

    for field, validator in KICAD_ID_FIELDS:
        if not cleaned.get(field):
            continue
        try:
            validator(cleaned[field])
        except ValidationError as exc:
            _collect_errors(errors, field, exc)

    if "value" in payload:
        raw = payload.get("value")
        if raw is None or raw == "":
            cleaned["value"] = None
        elif not _is_number(raw):
            _collect_errors(
                errors,
                "value",
                ValidationError("Must be a number.", code="invalid"),
            )
        else:
            cleaned["value"] = float(raw)

    if errors:
        raise ValidationError(errors)

    return cleaned


def _full_clean(part: Part) -> None:
    """Run model validation, skipping the auto-created primary key."""
    auto_created = [field.name for field in Part._meta.fields if field.auto_created]
    part.full_clean(exclude=auto_created)


class DuplicatePartNumber(ValidationError):
    """Raised when the requested part number already exists."""


@transaction.atomic
def create_part(payload: Mapping[str, Any]) -> Part:
    """Validate and persist a part that has no type-specific attributes."""
    cleaned = clean_part_payload(payload)
    if Part.objects.filter(pk=cleaned["pn"]).exists():
        raise DuplicatePartNumber(
            {"pn": ["A part with this pn already exists."]}, code="duplicate_pn"
        )
    part = Part(**cleaned)
    _full_clean(part)
    part.save()
    return part


def get_part(pn: str) -> Part:
    """Return one part regardless of type; raises ``Part.DoesNotExist``."""
    return Part.objects.get(pk=pn)


def list_parts(**filters: Any) -> list[Part]:
    """Return parts matching the given exact-match fields, ordered by part number."""
    return list(Part.objects.filter(**filters).order_by("pn"))


def part_type(part: Part) -> str:
    """Return ``"resistor"``, ``"capacitor"``, ``"microcontroller"`` or
    ``"part"`` for ``part``."""
    if hasattr(part, "resistor"):
        return "resistor"
    if hasattr(part, "capacitor"):
        return "capacitor"
    if hasattr(part, "microcontroller"):
        return "microcontroller"
    return "part"


def _filter_by_type(queryset: QuerySet[Part], part_type_name: str) -> QuerySet[Part]:
    if part_type_name == "resistor":
        return queryset.filter(resistor__isnull=False)
    if part_type_name == "capacitor":
        return queryset.filter(capacitor__isnull=False)
    if part_type_name == "microcontroller":
        return queryset.filter(microcontroller__isnull=False)
    return queryset.filter(
        resistor__isnull=True,
        capacitor__isnull=True,
        microcontroller__isnull=True,
    )


def filter_parts(payload: Mapping[str, Any]) -> list[Part]:
    """Return the parts matching every supplied field exactly.

    ``type`` narrows the result to ``part``, ``resistor``, ``capacitor`` or
    ``microcontroller``; every other field is a base-part column.
    """
    if not isinstance(payload, Mapping):
        raise ValidationError({"__all__": ["Filter must be a JSON object."]})

    unknown = sorted(set(payload) - set(FILTERABLE_FIELDS))
    if unknown:
        raise ValidationError(
            {"__all__": [f"Unknown filter field(s): {', '.join(unknown)}."]}
        )

    selected_type = payload.get("type")
    if selected_type is not None and selected_type not in PART_TYPES:
        raise ValidationError(
            {
                "type": [
                    (
                        f"Unknown part type {selected_type!r}; "
                        f"expected one of {', '.join(PART_TYPES)}."
                    )
                ]
            }
        )

    filters = {key: value for key, value in payload.items() if key != "type"}
    queryset = Part.objects.filter(**clean_part_payload(filters, partial=True))
    if selected_type is not None:
        queryset = _filter_by_type(queryset, str(selected_type))
    return list(queryset.order_by("pn"))


@transaction.atomic
def update_part(pn: str, payload: Mapping[str, Any], *, partial: bool = True) -> Part:
    """Validate and apply changes to the shared fields of an existing part."""
    part = get_part(pn)
    cleaned = clean_part_payload(payload, partial=partial)
    if "pn" in cleaned and cleaned["pn"] != pn:
        raise ValidationError({"pn": ["pn in the payload must match the URL."]})
    for field, value in cleaned.items():
        setattr(part, field, value)
    _full_clean(part)
    part.save()
    return part


@transaction.atomic
def delete_part(pn: str) -> None:
    """Delete a part and any type-specific child row; raises ``Part.DoesNotExist``."""
    get_part(pn)
    Part.objects.filter(pk=pn).delete()


def part_to_dict(part: Part) -> dict[str, Any]:
    """Serialize the shared fields of a part for HTTP responses."""
    return {
        "pn": part.pn,
        "type": part_type(part),
        "mfn": part.mfn,
        "mfn_pn": part.mfn_pn,
        "value": part.value,
        "datasheet": part.datasheet,
        "description": part.description,
        "schematic": part.schematic,
        "footprint": part.footprint,
        "source": part.source,
    }
