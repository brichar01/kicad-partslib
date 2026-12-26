"""Queries and CRUD for inductors.

Payloads use the model field names, except ``inductance_h``, which accepts a
value string such as ``"2.2u"`` (the ``value`` key is an alias) and is stored
in henries. Currents are in amps, DC resistance in ohms, frequencies in hertz
and temperatures in degrees Celsius.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import asdict, dataclass

from django.db import transaction

from parts.models import Inductor, Part
from parts.validators.inductor import (
    current_a_validator,
    dcr_ohm_validator,
    format_inductance,
    frequency_hz_validator,
    inductance_h_validator,
    package_validator,
    parse_inductance,
    temperature_c_validator,
    terminal_count_validator,
    tolerance_pc_validator,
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
    whole_number,
)

INDUCTOR_FIELDS = (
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
    Field(
        "inductance_h",
        parsed_or_number(
            parse_inductance,
            inductance_h_validator,
            example="2.2u",
            format=format_inductance,
        ),
        aliases=("value",),
        required=True,
    ),
    Field("tolerance_pc", number(tolerance_pc_validator), required=True),
    Field("current_rated_a", number(current_a_validator), required=True),
    Field("current_saturation_a", number(current_a_validator)),
    Field("current_temp_rise_a", number(current_a_validator)),
    Field("dcr_ohm", number(dcr_ohm_validator)),
    Field("self_resonant_frequency_hz", number(frequency_hz_validator)),
    Field("operating_temperature_min_c", number(temperature_c_validator)),
    Field("operating_temperature_max_c", number(temperature_c_validator)),
    Field("terminal_count", whole_number(terminal_count_validator)),
    Field("package", optional_text(package_validator)),
    Field("series", optional_text()),
)


@dataclass(frozen=True)
class InductorResponse:
    pn: str
    mfn: str
    mfn_pn: str
    inductance_h: float
    tolerance_pc: float
    current_rated_a: float
    current_saturation_a: float | None
    current_temp_rise_a: float | None
    dcr_ohm: float | None
    self_resonant_frequency_hz: float | None
    operating_temperature_min_c: float | None
    operating_temperature_max_c: float | None
    terminal_count: int
    package: str
    series: str
    datasheet: str
    description: str
    notes: str
    rule: str
    constraints: dict[str, object]
    schematic: str
    footprint: str
    source: str


def inductor_response(inductor: Inductor) -> InductorResponse:
    return InductorResponse(
        pn=inductor.pn,
        mfn=inductor.mfn,
        mfn_pn=inductor.mfn_pn,
        inductance_h=inductor.inductance_h,
        tolerance_pc=inductor.tolerance_pc,
        current_rated_a=inductor.current_rated_a,
        current_saturation_a=inductor.current_saturation_a,
        current_temp_rise_a=inductor.current_temp_rise_a,
        dcr_ohm=inductor.dcr_ohm,
        self_resonant_frequency_hz=inductor.self_resonant_frequency_hz,
        operating_temperature_min_c=inductor.operating_temperature_min_c,
        operating_temperature_max_c=inductor.operating_temperature_max_c,
        terminal_count=inductor.terminal_count,
        package=inductor.package,
        series=inductor.series,
        datasheet=inductor.datasheet,
        description=inductor.description(),
        notes=inductor.notes,
        rule=inductor.rule,
        constraints=inductor.constraints,
        schematic=inductor.schematic,
        footprint=inductor.footprint,
        source=inductor.source,
    )


def inductor_data(inductor: Inductor) -> dict[str, object]:
    return asdict(inductor_response(inductor))


@transaction.atomic
def create_inductor(payload: Payload) -> Inductor:
    inductor = Inductor(**clean_payload(payload, INDUCTOR_FIELDS, partial=False))

    full_clean(inductor)
    inductor.save()
    return inductor


def get_inductor(pn: str) -> Inductor:
    return Inductor.objects.get(pk=pn)


def list_inductors(filters: Mapping[str, object] | None = None) -> list[Inductor]:
    return list(Inductor.objects.filter(**(filters or {})).order_by("pn"))


def filter_inductors(payload: Payload) -> list[Inductor]:
    filters = clean_filter(payload, INDUCTOR_FIELDS)
    return list(Inductor.objects.filter(**filters).order_by("pn"))


@transaction.atomic
def update_inductor(pn: str, payload: Payload, *, partial: bool = True) -> Inductor:
    inductor = get_inductor(pn)

    for field, value in clean_payload(
        payload, INDUCTOR_FIELDS, partial=partial
    ).items():
        setattr(inductor, field, value)

    full_clean(inductor)
    inductor.save()
    return inductor


@transaction.atomic
def delete_inductor(pn: str) -> None:
    get_inductor(pn)

    Inductor.objects.filter(pk=pn).delete()
    Part.objects.filter(pk=pn).delete()
