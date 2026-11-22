from django.db import models

from parts.validators.part import footprint_validator, schematic_validator


class Part(models.Model):
    """A catalogued part: the common fields shared by every part type."""

    pn = models.CharField(
        max_length=100, primary_key=True, help_text="Internal part number"
    )
    mfn = models.CharField(max_length=100, blank=True, verbose_name="manufacturer")
    mfn_pn = models.CharField(
        max_length=100, blank=True, verbose_name="manufacturer part number"
    )
    #: Resistance in ohms; the API accepts "10k"-style strings and stores the parsed value.
    value = models.FloatField(null=True, blank=True)
    datasheet = models.CharField(max_length=500, blank=True)
    description = models.TextField(blank=True)
    schematic = models.CharField(
        max_length=200,
        blank=True,
        help_text="Schematic symbol",
        validators=[schematic_validator],
    )
    footprint = models.CharField(
        max_length=200,
        blank=True,
        validators=[footprint_validator],
    )
    source = models.CharField(
        max_length=500, blank=True, help_text="Where the part was sourced from"
    )

    def __str__(self) -> str:
        return self.pn
