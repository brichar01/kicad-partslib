"""Write the OpenAPI document for the catalogue API."""

import json
from pathlib import Path

from django.core.management.base import BaseCommand

from parts.schema import openapi


class Command(BaseCommand):
    help = "Write the OpenAPI 3.1 document for the catalogue API"

    def add_arguments(self, parser) -> None:
        parser.add_argument(
            "output",
            nargs="?",
            help="File to write; the document goes to stdout when omitted",
        )

    def handle(self, *args, **options) -> None:
        text = json.dumps(openapi(), indent=2) + "\n"
        output = options["output"]

        if output:
            Path(output).write_text(text, encoding="utf-8")
            return

        self.stdout.write(text, ending="")
