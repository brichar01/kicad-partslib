"""Server-rendered management UI for the catalogue.

The resource table supplies the fields, the cleaners and the service calls, so
the forms cannot drift from the JSON API: every resource gets a list, an add
form, an edit form and a delete button, all served by the same Django app.
"""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence

from django.core.exceptions import ValidationError
from django.db import IntegrityError
from django.http import HttpRequest, HttpResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from parts.resources import RESOURCES, Resource
from services import part_service
from services.payloads import Field, Payload

RESOURCES_BY_NAME: dict[str, Resource] = {
    resource.name: resource for resource in RESOURCES
}

#: Readable labels for fields whose name is not a label on its own.
FIELD_LABELS = {
    "pn": "Part number",
    "mfn": "Manufacturer",
    "mfn_pn": "Manufacturer part number",
    "datasheet": "Datasheet",
    "description": "Description",
    "notes": "Notes",
    "rule": "Rule",
    "constraints": "Constraints",
    "schematic": "Schematic symbol",
    "footprint": "Footprint",
    "source": "Source",
    "capacitance_f": "Capacitance (F)",
    "inductance_h": "Inductance (H)",
}

DUPLICATE_PN = "A part with this pn already exists."


def _label(name: str) -> str:
    return FIELD_LABELS.get(name, name.replace("_", " ").capitalize())


def _not_found(request: HttpRequest, message: str) -> HttpResponse:
    return render(request, "parts/not_found.html", {"message": message}, status=404)


def _validation_errors(
    exc: ValidationError,
) -> tuple[dict[str, list[str]], list[str]]:
    """Split a validation error into per-field messages and form-wide ones."""
    if hasattr(exc, "error_dict"):
        messages = exc.message_dict
        form_errors = messages.pop("__all__", [])
        return messages, form_errors

    return {}, list(exc.messages)


def _display(field: Field, value: object) -> object:
    """The form value for a stored field value."""
    kind = field.clean.kind

    if kind == "boolean":
        return bool(value)
    if value is None:
        return ""
    if kind == "array":
        return json.dumps(value, indent=2)
    if kind == "object":
        return json.dumps(value, indent=2) if value else ""
    if kind in ("number", "integer") and field.clean.format is not None:
        return field.clean.format(value)

    return str(value)


def _payload_from_form(
    resource: Resource,
    data: Mapping[str, str],
    *,
    editing: bool,
) -> tuple[Payload, dict[str, list[str]]]:
    """Build the service payload from a submitted form."""
    payload: dict[str, object] = {}
    errors: dict[str, list[str]] = {}

    for field in resource.fields:
        if editing and field.name == "pn":
            continue

        kind = field.clean.kind
        if kind == "boolean":
            payload[field.name] = field.name in data
            continue

        raw = data.get(field.name, "").strip()
        if field.clean.choices and not raw:
            # An unset choice keeps the model or service default.
            continue

        if kind == "array":
            if raw:
                try:
                    payload[field.name] = json.loads(raw)
                except ValueError:
                    errors.setdefault(field.name, []).append("Must be valid JSON.")
            continue

        if kind == "object":
            payload[field.name] = raw
            continue

        if kind in ("number", "integer"):
            if not raw:
                if field.required:
                    payload[field.name] = raw
                elif field.nullable:
                    payload[field.name] = None
                continue
            if field.clean.accepts_text:
                payload[field.name] = raw
                continue
            try:
                payload[field.name] = float(raw) if kind == "number" else int(raw)
            except ValueError:
                # Hand the text to the cleaner so it reports the problem.
                payload[field.name] = raw
            continue

        payload[field.name] = raw

    return Payload(payload), errors


def _form_fields(
    resource: Resource,
    values: Mapping[str, object] | None,
    errors: Mapping[str, Sequence[str]],
    *,
    editing: bool,
    submitted: bool,
) -> list[dict[str, object]]:
    """One template-friendly description per input of the resource form."""
    fields: list[dict[str, object]] = []

    for field in resource.fields:
        if editing and field.name == "pn":
            continue

        if submitted and values is not None:
            if field.clean.kind == "boolean":
                value: object = field.name in values
            else:
                value = str(values.get(field.name, ""))
        else:
            value = _display(field, values.get(field.name) if values else None)

        fields.append(
            {
                "name": field.name,
                "label": _label(field.name),
                "kind": field.clean.kind,
                "required": field.required,
                "choices": list(field.clean.choices),
                "value": value,
                "errors": list(errors.get(field.name, ())),
            }
        )

    return fields


def _rows(selected: str, query: str) -> list[dict[str, object]]:
    """The catalogue rows for one tab and search string."""
    if selected == "all":
        rows = [part_service.part_data(part) for part in part_service.list_parts()]
    else:
        resource = RESOURCES_BY_NAME[selected]
        rows = [
            {**resource.serialise(model), "type": resource.name}
            for model in resource.list()
        ]

    if not query:
        return rows

    needle = query.lower()
    return [
        row
        for row in rows
        if any(
            needle in str(row.get(key) or "").lower()
            for key in ("pn", "mfn", "mfn_pn", "description")
        )
    ]


@require_GET
def index(request: HttpRequest) -> HttpResponse:
    """The catalogue: every part, one type tab, and a text search."""
    selected = request.GET.get("type", "all")
    if selected != "all" and selected not in RESOURCES_BY_NAME:
        selected = "all"
    query = request.GET.get("q", "").strip()

    tabs = [{"label": "All", "url": reverse("ui-index"), "active": selected == "all"}]
    tabs += [
        {
            "label": resource.list_key.capitalize(),
            "url": f"{reverse('ui-index')}?type={resource.name}",
            "active": selected == resource.name,
        }
        for resource in RESOURCES
    ]
    add_links = [
        {"label": resource.name, "url": reverse("ui-add", args=[resource.name])}
        for resource in RESOURCES
    ]

    return render(
        request,
        "parts/index.html",
        {
            "rows": _rows(selected, query),
            "tabs": tabs,
            "add_links": add_links,
            "selected": selected,
            "query": query,
        },
    )


@require_http_methods(["GET", "POST"])
def add(request: HttpRequest, kind: str) -> HttpResponse:
    """The add form for one catalogue resource."""
    resource = RESOURCES_BY_NAME.get(kind)
    if resource is None:
        return _not_found(request, f"Unknown catalogue resource {kind!r}.")

    field_errors: dict[str, list[str]] = {}
    form_errors: list[str] = []
    if request.method == "POST":
        payload, field_errors = _payload_from_form(
            resource, request.POST, editing=False
        )
        if not field_errors:
            try:
                model = resource.create(payload)
            except ValidationError as exc:
                field_errors, form_errors = _validation_errors(exc)
            except IntegrityError:
                field_errors = {"pn": [DUPLICATE_PN]}
            else:
                created = resource.serialise(model)
                return redirect("ui-edit", kind=kind, pn=str(created["pn"]))

    return render(
        request,
        "parts/form.html",
        {
            "kind": kind,
            "editing": False,
            "pn": None,
            "fields": _form_fields(
                resource,
                request.POST if request.method == "POST" else None,
                field_errors,
                editing=False,
                submitted=request.method == "POST",
            ),
            "form_errors": form_errors,
        },
    )


@require_http_methods(["GET", "POST"])
def edit(request: HttpRequest, kind: str, pn: str) -> HttpResponse:
    """One part's edit form."""
    resource = RESOURCES_BY_NAME.get(kind)
    if resource is None:
        return _not_found(request, f"Unknown catalogue resource {kind!r}.")

    try:
        model = resource.get(pn)
    except resource.missing:
        return _not_found(request, f"No {kind} with part number {pn!r}.")

    field_errors: dict[str, list[str]] = {}
    form_errors: list[str] = []
    if request.method == "POST":
        payload, field_errors = _payload_from_form(resource, request.POST, editing=True)
        if not field_errors:
            try:
                resource.update(pn, payload, True)
            except ValidationError as exc:
                field_errors, form_errors = _validation_errors(exc)
            except IntegrityError:
                field_errors = {"pn": [DUPLICATE_PN]}
            else:
                return redirect("ui-edit", kind=kind, pn=pn)
        values = request.POST
    else:
        values = resource.serialise(model)

    return render(
        request,
        "parts/form.html",
        {
            "kind": kind,
            "editing": True,
            "pn": pn,
            "fields": _form_fields(
                resource,
                values,
                field_errors,
                editing=True,
                submitted=request.method == "POST",
            ),
            "form_errors": form_errors,
        },
    )


@require_POST
def delete(request: HttpRequest, kind: str, pn: str) -> HttpResponse:
    """Delete one part and return to the catalogue."""
    resource = RESOURCES_BY_NAME.get(kind)
    if resource is None:
        return _not_found(request, f"Unknown catalogue resource {kind!r}.")

    try:
        resource.delete(pn)
    except resource.missing:
        return _not_found(request, f"No {kind} with part number {pn!r}.")

    return redirect("ui-index")
