"""Queries and CRUD for regulators.

Payloads use the model field names. Voltages are in volts, currents in amps,
efficiency in percent and switching frequency in hertz.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import asdict, dataclass

from django.db import transaction

from parts.models import Part, Regulator
from parts.validators.part import (
    RULES,
    constraints_validator,
    footprint_validator,
    schematic_validator,
)
from parts.validators.regulator import (
    current_a_validator,
    dropout_voltage_v_validator,
    efficiency_pc_validator,
    output_count_validator,
    package_validator,
    quiescent_current_a_validator,
    switching_frequency_hz_validator,
    topology_validator,
    voltage_v_validator,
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
    required_upper_text,
    text,
    whole_number,
)

REGULATOR_FIELDS = (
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
    Field("topology", required_upper_text(topology_validator), required=True),
    Field("input_voltage_min_v", number(voltage_v_validator), required=True),
    Field("input_voltage_max_v", number(voltage_v_validator), required=True),
    Field("output_voltage_min_v", number(voltage_v_validator), required=True),
    Field("output_voltage_max_v", number(voltage_v_validator), required=True),
    Field("output_current_max_a", number(current_a_validator), required=True),
    Field("quiescent_current_a", number(quiescent_current_a_validator)),
    Field("efficiency_pc", number(efficiency_pc_validator)),
    Field("switching_frequency_hz", number(switching_frequency_hz_validator)),
    Field("dropout_voltage_v", number(dropout_voltage_v_validator)),
    Field("output_count", whole_number(output_count_validator)),
    Field("package", text(package_validator), required=True),
)


@dataclass(frozen=True)
class RegulatorResponse:
    pn: str
    mfn: str
    mfn_pn: str
    topology: str
    input_voltage_min_v: float | None
    input_voltage_max_v: float | None
    output_voltage_min_v: float | None
    output_voltage_max_v: float | None
    output_current_max_a: float | None
    quiescent_current_a: float | None
    efficiency_pc: float | None
    switching_frequency_hz: float | None
    dropout_voltage_v: float | None
    output_count: int
    package: str
    datasheet: str
    description: str
    notes: str
    rule: str
    constraints: dict[str, object]
    schematic: str
    footprint: str
    source: str


def regulator_response(regulator: Regulator) -> RegulatorResponse:
    return RegulatorResponse(
        pn=regulator.pn,
        mfn=regulator.mfn,
        mfn_pn=regulator.mfn_pn,
        topology=regulator.topology,
        input_voltage_min_v=regulator.input_voltage_min_v,
        input_voltage_max_v=regulator.input_voltage_max_v,
        output_voltage_min_v=regulator.output_voltage_min_v,
        output_voltage_max_v=regulator.output_voltage_max_v,
        output_current_max_a=regulator.output_current_max_a,
        quiescent_current_a=regulator.quiescent_current_a,
        efficiency_pc=regulator.efficiency_pc,
        switching_frequency_hz=regulator.switching_frequency_hz,
        dropout_voltage_v=regulator.dropout_voltage_v,
        output_count=regulator.output_count,
        package=regulator.package,
        datasheet=regulator.datasheet,
        description=regulator.description(),
        notes=regulator.notes,
        rule=regulator.rule,
        constraints=regulator.constraints,
        schematic=regulator.schematic,
        footprint=regulator.footprint,
        source=regulator.source,
    )


def regulator_data(regulator: Regulator) -> dict[str, object]:
    return asdict(regulator_response(regulator))


@transaction.atomic
def create_regulator(payload: Payload) -> Regulator:
    regulator = Regulator(**clean_payload(payload, REGULATOR_FIELDS, partial=False))

    full_clean(regulator)
    regulator.save()
    return regulator


def get_regulator(pn: str) -> Regulator:
    return Regulator.objects.get(pk=pn)


def list_regulators(filters: Mapping[str, object] | None = None) -> list[Regulator]:
    return list(Regulator.objects.filter(**(filters or {})).order_by("pn"))


def filter_regulators(payload: Payload) -> list[Regulator]:
    filters = clean_filter(payload, REGULATOR_FIELDS)
    return list(Regulator.objects.filter(**filters).order_by("pn"))


@transaction.atomic
def update_regulator(pn: str, payload: Payload, *, partial: bool = True) -> Regulator:
    regulator = get_regulator(pn)

    for field, value in clean_payload(
        payload, REGULATOR_FIELDS, partial=partial
    ).items():
        setattr(regulator, field, value)

    full_clean(regulator)
    regulator.save()
    return regulator


@transaction.atomic
def delete_regulator(pn: str) -> None:
    get_regulator(pn)

    Regulator.objects.filter(pk=pn).delete()
    Part.objects.filter(pk=pn).delete()
