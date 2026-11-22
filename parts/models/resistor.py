from django.db import models

from parts.models.part import Part
from parts.validators.resistor import (
    power_w_validator,
    temperature_coef_ppm_validator,
    tolerance_pc_validator,
)


class Resistor(Part):
    """A resistor is a part with resistance-specific attributes."""

    power_w = models.FloatField(
        null=True,
        blank=True,
        verbose_name="power (W)",
        validators=[power_w_validator],
    )
    tolerance_pc = models.FloatField(
        null=True,
        blank=True,
        verbose_name="tolerance (%)",
        validators=[tolerance_pc_validator],
    )
    temperature_coef_ppm = models.FloatField(
        null=True,
        blank=True,
        verbose_name="tempco (ppm/K)",
        validators=[temperature_coef_ppm_validator],
    )

    def __str__(self) -> str:
        return self.pn
