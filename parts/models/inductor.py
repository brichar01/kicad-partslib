from django.core.exceptions import ValidationError
from django.db import models

from parts.descriptions import describe_inductor
from parts.models.part import Part
from parts.validators.inductor import (
    current_a_validator,
    dcr_ohm_validator,
    frequency_hz_validator,
    inductance_h_validator,
    package_validator,
    temperature_c_validator,
    terminal_count_validator,
    tolerance_pc_validator,
)


class Inductor(Part):
    """An inductor is a part with inductance-specific attributes."""

    inductance_h = models.FloatField(
        verbose_name="inductance (H)",
        validators=[inductance_h_validator],
    )
    tolerance_pc = models.FloatField(
        verbose_name="tolerance (%)",
        validators=[tolerance_pc_validator],
    )
    current_rated_a = models.FloatField(
        verbose_name="rated current (A)",
        validators=[current_a_validator],
    )
    current_saturation_a = models.FloatField(
        null=True,
        blank=True,
        verbose_name="saturation current (A)",
        validators=[current_a_validator],
    )
    current_temp_rise_a = models.FloatField(
        null=True,
        blank=True,
        verbose_name="temperature rise current (A)",
        validators=[current_a_validator],
    )
    dcr_ohm = models.FloatField(
        null=True,
        blank=True,
        verbose_name="DC resistance (Ω)",
        validators=[dcr_ohm_validator],
    )
    self_resonant_frequency_hz = models.FloatField(
        null=True,
        blank=True,
        verbose_name="self-resonant frequency (Hz)",
        validators=[frequency_hz_validator],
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
    terminal_count = models.PositiveSmallIntegerField(
        default=2,
        verbose_name="terminals",
        validators=[terminal_count_validator],
    )
    package = models.CharField(
        max_length=100,
        blank=True,
        help_text="SMD 4.0 x 4.0 x 1.8 mm, ...",
        validators=[package_validator],
    )
    series = models.CharField(
        max_length=100,
        blank=True,
        help_text="Manufacturer series",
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
        return describe_inductor(self)

    def __str__(self) -> str:
        return self.pn
