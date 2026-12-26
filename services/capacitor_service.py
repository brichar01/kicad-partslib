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
    CERAMIC_DIELECTRICS,
    capacitance_f_validator,
    capacitance_tolerance_pc_validator,
    dielectric_validator,
    endurance_hours_validator,
    esr_ohm_validator,
    format_capacitance,
    height_mm_validator,
    package_validator,
    parse_capacitance,
    ripple_current_a_validator,
    temperature_c_validator,
    voltage_v_validator,
)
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
    clean_filter,
    clean_payload,
    full_clean,
    json_object,
    number,
    optional_text,
    parsed_or_number,
    text,
    upper_text,
    whole_number,
)

CAPACITOR_FIELDS = (
    Field("pn", text(), required=True),
    Field("mfn", text(), required=True),
    Field("mfn_pn", text(), required=True),
    Field("datasheet", text(), required=True),
    Field("notes", optional_text()),
    Field("rule", choice(*RULES)),
    Field("constraints", json_object(constraints_validator)),
    Field("schematic", text(schematic_validator), required=True),
    Field("footprint", optional_text(footprint_validator)),
    Field("source", optional_text()),
    Field("dielectric", upper_text(dielectric_validator)),
    Field("series", optional_text()),
    Field(
        "capacitance_f",
        parsed_or_number(
            parse_capacitance,
            capacitance_f_validator,
            format=format_capacitance,
        ),
        aliases=("value",),
    ),
    Field("voltage_v", number(voltage_v_validator), required=True),
    Field(
        "tolerance_pc",
        number(capacitance_tolerance_pc_validator),
        required=True,
    ),
    Field("package", optional_text(package_validator)),
    Field("esr_ohm", number(esr_ohm_validator)),
    Field("height_mm", number(height_mm_validator)),
    Field("ripple_current_a", number(ripple_current_a_validator)),
    Field("endurance_hours", whole_number(endurance_hours_validator)),
    Field("operating_temperature_min_c", number(temperature_c_validator)),
    Field("operating_temperature_max_c", number(temperature_c_validator)),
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
    package: str
    esr_ohm: float | None
    height_mm: float | None
    ripple_current_a: float | None
    endurance_hours: int | None
    operating_temperature_min_c: float | None
    operating_temperature_max_c: float | None
    datasheet: str
    description: str
    notes: str
    rule: str
    constraints: dict[str, object]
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
        package=capacitor.package,
        esr_ohm=capacitor.esr_ohm,
        height_mm=capacitor.height_mm,
        ripple_current_a=capacitor.ripple_current_a,
        endurance_hours=capacitor.endurance_hours,
        operating_temperature_min_c=capacitor.operating_temperature_min_c,
        operating_temperature_max_c=capacitor.operating_temperature_max_c,
        datasheet=capacitor.datasheet,
        description=capacitor.description(),
        notes=capacitor.notes,
        rule=capacitor.rule,
        constraints=capacitor.constraints,
        schematic=capacitor.schematic,
        footprint=capacitor.footprint,
        source=capacitor.source,
    )


def capacitor_data(capacitor: Capacitor) -> dict[str, object]:
    return asdict(capacitor_response(capacitor))


def _default_rule(payload: Mapping[str, object]) -> str:
    """Ceramics are a spec; electrolytics and tantalums are a part."""
    dielectric = str(payload.get("dielectric", "")).strip().upper()
    return "SPEC_OK" if dielectric in CERAMIC_DIELECTRICS else "LOCKED"


@transaction.atomic
def create_capacitor(payload: Payload) -> Capacitor:
    payload = payload.with_default("rule", _default_rule(payload))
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
