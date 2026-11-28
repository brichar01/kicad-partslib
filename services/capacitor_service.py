"""Queries and CRUD for capacitors.

Payloads use the model field names, except ``capacitance_f``, which accepts a
capacitor string such as ``"100n"`` (the ``value`` key is an alias) and is
stored in farads.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import asdict, dataclass

from django.db import transaction

from parts.models import Capacitor, Part
from parts.validators.capacitor import (
    capacitance_f_validator,
    capacitance_tolerance_pc_validator,
    dielectric_validator,
    parse_capacitance,
    voltage_v_validator,
)
from parts.validators.part import footprint_validator, schematic_validator
from services.payloads import (
    Field,
    Payload,
    clean_filter,
    clean_payload,
    full_clean,
    number,
    optional_text,
    parsed_or_number,
    text,
    upper_text,
)

CAPACITOR_FIELDS = (
    Field("pn", text(), required=True),
    Field("mfn", text(), required=True),
    Field("mfn_pn", text(), required=True),
    Field("datasheet", text(), required=True),
    Field("description", text(), required=True),
    Field("schematic", text(schematic_validator), required=True),
    Field("footprint", optional_text(footprint_validator)),
    Field("source", optional_text()),
    Field("dielectric", upper_text(dielectric_validator)),
    Field("series", optional_text()),
    Field(
        "capacitance_f",
        parsed_or_number(parse_capacitance, capacitance_f_validator),
        aliases=("value",),
    ),
    Field("voltage_v", number(voltage_v_validator), required=True),
    Field(
        "tolerance_pc",
        number(capacitance_tolerance_pc_validator),
        required=True,
    ),
)


@dataclass(frozen=True)
class CapacitorResponse:
    pn: str
    mfn: str
    mfn_pn: str
    capacitance_f: float | None
    voltage_v: float | None
    tolerance_pc: float | None
    dielectric: str
    series: str
    datasheet: str
    description: str
    schematic: str
    footprint: str
    source: str


def capacitor_response(capacitor: Capacitor) -> CapacitorResponse:
    return CapacitorResponse(
        pn=capacitor.pn,
        mfn=capacitor.mfn,
        mfn_pn=capacitor.mfn_pn,
        capacitance_f=capacitor.capacitance_f,
        voltage_v=capacitor.voltage_v,
        tolerance_pc=capacitor.tolerance_pc,
        dielectric=capacitor.dielectric,
        series=capacitor.series,
        datasheet=capacitor.datasheet,
        description=capacitor.description,
        schematic=capacitor.schematic,
        footprint=capacitor.footprint,
        source=capacitor.source,
    )


def capacitor_data(capacitor: Capacitor) -> dict[str, object]:
    return asdict(capacitor_response(capacitor))


@transaction.atomic
def create_capacitor(payload: Payload) -> Capacitor:
    capacitor = Capacitor(**clean_payload(payload, CAPACITOR_FIELDS, partial=False))

    full_clean(capacitor)
    capacitor.save()
    return capacitor


def get_capacitor(pn: str) -> Capacitor:
    return Capacitor.objects.get(pk=pn)


def list_capacitors(filters: Mapping[str, object] | None = None) -> list[Capacitor]:
    return list(Capacitor.objects.filter(**(filters or {})).order_by("pn"))


def filter_capacitors(payload: Payload) -> list[Capacitor]:
    filters = clean_filter(payload, CAPACITOR_FIELDS)
    return list(Capacitor.objects.filter(**filters).order_by("pn"))


@transaction.atomic
def update_capacitor(pn: str, payload: Payload, *, partial: bool = True) -> Capacitor:
    capacitor = get_capacitor(pn)

    for field, value in clean_payload(
        payload, CAPACITOR_FIELDS, partial=partial
    ).items():
        setattr(capacitor, field, value)

    full_clean(capacitor)
    capacitor.save()
    return capacitor


@transaction.atomic
def delete_capacitor(pn: str) -> None:
    get_capacitor(pn)

    Capacitor.objects.filter(pk=pn).delete()
    Part.objects.filter(pk=pn).delete()
