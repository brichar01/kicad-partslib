from django.db import models

from parts.models.part import Part
from parts.validators.capacitor import (
    capacitance_f_validator,
    capacitance_tolerance_pc_validator,
    dielectric_validator,
    voltage_v_validator,
)


class Capacitor(Part):
    """A capacitor is a part with capacitance-specific attributes."""

    capacitance_f = models.FloatField(
        null=True,
        blank=True,
        verbose_name="capacitance (F)",
        validators=[capacitance_f_validator],
    )
    voltage_v = models.FloatField(
        null=True,
        blank=True,
        verbose_name="voltage (V)",
        validators=[voltage_v_validator],
    )
    tolerance_pc = models.FloatField(
        null=True,
        blank=True,
        verbose_name="tolerance (%)",
        validators=[capacitance_tolerance_pc_validator],
    )
    dielectric = models.CharField(
        max_length=20,
        blank=True,
        help_text="X5R, X7R, C0G, ...",
        validators=[dielectric_validator],
    )
    series = models.CharField(
        max_length=100,
        blank=True,
        help_text="Manufacturer series",
    )

    def __str__(self) -> str:
        return self.pn
