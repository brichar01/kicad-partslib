"""The substitution model and the passive parameter set.

* ``Part.notes`` takes the old free-text ``description``; the description is
  now rendered from the properties.
* ``Part.rule`` and ``Part.constraints`` record how far the anchor part number
  may be substituted, and which fields a substitute may ignore.
* Capacitors gain the generalisation parameters (package, ESR, height, ripple
  current, endurance, temperature range) and resistors their case code and
  construction.

The data step puts the generated passives on ``SPEC_OK`` (ceramics and
general-purpose chip resistors), everything else on ``LOCKED``, fills the case
codes from the existing part numbers and masks the meaningless fields on the
0 Ω jumpers.
"""

import parts.validators.capacitor
import parts.validators.part
import parts.validators.resistor
from django.db import migrations, models
from django.db.models import F

#: Ceramic dielectrics, the capacitors that generalise by parameter.
CERAMIC_DIELECTRICS = ("C0G", "NP0", "X5R", "X7R", "X8R", "Y5V", "Z5U")


def copy_description_to_notes(apps, schema_editor):
    Part = apps.get_model("parts", "Part")
    Part.objects.update(notes=F("description"))


def copy_notes_to_description(apps, schema_editor):
    Part = apps.get_model("parts", "Part")
    Part.objects.update(description=F("notes"))


def _case_package(pn: str) -> str:
    """The case code in a generated part number: ``C-0603-...`` -> ``0603``."""
    segments = pn.split("-")
    if len(segments) < 2:
        return ""

    return segments[1]


def _capacitor_package(pn: str) -> str:
    """``C-0603-100N-...`` -> ``0603``; ``C-D10L10.5-...`` -> ``SMD 10 x 10.5 mm``."""
    case = _case_package(pn)

    if case.startswith("D") and "L" in case:
        diameter, _, length = case[1:].partition("L")
        return f"SMD {diameter} x {length} mm"

    return case


#: A 0 Ω jumper has no tolerance, power rating or temperature coefficient.
JUMPER_MASK = {
    "tolerance_pc": False,
    "power_w": False,
    "temperature_coef_ppm": False,
}


def backfill(apps, schema_editor):
    Part = apps.get_model("parts", "Part")
    Resistor = apps.get_model("parts", "Resistor")
    Capacitor = apps.get_model("parts", "Capacitor")

    Part.objects.update(rule="LOCKED")

    for resistor in Resistor.objects.all():
        updates = {"package": _case_package(resistor.pn)}
        if updates["package"]:
            Resistor.objects.filter(pk=resistor.pk).update(**updates)

        if resistor.construction == "THICK_FILM":
            Part.objects.filter(pk=resistor.pk).update(rule="SPEC_OK")

        if "-0R-" in resistor.pn:
            Part.objects.filter(pk=resistor.pk).update(constraints=JUMPER_MASK)

    for capacitor in Capacitor.objects.all():
        package = _capacitor_package(capacitor.pn)
        if package:
            Capacitor.objects.filter(pk=capacitor.pk).update(package=package)

        if (capacitor.dielectric or "").upper() in CERAMIC_DIELECTRICS:
            Part.objects.filter(pk=capacitor.pk).update(rule="SPEC_OK")


class Migration(migrations.Migration):
    dependencies = [
        ("parts", "0008_connector"),
    ]

    operations = [
        # The free text survives as notes; the description is rendered now.
        migrations.AddField(
            model_name="part",
            name="notes",
            field=models.TextField(blank=True, default="", help_text="Free-text notes"),
            preserve_default=False,
        ),
        migrations.RunPython(copy_description_to_notes, copy_notes_to_description),
        migrations.RemoveField(
            model_name="part",
            name="description",
        ),
        migrations.AddField(
            model_name="part",
            name="constraints",
            field=models.JSONField(
                blank=True,
                default=dict,
                help_text=(
                    'Substitution constraints: {"field": false} masks a field, '
                    "a number or string adds a limit substitutes must hold to"
                ),
                validators=[parts.validators.part.constraints_validator],
            ),
        ),
        migrations.AddField(
            model_name="part",
            name="rule",
            field=models.CharField(
                choices=[
                    ("SPEC_OK", "Spec OK: any part meeting the parameters"),
                    ("AVL_ONLY", "AVL only: the anchor and approved substitutes"),
                    ("LOCKED", "Locked: the anchor part number only"),
                ],
                default="LOCKED",
                help_text="How far the anchor manufacturer part number may be substituted",
                max_length=16,
            ),
        ),
        migrations.AddField(
            model_name="capacitor",
            name="endurance_hours",
            field=models.PositiveIntegerField(
                blank=True,
                null=True,
                validators=[parts.validators.capacitor.endurance_hours_validator],
                verbose_name="endurance (h)",
            ),
        ),
        migrations.AddField(
            model_name="capacitor",
            name="esr_ohm",
            field=models.FloatField(
                blank=True,
                null=True,
                validators=[parts.validators.capacitor.esr_ohm_validator],
                verbose_name="ESR (Ω)",
            ),
        ),
        migrations.AddField(
            model_name="capacitor",
            name="height_mm",
            field=models.FloatField(
                blank=True,
                null=True,
                validators=[parts.validators.capacitor.height_mm_validator],
                verbose_name="body height (mm)",
            ),
        ),
        migrations.AddField(
            model_name="capacitor",
            name="operating_temperature_max_c",
            field=models.FloatField(
                blank=True,
                null=True,
                validators=[parts.validators.capacitor.temperature_c_validator],
                verbose_name="operating temperature max (°C)",
            ),
        ),
        migrations.AddField(
            model_name="capacitor",
            name="operating_temperature_min_c",
            field=models.FloatField(
                blank=True,
                null=True,
                validators=[parts.validators.capacitor.temperature_c_validator],
                verbose_name="operating temperature min (°C)",
            ),
        ),
        migrations.AddField(
            model_name="capacitor",
            name="package",
            field=models.CharField(
                blank=True,
                help_text="0402, SMD 10 x 10.5 mm, ...",
                max_length=100,
                validators=[parts.validators.capacitor.package_validator],
            ),
        ),
        migrations.AddField(
            model_name="capacitor",
            name="ripple_current_a",
            field=models.FloatField(
                blank=True,
                null=True,
                validators=[parts.validators.capacitor.ripple_current_a_validator],
                verbose_name="ripple current (A)",
            ),
        ),
        migrations.AddField(
            model_name="resistor",
            name="construction",
            field=models.CharField(
                default="THICK_FILM",
                help_text="THICK_FILM, THIN_FILM, CURRENT_SENSE, ANTI_SURGE, ...",
                max_length=20,
                validators=[parts.validators.resistor.construction_validator],
            ),
        ),
        migrations.AddField(
            model_name="resistor",
            name="package",
            field=models.CharField(
                blank=True,
                help_text="Imperial case code, e.g. 0402",
                max_length=100,
                validators=[parts.validators.resistor.package_validator],
            ),
        ),
        migrations.RunPython(backfill, migrations.RunPython.noop),
    ]
