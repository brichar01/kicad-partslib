from django.core.exceptions import ValidationError
from django.db import models

from parts.descriptions import describe_regulator
from parts.models.part import Part
from parts.validators.regulator import (
    current_a_validator,
    dropout_voltage_v_validator,
    efficiency_pc_validator,
    output_count_validator,
    package_validator,
    quiescent_current_a_validator,
    switching_frequency_hz_validator,
    topology_validator,
    voltage_v_validator,
)


class Regulator(Part):
    """A regulator is a part with power-conversion-specific attributes."""

    topology = models.CharField(
        max_length=20,
        blank=True,
        help_text="BUCK, BOOST, BUCK_BOOST, LDO, ...",
        validators=[topology_validator],
    )
    input_voltage_min_v = models.FloatField(
        null=True,
        blank=True,
        verbose_name="input voltage min (V)",
        validators=[voltage_v_validator],
    )
    input_voltage_max_v = models.FloatField(
        null=True,
        blank=True,
        verbose_name="input voltage max (V)",
        validators=[voltage_v_validator],
    )
    output_voltage_min_v = models.FloatField(
        null=True,
        blank=True,
        verbose_name="output voltage min (V)",
        validators=[voltage_v_validator],
    )
    output_voltage_max_v = models.FloatField(
        null=True,
        blank=True,
        verbose_name="output voltage max (V)",
        validators=[voltage_v_validator],
    )
    output_current_max_a = models.FloatField(
        null=True,
        blank=True,
        verbose_name="output current max (A)",
        validators=[current_a_validator],
    )
    quiescent_current_a = models.FloatField(
        null=True,
        blank=True,
        verbose_name="quiescent current (A)",
        validators=[quiescent_current_a_validator],
    )
    efficiency_pc = models.FloatField(
        null=True,
        blank=True,
        verbose_name="efficiency (%)",
        validators=[efficiency_pc_validator],
    )
    switching_frequency_hz = models.FloatField(
        null=True,
        blank=True,
        verbose_name="switching frequency (Hz)",
        validators=[switching_frequency_hz_validator],
    )
    dropout_voltage_v = models.FloatField(
        null=True,
        blank=True,
        verbose_name="dropout voltage (V)",
        validators=[dropout_voltage_v_validator],
    )
    output_count = models.PositiveSmallIntegerField(
        default=1,
        verbose_name="outputs",
        validators=[output_count_validator],
    )
    package = models.CharField(
        max_length=100,
        blank=True,
        help_text="SOT-23-5, QFN-16, ...",
        validators=[package_validator],
    )

    def clean(self) -> None:
        super().clean()
        errors: dict[str, list[str]] = {}

        if (
            self.input_voltage_min_v is not None
            and self.input_voltage_max_v is not None
            and self.input_voltage_max_v < self.input_voltage_min_v
        ):
            errors["input_voltage_max_v"] = [
                "input_voltage_max_v must be at least input_voltage_min_v."
            ]

        if (
            self.output_voltage_min_v is not None
            and self.output_voltage_max_v is not None
            and self.output_voltage_max_v < self.output_voltage_min_v
        ):
            errors["output_voltage_max_v"] = [
                "output_voltage_max_v must be at least output_voltage_min_v."
            ]

        if errors:
            raise ValidationError(errors)

    def description(self) -> str:
        return describe_regulator(self)

    def __str__(self) -> str:
        return self.pn
