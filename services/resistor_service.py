"""Queries and CRUD for resistors.

Payloads use the model field names, except ``value``, which accepts a resistor
string such as ``"10k"`` and is stored in ohms.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import asdict, dataclass

from django.db import transaction

from parts.models import Part, Resistor
from parts.validators.part import (
    RULES,
    constraints_validator,
    footprint_validator,
    schematic_validator,
)
from parts.validators.resistor import (
    CONSTRUCTIONS,
    format_resistance,
    package_validator,
    parse_resistance,
    power_w_validator,
    temperature_coef_ppm_validator,
    tolerance_pc_validator,
)
from services.payloads import (
    Field,
    Payload,
    choice,
    clean_filter,
    clean_payload,
    full_clean,
    json_object,
    number,
    optional_text,
    parsed,
    text,
)

RESISTOR_FIELDS = (
    Field("pn", text(), required=True),
    Field("mfn", text(), required=True),
    Field("mfn_pn", text(), required=True),
    Field("datasheet", text(), required=True),
    Field("notes", optional_text()),
    Field("rule", choice(*RULES)),
    Field("constraints", json_object(constraints_validator)),
    Field("schematic", text(schematic_validator), required=True),
    Field("footprint", text(footprint_validator), required=True),
    Field("source", optional_text()),
    Field(
        "value",
        parsed(parse_resistance, example="10k", format=format_resistance),
        required=True,
    ),
    Field("power_w", number(power_w_validator), required=True),
    Field("tolerance_pc", number(tolerance_pc_validator), required=True),
    Field(
        "temperature_coef_ppm", number(temperature_coef_ppm_validator), required=True
    ),
    Field("package", optional_text(package_validator)),
    Field("construction", choice(*CONSTRUCTIONS)),
)


@dataclass(frozen=True)
class ResistorResponse:
    pn: str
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
    power_w: float | None
    tolerance_pc: float | None
    temperature_coef_ppm: float | None
    package: str
    construction: str


def resistor_response(resistor: Resistor) -> ResistorResponse:
    return ResistorResponse(
        pn=resistor.pn,
        mfn=resistor.mfn,
        mfn_pn=resistor.mfn_pn,
        value=resistor.value,
        datasheet=resistor.datasheet,
        description=resistor.description(),
        notes=resistor.notes,
        rule=resistor.rule,
        constraints=resistor.constraints,
        schematic=resistor.schematic,
        footprint=resistor.footprint,
        source=resistor.source,
        power_w=resistor.power_w,
        tolerance_pc=resistor.tolerance_pc,
        temperature_coef_ppm=resistor.temperature_coef_ppm,
        package=resistor.package,
        construction=resistor.construction,
    )


def resistor_data(resistor: Resistor) -> dict[str, object]:
    return asdict(resistor_response(resistor))


def _default_rule(payload: Mapping[str, object]) -> str:
    """Only the general-purpose thick film chips are a spec, not a part."""
    construction = str(payload.get("construction", "THICK_FILM")).strip().upper()
    return "SPEC_OK" if construction == "THICK_FILM" else "LOCKED"


@transaction.atomic
def create_resistor(payload: Payload) -> Resistor:
    payload = payload.with_default("rule", _default_rule(payload))
    resistor = Resistor(**clean_payload(payload, RESISTOR_FIELDS, partial=False))

    full_clean(resistor)
    resistor.save()
    return resistor


def get_resistor(pn: str) -> Resistor:
    return Resistor.objects.get(pk=pn)


def list_resistors(filters: Mapping[str, object] | None = None) -> list[Resistor]:
    return list(Resistor.objects.filter(**(filters or {})).order_by("pn"))


def filter_resistors(payload: Payload) -> list[Resistor]:
    filters = clean_filter(payload, RESISTOR_FIELDS)
    return list(Resistor.objects.filter(**filters).order_by("pn"))


@transaction.atomic
def update_resistor(pn: str, payload: Payload, *, partial: bool = True) -> Resistor:
    resistor = get_resistor(pn)

    for field, value in clean_payload(
        payload, RESISTOR_FIELDS, partial=partial
    ).items():
        setattr(resistor, field, value)

    full_clean(resistor)
    resistor.save()
    return resistor


@transaction.atomic
def delete_resistor(pn: str) -> None:
    get_resistor(pn)

    Resistor.objects.filter(pk=pn).delete()
    Part.objects.filter(pk=pn).delete()
