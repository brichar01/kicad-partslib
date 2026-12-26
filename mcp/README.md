# partslib MCP

A stdio [MCP](https://modelcontextprotocol.io) server for the kicad-partslib
catalogue. It exposes the REST API as structured tools so an agent can create,
query, update and delete resistors, capacitors, microcontrollers, regulators,
inductors, connectors and generic parts without shell quoting, and read the
payloads KiCad will see.

## Prerequisites

- The partslib Django service running, usually with `just serve` from the
  repository root. `PARTSLIB_URL` defaults to `http://localhost:8000`.
- [uv](https://docs.astral.sh/uv/) and Python 3.12+.

## Install

```sh
cd mcp
uv sync
```

Run it directly to check that it starts (it speaks MCP on stdin/stdout, so it
will wait for a client):

```sh
PARTSLIB_URL=http://localhost:8000 uv run kicad-partslib-mcp
```

## Register with Pi

From this directory, add the server at the user level:

```sh
pi mcp add partslib -- uv run --project "$PWD" kicad-partslib-mcp
```

Use `pi mcp add -l ...` for a project entry instead. The repository already
ships `.pi/mcp.json` for sessions started in `kicad-partslib`; project entries
load after the project is trusted.

The entry looks like this:

```json
{
  "mcpServers": {
    "partslib": {
      "command": "uv",
      "args": ["run", "--project", "mcp", "kicad-partslib-mcp"],
      "cwd": ".",
      "env": { "PARTSLIB_URL": "http://localhost:8000" },
      "exposure": "deferred",
      "description": "Create and query resistors, capacitors, microcontrollers, regulators, inductors, connectors and generic parts in the kicad-partslib catalogue"
    }
  }
}
```

Tools are named `mcp__partslib__<tool>`. With the default `deferred` exposure,
`tool_search` loads them on demand; a script in `codemode` can also call
`searchTools("partslib")` or `tools.mcp__partslib__part_get(...)`.

## Tools

| Tool | API call |
| --- | --- |
| `part_add(kind, fields)` | `POST /<kind>/add` |
| `part_list(kind)` | `GET /<kind>/list` |
| `part_filter(kind, filters)` | `POST /<kind>/filter` |
| `part_get(kind, pn)` | `GET /<kind>/<pn>` |
| `part_update(kind, pn, fields)` | `PATCH /<kind>/<pn>` |
| `part_replace(kind, pn, fields)` | `PUT /<kind>/<pn>` |
| `part_delete(kind, pn)` | `DELETE /<kind>/<pn>` |
| `kicad_ping()` | `GET /kicad-api/v1/` |
| `partslib_schema()` | `GET /openapi.json` |
| `kicad_categories()` | `GET /kicad-api/v1/categories.json` |
| `kicad_category_parts(category_id)` | `GET /kicad-api/v1/parts/category/<id>.json` |
| `kicad_part(pn)` | `GET /kicad-api/v1/parts/<pn>.json` |

`kind` is `part`, `resistor`, `capacitor`, `microcontroller`, `regulator`,
`inductor` or `connector`.
`kind="part"` is the shared part:
adding creates only the base row, listing returns every part with a `type`
discriminator, and get/update/delete work on any part regardless of type.
Typed kinds expose their own fields. Payload field names are the model names:
resistor `value` accepts `"10k"`, capacitor `capacitance_f` accepts `"100n"`,
microcontroller `peripherals` is an array of `{name, count}` entries (ADC and
DAC entries also carry `precision_bits`), regulator voltages are in volts and
currents in amps, and schematic/footprint identifiers must exist in the
configured KiCad libraries.

## Result envelope

Success:

```json
{ "ok": true, "status": 201, "capacitor": { "pn": "C-1", "...": "..." } }
```

Failure:

```json
{
  "ok": false,
  "status": 400,
  "error": "POST /capacitor/add returned 400",
  "errors": { "dielectric": ["'X9R' is not a known dielectric ..."] },
  "retryable": false
}
```

A connection failure uses `status: null` and `retryable: true`. Tool calls do
not raise for API errors; inspect `ok` and `errors`.

## Tests

```sh
uv run pytest
```

The tests start a stub HTTP service, connect to the MCP server over stdio, and
exercise the tool boundary: routing, payloads, the result envelope and error
mapping.
