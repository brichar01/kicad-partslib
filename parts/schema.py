"""OpenAPI 3.1 document for the catalogue API.

The resource table and the payload field tables are the single source: the
request, filter and response schemas are derived from them, so the published
contract cannot drift from what the views accept.
"""

from __future__ import annotations

from dataclasses import fields as dataclass_fields
from types import NoneType, UnionType
from typing import Any, Union, get_args, get_origin, get_type_hints

from parts.resources import RESOURCES, Resource
from services.part_service import PART_TYPES
from services.payloads import Field

OPENAPI_VERSION = "3.1.0"
DOCUMENT_VERSION = "0.1.0"


def _ref(name: str) -> dict[str, str]:
    return {"$ref": f"#/components/schemas/{name}"}


def _json_content(schema: dict[str, Any]) -> dict[str, Any]:
    return {"application/json": {"schema": schema}}


def _envelope(key: str, schema: dict[str, Any]) -> dict[str, Any]:
    return {
        "type": "object",
        "properties": {key: schema},
        "required": [key],
    }


def _field_schema(field: Field) -> dict[str, Any]:
    kind = field.clean.kind
    schema: dict[str, Any] = {"type": [kind, "null"] if field.nullable else kind}
    if field.aliases:
        schema["description"] = f"Also accepted as {', '.join(field.aliases)}."

    return schema


def _object_schema(
    fields: tuple[Field, ...],
    *,
    required: bool,
    aliases: bool,
) -> dict[str, Any]:
    properties: dict[str, Any] = {}
    required_names: list[str] = []

    for field in fields:
        properties[field.name] = _field_schema(field)
        if required and field.required:
            required_names.append(field.name)

        if aliases:
            for alias in field.aliases:
                properties[alias] = {
                    **_field_schema(field),
                    "description": f"Alias of {field.name}.",
                }

    schema: dict[str, Any] = {
        "type": "object",
        "properties": properties,
        "additionalProperties": False,
    }
    if required_names:
        schema["required"] = required_names

    return schema


def _filter_schema(resource: Resource) -> dict[str, Any]:
    properties: dict[str, Any] = {
        field.name: _field_schema(field) for field in resource.fields
    }

    if resource.name == "part":
        properties["type"] = {"type": "string", "enum": list(PART_TYPES)}

    return {
        "type": "object",
        "properties": properties,
        "additionalProperties": False,
    }


def _type_schema(annotation: object) -> dict[str, Any]:
    origin = get_origin(annotation)

    if origin is UnionType or origin is Union:
        concrete = [
            argument for argument in get_args(annotation) if argument is not NoneType
        ]
        if len(concrete) != 1:
            return {}

        schema = _type_schema(concrete[0])
        kind = schema.get("type", "object")
        if isinstance(kind, list):
            return schema

        return {**schema, "type": [kind, "null"]}

    if origin is list:
        arguments = get_args(annotation)
        return {
            "type": "array",
            "items": _type_schema(arguments[0]) if arguments else {},
        }

    if origin is dict:
        return {"type": "object"}

    if annotation is str:
        return {"type": "string"}
    if annotation is float:
        return {"type": "number"}
    if annotation is int:
        return {"type": "integer"}
    if annotation is bool:
        return {"type": "boolean"}

    return {"type": "object"}


def _response_schema(response: type) -> dict[str, Any]:
    hints = get_type_hints(response)
    properties: dict[str, Any] = {}
    required: list[str] = []

    for field in dataclass_fields(response):
        schema = _type_schema(hints[field.name])
        if field.name == "type":
            schema["enum"] = list(PART_TYPES)

        properties[field.name] = schema
        required.append(field.name)

    return {"type": "object", "properties": properties, "required": required}


def _pn_parameter() -> dict[str, Any]:
    return {
        "name": "pn",
        "in": "path",
        "required": True,
        "schema": {"type": "string"},
    }


def _resource_paths(resource: Resource, schemas: dict[str, Any]) -> dict[str, Any]:
    pascal = resource.name.capitalize()
    add = f"{pascal}Add"
    update = f"{pascal}Update"
    filter_name = f"{pascal}Filter"
    response = f"{pascal}Response"

    schemas[add] = _object_schema(resource.fields, required=True, aliases=True)
    schemas[update] = _object_schema(resource.fields, required=False, aliases=True)
    schemas[filter_name] = _filter_schema(resource)
    schemas[response] = _response_schema(resource.response)

    created = _envelope(resource.key, _ref(response))
    listed = _envelope(
        resource.list_key,
        {"type": "array", "items": _ref(response)},
    )
    errors = {
        "400": {
            "description": "Invalid payload",
            "content": _json_content(_ref("Error")),
        }
    }

    return {
        f"/{resource.name}/add": {
            "post": {
                "summary": f"Create a {resource.key}",
                "requestBody": {
                    "required": True,
                    "content": _json_content(_ref(add)),
                },
                "responses": {
                    "201": {
                        "description": "Created",
                        "content": _json_content(created),
                    },
                    **errors,
                    "409": {
                        "description": "Part number already exists",
                        "content": _json_content(_ref("Error")),
                    },
                },
            }
        },
        f"/{resource.name}/list": {
            "get": {
                "summary": f"List every {resource.key}",
                "responses": {
                    "200": {"description": "Listed", "content": _json_content(listed)}
                },
            }
        },
        f"/{resource.name}/filter": {
            "post": {
                "summary": f"Filter {resource.list_key} on exact field values",
                "requestBody": {
                    "required": True,
                    "content": _json_content(_ref(filter_name)),
                },
                "responses": {
                    "200": {"description": "Listed", "content": _json_content(listed)},
                    **errors,
                },
            }
        },
        f"/{resource.name}/{{pn}}": {
            "parameters": [_pn_parameter()],
            "get": {
                "summary": f"Read one {resource.key}",
                "responses": {
                    "200": {
                        "description": "Read",
                        "content": _json_content(
                            _envelope(resource.key, _ref(response))
                        ),
                    },
                    "404": {"description": "Not found"},
                },
            },
            "put": {
                "summary": f"Replace one {resource.key}",
                "requestBody": {
                    "required": True,
                    "content": _json_content(_ref(add)),
                },
                "responses": {
                    "200": {
                        "description": "Replaced",
                        "content": _json_content(
                            _envelope(resource.key, _ref(response))
                        ),
                    },
                    **errors,
                    "404": {"description": "Not found"},
                },
            },
            "patch": {
                "summary": f"Update one {resource.key}",
                "requestBody": {
                    "required": True,
                    "content": _json_content(_ref(update)),
                },
                "responses": {
                    "200": {
                        "description": "Updated",
                        "content": _json_content(
                            _envelope(resource.key, _ref(response))
                        ),
                    },
                    **errors,
                    "404": {"description": "Not found"},
                },
            },
            "delete": {
                "summary": f"Delete one {resource.key}",
                "responses": {
                    "204": {"description": "Deleted"},
                    "404": {"description": "Not found"},
                },
            },
        },
    }


def _kicad_paths(schemas: dict[str, Any]) -> dict[str, Any]:
    schemas["KicadCategory"] = {
        "type": "object",
        "properties": {
            "id": {"type": "string"},
            "name": {"type": "string"},
            "description": {"type": "string"},
        },
        "required": ["id", "name", "description"],
    }
    schemas["KicadPart"] = {"type": "object"}

    return {
        "/kicad-api/v1/": {
            "get": {
                "summary": "KiCad endpoint keys",
                "responses": {"200": {"description": "Endpoint keys"}},
            }
        },
        "/kicad-api/v1/categories.json": {
            "get": {
                "summary": "KiCad categories (libraries)",
                "responses": {
                    "200": {
                        "description": "Categories",
                        "content": _json_content(
                            {
                                "type": "array",
                                "items": _ref("KicadCategory"),
                            }
                        ),
                    }
                },
            }
        },
        "/kicad-api/v1/parts/category/{category_id}.json": {
            "parameters": [
                {
                    "name": "category_id",
                    "in": "path",
                    "required": True,
                    "schema": {"type": "string"},
                }
            ],
            "get": {
                "summary": "KiCad part summaries in one category",
                "responses": {
                    "200": {
                        "description": "Part summaries",
                        "content": _json_content(
                            {
                                "type": "array",
                                "items": _ref("KicadPart"),
                            }
                        ),
                    },
                    "404": {"description": "Unknown category"},
                },
            },
        },
        "/kicad-api/v1/parts/{pn}.json": {
            "parameters": [_pn_parameter()],
            "get": {
                "summary": "KiCad payload for one part",
                "responses": {
                    "200": {
                        "description": "Part payload",
                        "content": _json_content(_ref("KicadPart")),
                    },
                    "404": {"description": "Unknown part"},
                },
            },
        },
    }


def openapi() -> dict[str, Any]:
    """The OpenAPI document describing the catalogue and KiCad endpoints."""
    schemas: dict[str, Any] = {
        "Error": {
            "type": "object",
            "properties": {
                "errors": {
                    "type": "object",
                    "additionalProperties": {
                        "type": "array",
                        "items": {"type": "string"},
                    },
                }
            },
        }
    }
    paths: dict[str, Any] = {}

    for resource in RESOURCES:
        paths.update(_resource_paths(resource, schemas))

    paths.update(_kicad_paths(schemas))

    return {
        "openapi": OPENAPI_VERSION,
        "info": {
            "title": "kicad-partslib catalogue API",
            "version": DOCUMENT_VERSION,
            "description": (
                "Catalogue CRUD for parts and the KiCad HTTP symbol library "
                "endpoints served by the same Django application."
            ),
        },
        "paths": paths,
        "components": {"schemas": schemas},
    }
