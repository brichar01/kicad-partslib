from django.core.exceptions import ValidationError
from django.db import models

from parts.descriptions import describe_connector
from parts.models.part import Part
from parts.validators.connector import (
    awg_validator,
    current_a_validator,
    family_validator,
    ip_rating_validator,
    levels_validator,
    mating_cycles_validator,
    mounting_validator,
    orientation_validator,
    package_validator,
    pitch_mm_validator,
    positions_validator,
    rows_validator,
    temperature_c_validator,
    voltage_v_validator,
)


class Connector(Part):
    """A connector is a part with board-side connection attributes."""

    family = models.CharField(
        max_length=20,
        help_text="HEADER, SOCKET, TERMINAL_BLOCK, USB, ...",
        validators=[family_validator],
    )
    positions = models.PositiveSmallIntegerField(
        verbose_name="positions",
        validators=[positions_validator],
    )
    rows = models.PositiveSmallIntegerField(
        default=1,
        verbose_name="rows",
        validators=[rows_validator],
    )
    levels = models.PositiveSmallIntegerField(
        default=1,
        verbose_name="levels",
        validators=[levels_validator],
    )
    pitch_mm = models.FloatField(
        null=True,
        blank=True,
        verbose_name="pitch (mm)",
        validators=[pitch_mm_validator],
    )
    mounting = models.CharField(
        max_length=20,
        blank=True,
        help_text="THT, SMT, PANEL",
        validators=[mounting_validator],
    )
    orientation = models.CharField(
        max_length=20,
        blank=True,
        help_text="STRAIGHT, RIGHT_ANGLE",
        validators=[orientation_validator],
    )
    current_a = models.FloatField(
        null=True,
        blank=True,
        verbose_name="current per contact (A)",
        validators=[current_a_validator],
    )
    voltage_v = models.FloatField(
        null=True,
        blank=True,
        verbose_name="voltage (V)",
        validators=[voltage_v_validator],
    )
    contact_finish = models.CharField(
        max_length=50,
        blank=True,
        help_text="Gold, tin, ...",
    )
    mating_cycles = models.PositiveIntegerField(
        null=True,
        blank=True,
        verbose_name="mating cycles",
        validators=[mating_cycles_validator],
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
    wire_gauge_min_awg = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        verbose_name="wire gauge min (AWG)",
        validators=[awg_validator],
    )
    wire_gauge_max_awg = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        verbose_name="wire gauge max (AWG)",
        validators=[awg_validator],
    )
    wire_termination = models.CharField(
        max_length=50,
        blank=True,
        help_text="Screw rising cage, push-in, ...",
    )
    locking = models.CharField(
        max_length=50,
        blank=True,
        help_text="Push-pull, detent lock, friction lock, threaded, slide lock",
    )
    shielded = models.BooleanField(default=False)
    ip_rating = models.CharField(
        max_length=10,
        blank=True,
        help_text="IP67, ...",
        validators=[ip_rating_validator],
    )
    series = models.CharField(
        max_length=100,
        blank=True,
        help_text="Manufacturer series",
    )
    package = models.CharField(
        max_length=100,
        blank=True,
        help_text="Box header 2x5, 12.70 x 5.50 x 5.30 mm, ...",
        validators=[package_validator],
    )
    mating_pn = models.CharField(
        max_length=100,
        blank=True,
        verbose_name="mating part number",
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

        if (
            self.wire_gauge_min_awg is not None
            and self.wire_gauge_max_awg is not None
            and self.wire_gauge_max_awg < self.wire_gauge_min_awg
        ):
            errors["wire_gauge_max_awg"] = [
                "wire_gauge_max_awg must be at least wire_gauge_min_awg."
            ]

        if self.rows and self.positions and self.positions % self.rows:
            errors["positions"] = ["positions must be a multiple of rows."]

        if errors:
            raise ValidationError(errors)

    def description(self) -> str:
        return describe_connector(self)

    def __str__(self) -> str:
        return self.pn
