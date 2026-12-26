"""Queries and CRUD for generic parts.

A part row carries the fields shared by every part type. Resistors,
capacitors, microcontrollers, regulators, inductors and connectors add a
one-to-one child row for their own attributes; this service only touches the
shared ``Part`` fields, so it can inspect, edit or delete a part of any type.
Use :mod:`services.resistor_service`, :mod:`services.capacitor_service`,
:mod:`services.microcontroller_service`, :mod:`services.regulator_service`,
:mod:`services.inductor_service` or :mod:`services.connector_service` to create
a typed part.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import asdict, dataclass

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import QuerySet

from parts.models import Part
from parts.validators.part import (
    RULES,
    constraints_validator,
    footprint_validator,
    schematic_validator,
)
from services.payloads import (
    Field,
    Payload,
    choice,
    clean_payload,
    full_clean,
    json_object,
    optional_number,
    optional_text,
    reject_unknown,
    text,
)

PART_FIELDS = (
    Field("pn", text(), required=True),
    Field("mfn", optional_text()),
    Field("mfn_pn", optional_text()),
    Field("datasheet", optional_text()),
    Field("notes", optional_text()),
    Field("rule", choice(*RULES)),
    Field("constraints", json_object(constraints_validator)),
    Field("schematic", optional_text(schematic_validator)),
    Field("footprint", optional_text(footprint_validator)),
    Field("source", optional_text()),
    Field("value", optional_number(), nullable=True),
)

#: Part type discriminator as returned by :func:`part_response`.
PART_TYPES = (
    "part",
    "resistor",
    "capacitor",
    "microcontroller",
    "regulator",
    "inductor",
    "connector",
)


class DuplicatePartNumber(ValidationError):
    pass


@dataclass(frozen=True)
class PartResponse:
    pn: str
    type: str
    mfn: str
    mfn_pn: str
    value: float | None
    datasheet: str
    description: str
    notes: str
    rule: str
    constraints: dict[str, object]
    schematic: str
    footprint: str
    source: str


def part_response(part: Part) -> PartResponse:
    return PartResponse(
        pn=part.pn,
        type=part_type(part),
        mfn=part.mfn,
        mfn_pn=part.mfn_pn,
        value=part.value,
        datasheet=part.datasheet,
        description=part.description(),
        notes=part.notes,
        rule=part.rule,
        constraints=part.constraints,
        schematic=part.schematic,
        footprint=part.footprint,
        source=part.source,
    )


def part_data(part: Part) -> dict[str, object]:
    return asdict(part_response(part))


def clean_part_payload(
    payload: Mapping[str, object], *, partial: bool = False
) -> dict[str, object]:
    if "type" in payload:
        raise ValidationError(
            {
                "type": [
                    (
                        "Part type is read-only; use the resistor, capacitor, "
                        "microcontroller, regulator, inductor or connector "
                        "endpoint to create a typed part."
                    )
                ]
            }
        )

    return clean_payload(payload, PART_FIELDS, partial=partial)


@transaction.atomic
def create_part(payload: Payload) -> Part:
    cleaned = clean_part_payload(payload)

    if Part.objects.filter(pk=cleaned["pn"]).exists():
        raise DuplicatePartNumber(
            {"pn": ["A part with this pn already exists."]}, code="duplicate_pn"
        )

    part = Part(**cleaned)

    full_clean(part)
    part.save()
    return part


def get_part(pn: str) -> Part:
    return Part.objects.get(pk=pn)


def list_parts(filters: Mapping[str, object] | None = None) -> list[Part]:
    return list(Part.objects.filter(**(filters or {})).order_by("pn"))


def part_type(part: Part) -> str:
    if hasattr(part, "resistor"):
        return "resistor"
    if hasattr(part, "capacitor"):
        return "capacitor"
    if hasattr(part, "microcontroller"):
        return "microcontroller"
    if hasattr(part, "regulator"):
        return "regulator"
    if hasattr(part, "inductor"):
        return "inductor"
    if hasattr(part, "connector"):
        return "connector"
    return "part"


def _filter_by_type(queryset: QuerySet[Part], part_type_name: str) -> QuerySet[Part]:
    if part_type_name == "resistor":
        return queryset.filter(resistor__isnull=False)
    if part_type_name == "capacitor":
        return queryset.filter(capacitor__isnull=False)
    if part_type_name == "microcontroller":
        return queryset.filter(microcontroller__isnull=False)
    if part_type_name == "regulator":
        return queryset.filter(regulator__isnull=False)
    if part_type_name == "inductor":
        return queryset.filter(inductor__isnull=False)
    if part_type_name == "connector":
        return queryset.filter(connector__isnull=False)
    return queryset.filter(
        resistor__isnull=True,
        capacitor__isnull=True,
        microcontroller__isnull=True,
        regulator__isnull=True,
        inductor__isnull=True,
        connector__isnull=True,
    )


def filter_parts(payload: Payload) -> list[Part]:
    reject_unknown(payload, (*[field.name for field in PART_FIELDS], "type"))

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

    filters = clean_payload(payload.without("type"), PART_FIELDS, partial=True)
    queryset = Part.objects.filter(**filters)

    if selected_type is not None:
        queryset = _filter_by_type(queryset, str(selected_type))

    return list(queryset.order_by("pn"))


@transaction.atomic
def update_part(pn: str, payload: Payload, *, partial: bool = True) -> Part:
    part = get_part(pn)
    cleaned = clean_part_payload(payload, partial=partial)

    if "pn" in cleaned and cleaned["pn"] != pn:
        raise ValidationError({"pn": ["pn in the payload must match the URL."]})

    for field, value in cleaned.items():
        setattr(part, field, value)

    full_clean(part)
    part.save()
    return part


@transaction.atomic
def delete_part(pn: str) -> None:
    get_part(pn)

    Part.objects.filter(pk=pn).delete()
