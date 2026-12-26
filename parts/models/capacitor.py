from django.core.exceptions import ValidationError
from django.db import models

from parts.descriptions import describe_capacitor
from parts.models.part import Part
from parts.validators.capacitor import (
    capacitance_f_validator,
    capacitance_tolerance_pc_validator,
    dielectric_validator,
    endurance_hours_validator,
    esr_ohm_validator,
    height_mm_validator,
    package_validator,
    ripple_current_a_validator,
    temperature_c_validator,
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
    package = models.CharField(
        max_length=100,
        blank=True,
        help_text="0402, SMD 10 x 10.5 mm, ...",
        validators=[package_validator],
    )
    esr_ohm = models.FloatField(
        null=True,
        blank=True,
        verbose_name="ESR (Ω)",
        validators=[esr_ohm_validator],
    )
    height_mm = models.FloatField(
        null=True,
        blank=True,
        verbose_name="body height (mm)",
        validators=[height_mm_validator],
    )
    ripple_current_a = models.FloatField(
        null=True,
        blank=True,
        verbose_name="ripple current (A)",
        validators=[ripple_current_a_validator],
    )
    endurance_hours = models.PositiveIntegerField(
        null=True,
        blank=True,
        verbose_name="endurance (h)",
        validators=[endurance_hours_validator],
    )
    operating_temperature_min_c = models.FloatField(
        null=True,
        blank=True,
        verbose_name="operating temperature min (°C)",
        validators=[temperature_c_validator],
    )
    operating_temperature_max_c = models.FloatField(
        null=True,
        blank=True,
        verbose_name="operating temperature max (°C)",
        validators=[temperature_c_validator],
    )

    def clean(self) -> None:
        super().clean()
        errors: dict[str, list[str]] = {}

        if (
            self.operating_temperature_min_c is not None
            and self.operating_temperature_max_c is not None
            and self.operating_temperature_max_c < self.operating_temperature_min_c
        ):
            errors["operating_temperature_max_c"] = [
                (
                    "operating_temperature_max_c must be at least "
                    "operating_temperature_min_c."
                )
            ]

        if errors:
            raise ValidationError(errors)

    def description(self) -> str:
        return describe_capacitor(self)

    def __str__(self) -> str:
        return self.pn
