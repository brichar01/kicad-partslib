from django.db import models

from parts.descriptions import describe_resistor
from parts.models.part import Part
from parts.validators.resistor import (
    construction_validator,
    package_validator,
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
    package = models.CharField(
        max_length=100,
        blank=True,
        help_text="Imperial case code, e.g. 0402",
        validators=[package_validator],
    )
    construction = models.CharField(
        max_length=20,
        default="THICK_FILM",
        help_text="THICK_FILM, THIN_FILM, CURRENT_SENSE, ANTI_SURGE, ...",
        validators=[construction_validator],
    )

    def description(self) -> str:
        return describe_resistor(self)

    def __str__(self) -> str:
        return self.pn
