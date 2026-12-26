"""The catalogue resources exposed over HTTP, as one table.

Every resource is a part with its own child table; the views, the URL
patterns and the MCP tools all derive from this description.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import cast

from parts.models import (
    Capacitor,
    Connector,
    Inductor,
    Microcontroller,
    Part,
    Regulator,
    Resistor,
)
from services import (
    capacitor_service,
    connector_service,
    inductor_service,
    microcontroller_service,
    part_service,
    regulator_service,
    resistor_service,
)
from services.payloads import Field, Payload


@dataclass(frozen=True)
class Resource:
    """One catalogue resource and the service calls behind it."""

    name: str
    key: str
    list_key: str
    missing: type[Exception]
    fields: tuple[Field, ...]
    response: type
    create: Callable[[Payload], object]
    list: Callable[[], Sequence[object]]
    filter: Callable[[Payload], Sequence[object]]
    get: Callable[[str], object]
    update: Callable[[str, Payload, bool], object]
    delete: Callable[[str], None]
    serialise: Callable[[object], dict[str, object]]


RESISTOR = Resource(
    name="resistor",
    key="resistor",
    list_key="resistors",
    missing=Resistor.DoesNotExist,
    fields=resistor_service.RESISTOR_FIELDS,
    response=resistor_service.ResistorResponse,
    create=resistor_service.create_resistor,
    list=resistor_service.list_resistors,
    filter=resistor_service.filter_resistors,
    get=resistor_service.get_resistor,
    update=lambda pn, payload, partial: resistor_service.update_resistor(
        pn, payload, partial=partial
    ),
    delete=resistor_service.delete_resistor,
    serialise=lambda model: resistor_service.resistor_data(cast(Resistor, model)),
)

CAPACITOR = Resource(
    name="capacitor",
    key="capacitor",
    list_key="capacitors",
    missing=Capacitor.DoesNotExist,
    fields=capacitor_service.CAPACITOR_FIELDS,
    response=capacitor_service.CapacitorResponse,
    create=capacitor_service.create_capacitor,
    list=capacitor_service.list_capacitors,
    filter=capacitor_service.filter_capacitors,
    get=capacitor_service.get_capacitor,
    update=lambda pn, payload, partial: capacitor_service.update_capacitor(
        pn, payload, partial=partial
    ),
    delete=capacitor_service.delete_capacitor,
    serialise=lambda model: capacitor_service.capacitor_data(cast(Capacitor, model)),
)

MICROCONTROLLER = Resource(
    name="microcontroller",
    key="microcontroller",
    list_key="microcontrollers",
    missing=Microcontroller.DoesNotExist,
    fields=microcontroller_service.MICROCONTROLLER_FIELDS,
    response=microcontroller_service.MicrocontrollerResponse,
    create=microcontroller_service.create_microcontroller,
    list=microcontroller_service.list_microcontrollers,
    filter=microcontroller_service.filter_microcontrollers,
    get=microcontroller_service.get_microcontroller,
    update=lambda pn, payload, partial: microcontroller_service.update_microcontroller(
        pn, payload, partial=partial
    ),
    delete=microcontroller_service.delete_microcontroller,
    serialise=lambda model: microcontroller_service.microcontroller_data(
        cast(Microcontroller, model)
    ),
)

REGULATOR = Resource(
    name="regulator",
    key="regulator",
    list_key="regulators",
    missing=Regulator.DoesNotExist,
    fields=regulator_service.REGULATOR_FIELDS,
    response=regulator_service.RegulatorResponse,
    create=regulator_service.create_regulator,
    list=regulator_service.list_regulators,
    filter=regulator_service.filter_regulators,
    get=regulator_service.get_regulator,
    update=lambda pn, payload, partial: regulator_service.update_regulator(
        pn, payload, partial=partial
    ),
    delete=regulator_service.delete_regulator,
    serialise=lambda model: regulator_service.regulator_data(cast(Regulator, model)),
)

INDUCTOR = Resource(
    name="inductor",
    key="inductor",
    list_key="inductors",
    missing=Inductor.DoesNotExist,
    fields=inductor_service.INDUCTOR_FIELDS,
    response=inductor_service.InductorResponse,
    create=inductor_service.create_inductor,
    list=inductor_service.list_inductors,
    filter=inductor_service.filter_inductors,
    get=inductor_service.get_inductor,
    update=lambda pn, payload, partial: inductor_service.update_inductor(
        pn, payload, partial=partial
    ),
    delete=inductor_service.delete_inductor,
    serialise=lambda model: inductor_service.inductor_data(cast(Inductor, model)),
)

CONNECTOR = Resource(
    name="connector",
    key="connector",
    list_key="connectors",
    missing=Connector.DoesNotExist,
    fields=connector_service.CONNECTOR_FIELDS,
    response=connector_service.ConnectorResponse,
    create=connector_service.create_connector,
    list=connector_service.list_connectors,
    filter=connector_service.filter_connectors,
    get=connector_service.get_connector,
    update=lambda pn, payload, partial: connector_service.update_connector(
        pn, payload, partial=partial
    ),
    delete=connector_service.delete_connector,
    serialise=lambda model: connector_service.connector_data(cast(Connector, model)),
)

PART = Resource(
    name="part",
    key="part",
    list_key="parts",
    missing=Part.DoesNotExist,
    fields=part_service.PART_FIELDS,
    response=part_service.PartResponse,
    create=part_service.create_part,
    list=part_service.list_parts,
    filter=part_service.filter_parts,
    get=part_service.get_part,
    update=lambda pn, payload, partial: part_service.update_part(
        pn, payload, partial=partial
    ),
    delete=part_service.delete_part,
    serialise=lambda model: part_service.part_data(cast(Part, model)),
)

RESOURCES = (RESISTOR, CAPACITOR, MICROCONTROLLER, REGULATOR, INDUCTOR, CONNECTOR, PART)
