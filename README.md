# kicad-partslib

Django and Postgres service that serves a KiCad HTTP symbol library (a
"database library") from resistor, capacitor, microcontroller and generic part
catalogues.
KiCad polls the API for a category list, part summaries and part details; each
part resolves back to the symbol in the local `benri-projects` library that
gives it its body and pins.

## What KiCad sees

| Endpoint | Payload |
| --- | --- |
| `GET /kicad-api/v1/` | `{"categories": "", "parts": ""}` — the keys KiCad validates |
| `GET /kicad-api/v1/categories.json` | Categories, each one a library in the Symbol Chooser (category `1` = *Resistors*, `2` = *Capacitors*, `3` = *Microcontrollers*, `4` = *Parts*) |
| `GET /kicad-api/v1/parts/category/1.json` | One summary per part: `id`, `name`, `description`, `symbolIdStr`, `footprint_filters`, `fields` |
| `GET /kicad-api/v1/parts/<pn>.json` | Full part detail, including `symbolIdStr` |
| `GET /openapi.json` | OpenAPI 3.1 document for the catalogue and KiCad endpoints |

Three payload rules matter:

- **Every value is a string**, including ids, numbers and booleans.
- **`symbolIdStr` belongs in the category summary, not only in the part
  detail.** KiCad materialises its symbol cache from the category listing and
  returns those cached symbols without ever asking for `parts/<pn>.json`, so a
  summary without the source symbol id produces symbols that carry the part
  fields but no body or pins.
- **Category `4` (`Parts`) omits the `reference` field**, so KiCad keeps the
  reference prefix of the source symbol (`J` for a connector, `U` for an IC);
  the typed libraries set `R`, `C` or `U` themselves.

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
| `/capacitor/add` | `POST` — validate and create |
| `/capacitor/list` | `GET` |
| `/capacitor/filter` | `POST` |
| `/capacitor/<pn>` | `GET`, `PUT`, `PATCH`, `DELETE` |
| `/microcontroller/add` | `POST` — validate and create |
| `/microcontroller/list` | `GET` |
| `/microcontroller/filter` | `POST` |
| `/microcontroller/<pn>` | `GET`, `PUT`, `PATCH`, `DELETE` |
| `/part/add` | `POST` — create a part with only the shared fields |
| `/part/list` | `GET` |
| `/part/filter` | `POST` |
| `/part/<pn>` | `GET`, `PUT`, `PATCH`, `DELETE` |
| `/admin/` | Django admin |

The `part` endpoints operate on the fields shared by every part type (`pn`,
`mfn`, `mfn_pn`, `value`, `datasheet`, `description`, `schematic`, `footprint`,
`source`) and return a read-only `type` discriminator of `part`, `resistor`,
`capacitor` or `microcontroller`. Category `4` of the KiCad library lists the
parts whose type is `part`, so a part with no type-specific library still turns
up in the Symbol Chooser. Creating a typed part goes through
`/resistor/add`, `/capacitor/add` or `/microcontroller/add` so its child row is
written too. `part` can still read, patch and delete a typed part, and
`part/filter` accepts `"type"`.

Payload field names match the model. For `/resistor/...`, `value` accepts
strings such as `"10k"`, `"4.7k"` or `"0R"` and is stored in ohms.
Capacitors use `capacitance_f`, which accepts strings such as `"100n"` or
`"4.7u"` and is stored in farads; a raw `/part` payload takes a number for
`value` because the base column has no unit of its own. A microcontroller
carries `processor`, `processor_count`, `speed_mhz`, `program_memory_kb`,
`ram_kb`, `uart_count`, `gpio_count`, `oscillator` and `package`, plus a
`peripherals` array of `{"name": ..., "count": ...}` entries; ADC and DAC
entries also require `precision_bits`. `schematic` and `footprint` are
validated against the KiCad libraries named by `KICAD_SYMBOL_LIBRARY`,
`KICAD_FOOTPRINT_LIBRARY` and `KICAD_LIBRARY`, so a part cannot reference a
symbol that does not exist.

## Client CLI

`cli/` holds a dependency-free Node client for the catalogue API. It is the
standard way for an agent to add parts: each command sends one REST request and
prints JSON, so it can be driven from a shell or codemode's `bash` tool.

```sh
cd cli && ./install.sh          # symlink partslib into ~/.local/bin
partslib capacitor add --file /tmp/cap.json
partslib part filter '{"type":"capacitor"}'
partslib kicad categories
```

See `cli/README.md` for the full command set, payload sources and exit codes.

## MCP server

`mcp/` wraps the same API as a stdio MCP server, so an agent can call typed
tools instead of shell commands. It exposes `part_add`, `part_list`,
`part_filter`, `part_get`, `part_update`, `part_replace`, `part_delete` and the
three `kicad_*` payload readers. `kind` selects `part`, `resistor`,
`capacitor` or `microcontroller`.

```sh
cd mcp && uv sync
pi mcp add partslib -- uv run --project "$PWD" kicad-partslib-mcp
```

The repository ships `.pi/mcp.json` for sessions started in this checkout, so
after the project is trusted the `partslib` server is available without a
user-level entry. See `mcp/README.md` for the tool list, result envelope and
`PARTSLIB_URL` handling.

## Layout

| Path | Contents |
| --- | --- |
| `config/` | Django project: settings, URLs, WSGI/ASGI entry points |
| `parts/` | Models, the resource table (`resources.py`), views, validators, migrations, tests |
| `services/` | `kicad_http_service` (KiCad payloads), the shared payload cleaner and the typed part services (CRUD and validation) |
| `bindings/` | `.kicad_httplib` files for container-side and host-side KiCad |
| `cli/` | dependency-free Node client for the catalogue API |
| `mcp/` | stdio MCP server exposing the catalogue API as tools |
| `compose.yaml`, `Containerfile`, `dev-entrypoint.sh` | Podman dev stack |

## Development

```sh
just manage test     # test suite, inside the running web container
just manage check    # Django system checks
just shell           # Django shell against the dev database
```

The dev dependencies add `ruff` and `pyright`; run them inside the container
with `uv run ruff check .`, `uv run ruff format --check .` and `uv run pyright`.

The API contract is generated from `parts/resources.py` and the payload field
tables: `GET /openapi.json` serves it, and `just manage export_schema <path>`
writes the same document for code generation. The MCP (`partslib_schema`) and
the CLI (`partslib schema`) read it from the running service.

Category `1` is resistors, category `2` is capacitors, category `3` is
microcontrollers and category `4` is every part that has none of those child
rows in `services/kicad_http_service.py` (`CATEGORIES` and `_CATEGORY_PARTS`);
another part type needs an entry in both maps, a loader that returns its models,
and a resource row in `parts/resources.py` for its catalogue endpoints.
