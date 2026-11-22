"""Model definitions for the parts app, split by model type."""

from parts.models.part import Part
from parts.models.resistor import Resistor

__all__ = ["Part", "Resistor"]
