"""Catalogue API views, one generic handler per route shape.

The resource description in :mod:`parts.resources` supplies the service calls,
the response key and the model's missing-row exception.
"""

import json

from django.core.exceptions import ValidationError
from django.db import IntegrityError
from django.http import HttpRequest, JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from parts.resources import Resource
from parts.schema import openapi as openapi_document
from services.payloads import Payload


def _json_body(request: HttpRequest) -> object:
    try:
        return json.loads(request.body or b"{}")
    except (ValueError, UnicodeDecodeError):
        raise ValidationError(
            {"__all__": ["Request body must be valid JSON."]}
        ) from None


def _validation_response(exc: ValidationError) -> JsonResponse:
    errors = exc.message_dict if exc.error_dict else {"__all__": exc.messages}
    return JsonResponse({"errors": errors}, status=400)


def _not_found(pn: str, kind: str) -> JsonResponse:
    return JsonResponse({"errors": {"pn": [f"No {kind} with pn {pn!r}."]}}, status=404)


def _integrity_response() -> JsonResponse:
    return JsonResponse(
        {"errors": {"pn": ["A part with this pn already exists."]}}, status=409
    )


def _is_duplicate(exc: ValidationError) -> bool:
    """True when the only problem is a part number that already exists."""
    try:
        messages = exc.message_dict
    except AttributeError:
        return False

    return set(messages) == {"pn"} and any(
        "already exists" in message for message in messages["pn"]
    )


@require_GET
def openapi(request: HttpRequest) -> JsonResponse:
    return JsonResponse(openapi_document())


@csrf_exempt
@require_POST
def resource_add(request: HttpRequest, resource: Resource) -> JsonResponse:
    try:
        payload = Payload.from_json(_json_body(request))
        model = resource.create(payload)
    except ValidationError as exc:
        if _is_duplicate(exc):
            return _integrity_response()

        return _validation_response(exc)
    except IntegrityError:
        return _integrity_response()

    return JsonResponse({resource.key: resource.serialise(model)}, status=201)


@require_GET
def resource_list(request: HttpRequest, resource: Resource) -> JsonResponse:
    models = [resource.serialise(model) for model in resource.list()]
    return JsonResponse({resource.list_key: models})


@csrf_exempt
@require_POST
def resource_filter(request: HttpRequest, resource: Resource) -> JsonResponse:
    try:
        payload = Payload.from_json(_json_body(request), noun="Filter")
        models = [resource.serialise(model) for model in resource.filter(payload)]
    except ValidationError as exc:
        return _validation_response(exc)

    return JsonResponse({resource.list_key: models})


@csrf_exempt
@require_http_methods(["GET", "PUT", "PATCH", "DELETE"])
def resource_detail(request: HttpRequest, resource: Resource, pn: str) -> JsonResponse:
    if request.method == "DELETE":
        try:
            resource.delete(pn)
        except resource.missing:
            return _not_found(pn, resource.name)

        return JsonResponse({}, status=204)

    if request.method == "GET":
        try:
            model = resource.get(pn)
        except resource.missing:
            return _not_found(pn, resource.name)

        return JsonResponse({resource.key: resource.serialise(model)})

    try:
        payload = Payload.from_json(_json_body(request)).with_default("pn", pn)
        if str(payload.get("pn")).strip() != pn:
            return JsonResponse(
                {"errors": {"pn": ["pn in the payload must match the URL."]}},
                status=400,
            )

        model = resource.update(pn, payload, request.method == "PATCH")
    except resource.missing:
        return _not_found(pn, resource.name)
    except ValidationError as exc:
        return _validation_response(exc)

    return JsonResponse({resource.key: resource.serialise(model)})
