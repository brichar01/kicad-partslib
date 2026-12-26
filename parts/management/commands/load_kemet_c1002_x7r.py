"""Load the KEMET C1002 X7R catalogue from a CSV file.

The CSV has one orderable part per row:

    package,voltage_v,capacitance_pf,manufacturer_pn,digikey_pn

Rows are created as ``Capacitor`` parts with a ±10 % tolerance, the X7R
dielectric and the house ``GENERIC_CAPACITOR`` symbol. The footprint is left
blank until the capacitor footprints are authored.
"""

from __future__ import annotations

import csv
from pathlib import Path
from typing import Any

from django.core.management.base import BaseCommand, CommandError

from parts.validators.capacitor import capacitance_code, format_capacitance
from services import capacitor_service

SCHEMATIC = "benri-projects:GENERIC_CAPACITOR"
SERIES = "KEMET C1002 X7R"
DIELECTRIC = "X7R"
TOLERANCE_PC = 10.0
MANUFACTURER = "KEMET"


def read_rows(csv_path: Path) -> list[dict[str, Any]]:
    """Read and type the CSV rows."""
    with csv_path.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        required = {
            "package",
            "voltage_v",
            "capacitance_pf",
            "manufacturer_pn",
            "digikey_pn",
        }
        if reader.fieldnames is None or not required.issubset(reader.fieldnames):
            raise CommandError(
                f"{csv_path} must have columns {', '.join(sorted(required))}."
            )
        return list(reader)


def payload_for(row: dict[str, Any], datasheet: str) -> dict[str, Any]:
    """Build the capacitor payload for one CSV row."""
    package = row["package"].strip()
    voltage_v = float(row["voltage_v"])
    capacitance_pf = float(row["capacitance_pf"])
    capacitance_f = capacitance_pf * 1e-12
    value = format_capacitance(capacitance_f)

    return {
        "pn": (
            f"C-{package}-{capacitance_code(capacitance_f)}"
            f"-{voltage_v:g}-{DIELECTRIC}-{TOLERANCE_PC:g}"
        ),
        "mfn": MANUFACTURER,
        "mfn_pn": row["manufacturer_pn"].strip(),
        "capacitance_f": capacitance_f,
        "voltage_v": voltage_v,
        "tolerance_pc": TOLERANCE_PC,
        "dielectric": DIELECTRIC,
        "series": SERIES,
        "datasheet": datasheet,
        "description": (
            f"{value}F {voltage_v:g}V {DIELECTRIC} {package} ceramic capacitor"
        ),
        "schematic": SCHEMATIC,
        "footprint": "",
        "source": f"Digi-Key {row['digikey_pn'].strip()}",
    }


def main(csv_path: str, datasheet: str, dry_run: bool = False) -> None:
    """Create every capacitor described by ``csv_path``."""
    path = Path(csv_path)
    if not path.is_file():
        raise CommandError(f"No such CSV: {path}")

    created = 0
    skipped = 0
    for row in read_rows(path):
        payload = payload_for(row, datasheet)
        if capacitor_service.list_capacitors(pn=payload["pn"]):
            skipped += 1
            continue
        if dry_run:
            print(payload["pn"])
            created += 1
            continue
        capacitor_service.create_capacitor(payload)
        created += 1

    prefix = "Would create" if dry_run else "Created"
    print(f"{prefix} {created} capacitor(s); skipped {skipped} existing.")


class Command(BaseCommand):
    help = "Load the KEMET C1002 X7R capacitor catalogue"

    def add_arguments(self, parser) -> None:
        parser.add_argument("csv_path", help="CSV of KEMET X7R parts")
        parser.add_argument("datasheet", help="Datasheet path recorded on every part")
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Report the rows that would be created without writing them",
        )

    def handle(self, *args, **options) -> None:
        main(
            options["csv_path"],
            options["datasheet"],
            dry_run=options["dry_run"],
        )
