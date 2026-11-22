# kicad-partslib

Django and Postgres service that serves a KiCad HTTP symbol library (a
"database library") from a resistor catalogue. KiCad polls the API for a
category list, part summaries and part details; each part resolves back to the
symbol in the local `benri-projects` library that gives it its body and pins.

## What KiCad sees

| Endpoint | Payload |
| --- | --- |
| `GET /kicad-api/v1/` | `{"categories": "", "parts": ""}` — the keys KiCad validates |
| `GET /kicad-api/v1/categories.json` | Categories, each one a library in the Symbol Chooser (category `1` = *Resistors*) |
| `GET /kicad-api/v1/parts/category/1.json` | One summary per part: `id`, `name`, `description`, `symbolIdStr`, `footprint_filters`, `fields` |
| `GET /kicad-api/v1/parts/<pn>.json` | Full part detail, including `symbolIdStr` |

Two payload rules matter:

- **Every value is a string**, including ids, numbers and booleans.
- **`symbolIdStr` belongs in the category summary, not only in the part
  detail.** KiCad materialises its symbol cache from the category listing and
  returns those cached symbols without ever asking for `parts/<pn>.json`, so a
  summary without the source symbol id produces symbols that carry the part
  fields but no body or pins.

## Quick start

```sh
just serve          # podman compose up -d, then register the libraries with local KiCad
```

or drive the stack directly:

```sh
podman compose up -d --build
podman compose logs -f web
```

The web container runs Django's autoreloading server on port 8000 against
Postgres on 5432 (dev credentials `partslib`/`partslib`); migrations are applied
by `dev-entrypoint.sh` on every start. Source is bind-mounted, so edits reload
without a rebuild.

`bindings/` holds ready-made `.kicad_httplib` files: `benri-projects-parts`
points at `host.containers.internal:8000` for the KiCad dev container, and
`benri-projects-parts-local` at `localhost:8000` for a KiCad on the host.
`just serve` adds the right rows to `sym-lib-table` and `fp-lib-table`.

```sh
curl -s localhost:8000/kicad-api/v1/categories.json
curl -s localhost:8000/kicad-api/v1/parts/category/1.json | python3 -m json.tool | head
```

## Catalogue API

The parts themselves are managed through a small JSON API and the Django admin,
not through KiCad's protocol:

| Endpoint | Method |
| --- | --- |
| `/resistor/add` | `POST` — validate and create |
| `/resistor/list` | `GET` |
| `/resistor/filter` | `POST` |
| `/resistor/<pn>` | `GET`, `PUT`, `PATCH`, `DELETE` |
| `/admin/` | Django admin |

Payload field names match the model. `value` accepts resistor strings such as
`"10k"`, `"4.7k"` or `"0R"` and is stored in ohms; `schematic` and `footprint`
are validated against the KiCad libraries named by `KICAD_SYMBOL_LIBRARY`,
`KICAD_FOOTPRINT_LIBRARY` and `KICAD_LIBRARY`, so a part cannot reference a
symbol that does not exist.

## Layout

| Path | Contents |
| --- | --- |
| `config/` | Django project: settings, URLs, WSGI/ASGI entry points |
| `parts/` | Models, views, validators, migrations, tests |
| `services/` | `kicad_http_service` (KiCad payloads) and `resistor_service` (CRUD and validation) |
| `bindings/` | `.kicad_httplib` files for container-side and host-side KiCad |
| `compose.yaml`, `Containerfile`, `dev-entrypoint.sh` | Podman dev stack |

## Development

```sh
just manage test     # test suite, inside the running web container
just manage check    # Django system checks
just shell           # Django shell against the dev database
```

The dev dependencies add `ruff` and `pyright`; run them inside the container
with `uv run ruff check .`, `uv run ruff format --check .` and `uv run pyright`.

Category `1` is hard-wired to resistors in `services/kicad_http_service.py`
(`CATEGORIES` and `_CATEGORY_PARTS`); a second part type needs an entry in both
maps and a loader that returns its models.
