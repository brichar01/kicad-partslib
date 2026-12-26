# kicad-partslib

Django and Postgres service that serves a KiCad HTTP symbol library (a
"database library") from resistor, capacitor, microcontroller, regulator,
inductor, connector and generic part catalogues.
KiCad polls the API for a category list, part summaries and part details; each
part resolves back to the symbol in the local `benri-projects` library.

## What KiCad sees

| Endpoint | Payload |
| --- | --- |
| `GET /kicad-api/v1/` | `{"categories": "", "parts": ""}` — the keys KiCad validates |
| `GET /kicad-api/v1/categories.json` | Categories, each one a library in the Symbol Chooser (category `1` = *Resistors*, `2` = *Capacitors*, `3` = *Microcontrollers*, `4` = *Parts*, `5` = *Regulators*, `6` = *Inductors*, `7` = *Connectors*) |
| `GET /kicad-api/v1/parts/category/1.json` | One summary per part: `id`, `name`, `description`, `symbolIdStr`, `footprint_filters`, `fields` |
| `GET /kicad-api/v1/parts/<pn>.json` | Full part detail, including `symbolIdStr` |
| `GET /openapi.json` | OpenAPI 3.1 document for the catalogue and KiCad endpoints |

Three payload rules matter:

- **Every value is a string**, including ids, numbers and booleans.
- **The category summary must carry `symbolIdStr`.** KiCad caches symbols from
  that listing and does not ask for the detail endpoint for them.
- **Category `4` (`Parts`) omits the `reference` field**, so KiCad keeps the
  source symbol's prefix (`J` for a connector, `U` for an IC).

## Quick start

```sh
just serve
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

On the workspace machine the stack's lifetime belongs to a `partslib.service`
systemd user service, which brings it up at boot. Start, stop and restart it
with `systemctl --user` rather than `podman compose`: the unit only records what
its own `up -d`/`down` did, so a hand-run `podman compose stop` leaves it
reporting a stale state. `just serve` still works, but the unit is what keeps
the catalogue up.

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
| `/regulator/add` | `POST` — validate and create |
| `/regulator/list` | `GET` |
| `/regulator/filter` | `POST` |
| `/regulator/<pn>` | `GET`, `PUT`, `PATCH`, `DELETE` |
| `/inductor/add` | `POST` — validate and create |
| `/inductor/list` | `GET` |
| `/inductor/filter` | `POST` |
| `/inductor/<pn>` | `GET`, `PUT`, `PATCH`, `DELETE` |
| `/connector/add` | `POST` — validate and create |
| `/connector/list` | `GET` |
| `/connector/filter` | `POST` |
| `/connector/<pn>` | `GET`, `PUT`, `PATCH`, `DELETE` |
| `/part/add` | `POST` — create a part with only the shared fields |
| `/part/list` | `GET` |
| `/part/filter` | `POST` |
| `/part/<pn>` | `GET`, `PUT`, `PATCH`, `DELETE` |
| `/admin/` | Django admin |

The `part` endpoints operate on the fields shared by every part type (`pn`,
`mfn`, `mfn_pn`, `value`, `datasheet`, `description`, `schematic`, `footprint`,
`source`) and return a read-only `type` discriminator of `part`, `resistor`,
`capacitor`, `microcontroller`, `regulator`, `inductor` or `connector`.
Category `4` of the
KiCad library lists the parts whose type is `part`, so a part with no
type-specific library still turns up in the Symbol Chooser. Creating a typed
part goes through `/resistor/add`, `/capacitor/add`, `/microcontroller/add`,
`/regulator/add`, `/inductor/add` or `/connector/add` so its child row is
written too. `part` can
still read, patch and delete a typed part, and `part/filter` accepts `"type"`.

For `/resistor/...`, `value` accepts strings such as `"10k"`, `"4.7k"` or
`"0R"` and is stored in ohms. Capacitors use `capacitance_f`, which accepts
strings such as `"100n"` or `"4.7u"` and is stored in farads; inductors use
`inductance_h`, which accepts strings such as `"2.2u"` or `"10n"` and is stored
in henries. A raw `/part` payload takes a number for `value` because the base
column has no unit of its own. `peripherals` entries for ADC and DAC also
require `precision_bits`. Voltages are in volts, currents in amps, efficiency
in percent, switching frequency in hertz, DC resistance in ohms, connector
pitch in millimetres and temperatures in degrees Celsius. Connector `family`,
`mounting` and `orientation` are upper-cased and checked against the house
vocabularies, and `positions` must be a multiple of `rows`. Field lists are in
`/openapi.json`.
`schematic` and
`footprint` are validated against the KiCad libraries named by
`KICAD_SYMBOL_LIBRARY`, `KICAD_FOOTPRINT_LIBRARY` and `KICAD_LIBRARY`, so a
part cannot reference a symbol that does not exist.

## Client CLI

`cli/` holds a dependency-free Node client for the catalogue API. It is the
standard way for an agent to add parts: each command sends one REST request and
prints JSON, so it can be driven from a shell or codemode's `bash` tool.

```sh
cd cli && ./install.sh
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
`capacitor`, `microcontroller`, `regulator`, `inductor` or `connector`.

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
| `cli/` | dependency-free Node client for the catalogue API |
| `mcp/` | stdio MCP server exposing the catalogue API as tools |
| `compose.yaml`, `Containerfile`, `dev-entrypoint.sh` | Podman dev stack |

## Development

```sh
just manage test
just manage check
just shell
```

Inside the container: `uv run ruff check .`, `uv run ruff format --check .`
and `uv run pyright`.

The API contract is generated from `parts/resources.py` and the payload field
tables: `GET /openapi.json` serves it, and `just manage export_schema <path>`
writes the same document for code generation. The MCP (`partslib_schema`) and
the CLI (`partslib schema`) read it from the running service.

Another part type needs an entry in `CATEGORIES` and `_CATEGORY_PARTS` in
`services/kicad_http_service.py`, a loader that returns its models, and a
resource row in `parts/resources.py` for its catalogue endpoints.
