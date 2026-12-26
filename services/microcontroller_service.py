"""Queries and CRUD for microcontrollers.

Payloads use the model field names, except ``peripherals``, which is an array
of peripheral entries.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import asdict, dataclass

from django.db import transaction

from parts.models import Microcontroller, Part
from parts.validators.microcontroller import (
    clean_peripherals,
    gpio_count_validator,
    processor_count_validator,
    program_memory_kb_validator,
    ram_kb_validator,
    speed_mhz_validator,
    uart_count_validator,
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
    array,
    choice,
    clean_filter,
    clean_payload,
    full_clean,
    json_object,
    number,
    optional_text,
    text,
    whole_number,
)

MICROCONTROLLER_FIELDS = (
    Field("pn", text(), required=True),
    Field("mfn", text(), required=True),
    Field("mfn_pn", text(), required=True),
    Field("datasheet", text(), required=True),
    Field("notes", optional_text()),
    Field("rule", choice(*RULES)),
    Field("constraints", json_object(constraints_validator)),
    Field("schematic", text(schematic_validator), required=True),
    Field("footprint", text(footprint_validator), required=True),
    Field("processor", text(), required=True),
    Field("oscillator", text(), required=True),
    Field("package", text(), required=True),
    Field("source", optional_text()),
    Field("processor_count", whole_number(processor_count_validator), required=True),
    Field("uart_count", whole_number(uart_count_validator), required=True),
    Field("gpio_count", whole_number(gpio_count_validator), required=True),
    Field("speed_mhz", number(speed_mhz_validator), required=True),
    Field(
        "program_memory_kb",
        number(program_memory_kb_validator),
        required=True,
    ),
    Field("ram_kb", number(ram_kb_validator), required=True),
    Field("peripherals", array(clean_peripherals)),
)


@dataclass(frozen=True)
class MicrocontrollerResponse:
    pn: str
    mfn: str
    mfn_pn: str
    processor: str
    processor_count: int | None
    speed_mhz: float | None
    program_memory_kb: float | None
    ram_kb: float | None
    uart_count: int | None
    gpio_count: int | None
    peripherals: list[dict[str, object]]
    oscillator: str
    package: str
    datasheet: str
    description: str
    notes: str
    rule: str
    constraints: dict[str, object]
    schematic: str
    footprint: str
    source: str


def microcontroller_response(
    microcontroller: Microcontroller,
) -> MicrocontrollerResponse:
    return MicrocontrollerResponse(
        pn=microcontroller.pn,
        mfn=microcontroller.mfn,
        mfn_pn=microcontroller.mfn_pn,
        processor=microcontroller.processor,
        processor_count=microcontroller.processor_count,
        speed_mhz=microcontroller.speed_mhz,
        program_memory_kb=microcontroller.program_memory_kb,
        ram_kb=microcontroller.ram_kb,
        uart_count=microcontroller.uart_count,
        gpio_count=microcontroller.gpio_count,
        peripherals=microcontroller.peripherals,
        oscillator=microcontroller.oscillator,
        package=microcontroller.package,
        datasheet=microcontroller.datasheet,
        description=microcontroller.description(),
        notes=microcontroller.notes,
        rule=microcontroller.rule,
        constraints=microcontroller.constraints,
        schematic=microcontroller.schematic,
        footprint=microcontroller.footprint,
        source=microcontroller.source,
    )


def microcontroller_data(microcontroller: Microcontroller) -> dict[str, object]:
    return asdict(microcontroller_response(microcontroller))


@transaction.atomic
def create_microcontroller(payload: Payload) -> Microcontroller:
    microcontroller = Microcontroller(
        **clean_payload(payload, MICROCONTROLLER_FIELDS, partial=False)
    )

    full_clean(microcontroller)
    microcontroller.save()
    return microcontroller


def get_microcontroller(pn: str) -> Microcontroller:
    return Microcontroller.objects.get(pk=pn)


def list_microcontrollers(
    filters: Mapping[str, object] | None = None,
) -> list[Microcontroller]:
    return list(Microcontroller.objects.filter(**(filters or {})).order_by("pn"))


def filter_microcontrollers(payload: Payload) -> list[Microcontroller]:
    filters = clean_filter(payload, MICROCONTROLLER_FIELDS)
    return list(Microcontroller.objects.filter(**filters).order_by("pn"))


@transaction.atomic
def update_microcontroller(
    pn: str, payload: Payload, *, partial: bool = True
) -> Microcontroller:
    microcontroller = get_microcontroller(pn)

    cleaned = clean_payload(payload, MICROCONTROLLER_FIELDS, partial=partial)
    for field, value in cleaned.items():
        setattr(microcontroller, field, value)

    full_clean(microcontroller)
    microcontroller.save()
    return microcontroller


@transaction.atomic
def delete_microcontroller(pn: str) -> None:
    get_microcontroller(pn)

    Microcontroller.objects.filter(pk=pn).delete()
    Part.objects.filter(pk=pn).delete()
