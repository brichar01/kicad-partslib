from django.db import models

from parts.descriptions import describe_microcontroller
from parts.models.part import Part
from parts.validators.microcontroller import (
    gpio_count_validator,
    oscillator_validator,
    package_validator,
    peripherals_validator,
    processor_count_validator,
    processor_validator,
    program_memory_kb_validator,
    ram_kb_validator,
    speed_mhz_validator,
    uart_count_validator,
)


class Microcontroller(Part):
    """A microcontroller is a part with processor-specific attributes."""

    processor = models.CharField(
        max_length=100,
        blank=True,
        help_text="Processor core, e.g. ARM Cortex-M33",
        validators=[processor_validator],
    )
    processor_count = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        verbose_name="processors",
        validators=[processor_count_validator],
    )
    speed_mhz = models.FloatField(
        null=True,
        blank=True,
        verbose_name="speed (MHz)",
        validators=[speed_mhz_validator],
    )
    program_memory_kb = models.FloatField(
        null=True,
        blank=True,
        verbose_name="program memory (KB)",
        validators=[program_memory_kb_validator],
    )
    ram_kb = models.FloatField(
        null=True,
        blank=True,
        verbose_name="RAM (KB)",
        validators=[ram_kb_validator],
    )
    uart_count = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        verbose_name="UARTs",
        validators=[uart_count_validator],
    )
    gpio_count = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        verbose_name="GPIO pins",
        validators=[gpio_count_validator],
    )
    oscillator = models.CharField(
        max_length=50,
        blank=True,
        help_text="internal RC, external crystal, ...",
        validators=[oscillator_validator],
    )
    package = models.CharField(
        max_length=100,
        blank=True,
        help_text="LQFP-64, QFN-48, ...",
        validators=[package_validator],
    )
    peripherals = models.JSONField(
        default=list,
        blank=True,
        help_text="Peripheral array: ADC and DAC entries carry precision_bits",
        validators=[peripherals_validator],
    )

    def description(self) -> str:
        return describe_microcontroller(self)

    def __str__(self) -> str:
        return self.pn
