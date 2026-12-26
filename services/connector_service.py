"""Queries and CRUD for connectors.

Payloads use the model field names. ``pitch_mm`` is in millimetres, currents
in amps, voltages in volts and temperatures in degrees Celsius; ``family``,
``mounting`` and ``orientation`` are upper-cased and checked against the house
vocabularies.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import asdict, dataclass

from django.db import transaction

from parts.models import Connector, Part
from parts.validators.connector import (
    awg_validator,
    current_a_validator,
    family_validator,
    ip_rating_validator,
    levels_validator,
    mating_cycles_validator,
    mounting_validator,
    orientation_validator,
    package_validator,
    pitch_mm_validator,
    positions_validator,
    rows_validator,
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
    flag,
    full_clean,
    json_object,
    number,
    optional_text,
    required_upper_text,
    text,
    upper_text,
    whole_number,
)

CONNECTOR_FIELDS = (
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
    Field("family", required_upper_text(family_validator), required=True),
    Field("positions", whole_number(positions_validator), required=True),
    Field("rows", whole_number(rows_validator)),
    Field("levels", whole_number(levels_validator)),
    Field("pitch_mm", number(pitch_mm_validator)),
    Field("mounting", upper_text(mounting_validator)),
    Field("orientation", upper_text(orientation_validator)),
    Field("current_a", number(current_a_validator)),
    Field("voltage_v", number(voltage_v_validator)),
    Field("contact_finish", optional_text()),
    Field("mating_cycles", whole_number(mating_cycles_validator)),
    Field("operating_temperature_min_c", number(temperature_c_validator)),
    Field("operating_temperature_max_c", number(temperature_c_validator)),
    Field("wire_gauge_min_awg", whole_number(awg_validator)),
    Field("wire_gauge_max_awg", whole_number(awg_validator)),
    Field("wire_termination", optional_text()),
    Field("locking", optional_text()),
    Field("shielded", flag()),
    Field("ip_rating", upper_text(ip_rating_validator)),
    Field("series", optional_text()),
    Field("package", optional_text(package_validator)),
    Field("mating_pn", optional_text()),
)


@dataclass(frozen=True)
class ConnectorResponse:
    pn: str
    mfn: str
    mfn_pn: str
    family: str
    positions: int
    rows: int
    levels: int
    pitch_mm: float | None
    mounting: str
    orientation: str
    current_a: float | None
    voltage_v: float | None
    contact_finish: str
    mating_cycles: int | None
    operating_temperature_min_c: float | None
    operating_temperature_max_c: float | None
    wire_gauge_min_awg: int | None
    wire_gauge_max_awg: int | None
    wire_termination: str
    locking: str
    shielded: bool
    ip_rating: str
    series: str
    package: str
    mating_pn: str
    datasheet: str
    description: str
    notes: str
    rule: str
    constraints: dict[str, object]
    schematic: str
    footprint: str
    source: str


def connector_response(connector: Connector) -> ConnectorResponse:
    return ConnectorResponse(
        pn=connector.pn,
        mfn=connector.mfn,
        mfn_pn=connector.mfn_pn,
        family=connector.family,
        positions=connector.positions,
        rows=connector.rows,
        levels=connector.levels,
        pitch_mm=connector.pitch_mm,
        mounting=connector.mounting,
        orientation=connector.orientation,
        current_a=connector.current_a,
        voltage_v=connector.voltage_v,
        contact_finish=connector.contact_finish,
        mating_cycles=connector.mating_cycles,
        operating_temperature_min_c=connector.operating_temperature_min_c,
        operating_temperature_max_c=connector.operating_temperature_max_c,
        wire_gauge_min_awg=connector.wire_gauge_min_awg,
        wire_gauge_max_awg=connector.wire_gauge_max_awg,
        wire_termination=connector.wire_termination,
        locking=connector.locking,
        shielded=connector.shielded,
        ip_rating=connector.ip_rating,
        series=connector.series,
        package=connector.package,
        mating_pn=connector.mating_pn,
        datasheet=connector.datasheet,
        description=connector.description(),
        notes=connector.notes,
        rule=connector.rule,
        constraints=connector.constraints,
        schematic=connector.schematic,
        footprint=connector.footprint,
        source=connector.source,
    )


def connector_data(connector: Connector) -> dict[str, object]:
    return asdict(connector_response(connector))


@transaction.atomic
def create_connector(payload: Payload) -> Connector:
    connector = Connector(**clean_payload(payload, CONNECTOR_FIELDS, partial=False))

    full_clean(connector)
    connector.save()
    return connector


def get_connector(pn: str) -> Connector:
    return Connector.objects.get(pk=pn)


def list_connectors(filters: Mapping[str, object] | None = None) -> list[Connector]:
    return list(Connector.objects.filter(**(filters or {})).order_by("pn"))


def filter_connectors(payload: Payload) -> list[Connector]:
    filters = clean_filter(payload, CONNECTOR_FIELDS)
    return list(Connector.objects.filter(**filters).order_by("pn"))


@transaction.atomic
def update_connector(pn: str, payload: Payload, *, partial: bool = True) -> Connector:
    connector = get_connector(pn)

    for field, value in clean_payload(
        payload, CONNECTOR_FIELDS, partial=partial
    ).items():
        setattr(connector, field, value)

    full_clean(connector)
    connector.save()
    return connector


@transaction.atomic
def delete_connector(pn: str) -> None:
    get_connector(pn)

    Connector.objects.filter(pk=pn).delete()
    Part.objects.filter(pk=pn).delete()
