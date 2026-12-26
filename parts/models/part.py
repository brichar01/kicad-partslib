from django.core.exceptions import ObjectDoesNotExist
from django.db import models

from parts.validators.part import (
    constraints_validator,
    footprint_validator,
    schematic_validator,
)


class Part(models.Model):
    """A catalogued part: the common fields shared by every part type.

    ``mfn`` and ``mfn_pn`` are the anchor part: the preferred manufacturer part
    number the record was written around. ``rule`` says how far the anchor may
    be substituted, and ``constraints`` either masks a field out of the
    substitution contract (``{"tolerance_pc": false}``) or adds a limit the
    substitutes must hold to. The description is derived from the properties;
    for a plain ``Part`` there are none, so it falls back to the free-text
    ``notes``.
    """

    class Rule(models.TextChoices):
        SPEC_OK = "SPEC_OK", "Spec OK: any part meeting the parameters"
        AVL_ONLY = "AVL_ONLY", "AVL only: the anchor and approved substitutes"
        LOCKED = "LOCKED", "Locked: the anchor part number only"

    pn = models.CharField(
        max_length=100, primary_key=True, help_text="Internal part number"
    )
    mfn = models.CharField(max_length=100, blank=True, verbose_name="manufacturer")
    mfn_pn = models.CharField(
        max_length=100, blank=True, verbose_name="manufacturer part number"
    )
    value = models.FloatField(null=True, blank=True)
    datasheet = models.CharField(max_length=500, blank=True)
    notes = models.TextField(blank=True, help_text="Free-text notes")
    rule = models.CharField(
        max_length=16,
        choices=Rule.choices,
        default=Rule.LOCKED,
        help_text="How far the anchor manufacturer part number may be substituted",
    )
    constraints = models.JSONField(
        default=dict,
        blank=True,
        validators=[constraints_validator],
        help_text=(
            'Substitution constraints: {"field": false} masks a field, '
            "a number or string adds a limit substitutes must hold to"
        ),
    )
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

    #: The child models, in the order part_service reports the type.
    PART_TYPES = (
        "resistor",
        "capacitor",
        "microcontroller",
        "regulator",
        "inductor",
        "connector",
    )

    def description(self) -> str:
        """The rendered description; a plain part only has its free text.

        A row fetched through the base model is a ``Part`` instance even when
        it has a typed child, so the typed renderer is looked up here rather
        than relying on the instance class.
        """
        if type(self) is Part:
            for name in self.PART_TYPES:
                try:
                    child = getattr(self, name)
                except ObjectDoesNotExist:
                    continue

                return child.description()

        return self.notes.strip()

    def __str__(self) -> str:
        return self.pn
