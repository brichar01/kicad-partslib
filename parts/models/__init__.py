"""Model definitions for the parts app, split by model type."""

from parts.models.capacitor import Capacitor
from parts.models.connector import Connector
from parts.models.inductor import Inductor
from parts.models.microcontroller import Microcontroller
from parts.models.part import Part
from parts.models.regulator import Regulator
from parts.models.resistor import Resistor

__all__ = [
    "Capacitor",
    "Connector",
    "Inductor",
    "Microcontroller",
    "Part",
    "Regulator",
    "Resistor",
]
