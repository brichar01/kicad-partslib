"""Queries and CRUD for capacitors.

Every capacitor is a part (multi-table inheritance), so each function here works
with the ``parts_part`` and ``parts_capacitor`` rows together. Payloads use the
same field names as the model, except ``value`` which accepts a capacitor string
such as ``"100n"`` and is stored as farads in ``capacitance_f``.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from django.core.exceptions import ValidationError
from django.db import transaction

from parts.models import Capacitor, Part
from parts.validators.capacitor import (
    capacitance_f_validator,
    capacitance_tolerance_pc_validator,
    dielectric_validator,
    is_number,
    parse_capacitance,
    voltage_v_validator,
)
from parts.validators.part import (
    clean_non_empty_string,
    footprint_validator,
    schematic_validator,
)

REQUIRED_TEXT_FIELDS = ("pn", "mfn", "mfn_pn", "datasheet", "description", "schematic")
OPTIONAL_TEXT_FIELDS = ("footprint", "source", "dielectric", "series")
KICAD_ID_FIELDS = (
    ("schematic", schematic_validator),
    ("footprint", footprint_validator),
)
NUMBER_FIELDS = (
    ("capacitance_f", capacitance_f_validator),
    ("voltage_v", voltage_v_validator),
    ("tolerance_pc", capacitance_tolerance_pc_validator),
)

#: Fields that :func:`filter_capacitors` accepts.
FILTERABLE_FIELDS = (
    "pn",
    "mfn",
    "mfn_pn",
    "capacitance_f",
    "voltage_v",
    "tolerance_pc",
    "dielectric",
    "series",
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


def clean_capacitor_payload(
    payload: Mapping[str, Any], *, partial: bool = False
) -> dict[str, Any]:
    """Validate a capacitor payload and return the model-ready values.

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
        if cleaned.get(field, ""):
            try:
                validator(cleaned[field])
            except ValidationError as exc:
                _collect_errors(errors, field, exc)

    for field, validator in NUMBER_FIELDS:
        if field == "capacitance_f":
            continue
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

    if "capacitance_f" in payload or "value" in payload:
        raw = payload.get("capacitance_f", payload.get("value"))
        capacitance: float | None = None
        try:
            capacitance = parse_capacitance(raw) if isinstance(raw, str) else float(raw)
            capacitance_f_validator(capacitance)
        except (TypeError, ValueError):
            _collect_errors(
                errors,
                "capacitance_f",
                ValidationError("Must be a number or a value such as 100n."),
            )
        except ValidationError as exc:
            _collect_errors(errors, "capacitance_f", exc)
        if capacitance is not None:
            cleaned["capacitance_f"] = capacitance

    if cleaned.get("dielectric"):
        dielectric = str(cleaned["dielectric"]).strip().upper()
        try:
            dielectric_validator(dielectric)
        except ValidationError as exc:
            _collect_errors(errors, "dielectric", exc)
        cleaned["dielectric"] = dielectric

    if errors:
        raise ValidationError(errors)

    return cleaned


def _full_clean(capacitor: Capacitor) -> None:
    """Run model validation, skipping the auto-created parent link field."""
    auto_created = [
        field.name for field in Capacitor._meta.fields if field.auto_created
    ]
    capacitor.full_clean(exclude=auto_created)


@transaction.atomic
def create_capacitor(payload: Mapping[str, Any]) -> Capacitor:
    """Validate and persist a new capacitor (and its part row)."""
    capacitor = Capacitor(**clean_capacitor_payload(payload))
    _full_clean(capacitor)
    capacitor.save()
    return capacitor


def get_capacitor(pn: str) -> Capacitor:
    """Return one capacitor; raises ``Capacitor.DoesNotExist``."""
    return Capacitor.objects.get(pk=pn)


def list_capacitors(**filters: Any) -> list[Capacitor]:
    """Return capacitors matching the fields, ordered by part number."""
    return list(Capacitor.objects.filter(**filters).order_by("pn"))


def filter_capacitors(payload: Mapping[str, Any]) -> list[Capacitor]:
    """Return the capacitors matching every supplied field exactly."""
    if not isinstance(payload, Mapping):
        raise ValidationError({"__all__": ["Filter must be a JSON object."]})

    unknown = sorted(set(payload) - set(FILTERABLE_FIELDS))
    if unknown:
        raise ValidationError(
            {"__all__": [f"Unknown filter field(s): {', '.join(unknown)}."]}
        )

    filters = clean_capacitor_payload(payload, partial=True)
    return list(Capacitor.objects.filter(**filters).order_by("pn"))


@transaction.atomic
def update_capacitor(
    pn: str, payload: Mapping[str, Any], *, partial: bool = True
) -> Capacitor:
    """Validate and apply changes to an existing capacitor."""
    capacitor = get_capacitor(pn)
    for field, value in clean_capacitor_payload(payload, partial=partial).items():
        setattr(capacitor, field, value)
    _full_clean(capacitor)
    capacitor.save()
    return capacitor


@transaction.atomic
def delete_capacitor(pn: str) -> None:
    """Delete a capacitor together with its part row."""
    get_capacitor(pn)
    Capacitor.objects.filter(pk=pn).delete()
    Part.objects.filter(pk=pn).delete()


def capacitor_to_dict(capacitor: Capacitor) -> dict[str, Any]:
    """Serialize a capacitor for HTTP responses."""
    return {
        "pn": capacitor.pn,
        "mfn": capacitor.mfn,
        "mfn_pn": capacitor.mfn_pn,
        "capacitance_f": capacitor.capacitance_f,
        "voltage_v": capacitor.voltage_v,
        "tolerance_pc": capacitor.tolerance_pc,
        "dielectric": capacitor.dielectric,
        "series": capacitor.series,
        "datasheet": capacitor.datasheet,
        "description": capacitor.description,
        "schematic": capacitor.schematic,
        "footprint": capacitor.footprint,
        "source": capacitor.source,
    }
