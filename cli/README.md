# partslib CLI

A small, dependency-free Node client for the kicad-partslib catalogue API. It
is the standard way for an agent to add or inspect parts: every command sends
one REST request and prints JSON on stdout, so it composes with `jq`, shell
scripts and codemode's `bash` tool without a browser or an installed SDK.

## Install

Node 20 or newer is required. The CLI uses only the built-in `fetch`, so there
is nothing to download.

```sh
./install.sh                      # symlink into ~/.local/bin
PARTSLIB_PREFIX=/usr/local/bin ./install.sh
./install.sh --uninstall
```

Alternatively link it through npm:

```sh
npm link                          # from this directory
```

The API defaults to `http://localhost:8000`. Override it per call with
`--url`, or for the whole shell with `PARTSLIB_URL`.

## Usage

```sh
partslib <resource> <command> [payload] [options]
partslib kicad <command> [argument]
partslib schema
```

Resources are `part` (the fields shared by every part type), `resistor`,
`capacitor`, `microcontroller`, `regulator`, `inductor` and `connector`. Each
resource supports `add`, `list`, `filter`, `get`, `update` (PATCH), `replace`
(PUT) and `delete`.

```sh
# Add a microcontroller.
partslib microcontroller add --set pn=U-LPC55S69-100-LQFP --set mfn=NXP \
  --set processor='ARM Cortex-M33' --set processor_count=2 --set speed_mhz=150 \
  --set program_memory_kb=640 --set ram_kb=320 --set uart_count=8 \
  --set gpio_count=64 --set oscillator='internal RC' --set package=LQFP-100 \
  --set 'peripherals=[{"name":"ADC","count":1,"precision_bits":16}]'

# Add a regulator.
partslib regulator add --set pn=U-TLV62569DBVR --set mfn='Texas Instruments' \
  --set mfn_pn=TLV62569DBVR --set topology=BUCK --set input_voltage_min_v=2.5 \
  --set input_voltage_max_v=5.5 --set output_voltage_min_v=0.6 \
  --set output_voltage_max_v=5.5 --set output_current_max_a=2 \
  --set quiescent_current_a=0.000035 --set efficiency_pc=95 \
  --set switching_frequency_hz=1500000 --set package=SOT-23-5 \
  --set schematic=benri-projects:TLV62569DBVR \
  --set footprint=benri-projects:TLV62569DBVR

# Add a capacitor from a JSON file.
partslib capacitor add --file /tmp/cap.json

# Add one inline.
partslib capacitor add '{"pn":"C-0603-100N-50-X7R-10","mfn":"KEMET","capacitance_f":"100n","voltage_v":50,"tolerance_pc":10,"dielectric":"X7R","schematic":"benri-projects:GENERIC_CAPACITOR"}'

# Same, built up field by field (values that parse as JSON are typed).
partslib resistor add --set pn=R-0603-10K-1 --set value=10k --set power_w=0.1 \
  --set schematic=Device:R --set footprint=Resistor_SMD:R_0603_1608Metric

# Read from stdin.
cat /tmp/part.json | partslib part add

# Find and read parts.
partslib part list
partslib part filter '{"type":"capacitor"}'
partslib capacitor filter '{"dielectric":"X7R","voltage_v":50}'
partslib part get C-0603-100N-50-X7R-10

# Patch or delete.
partslib part update C-0603-100N-50-X7R-10 '{"description":"Updated"}'
partslib part delete C-0603-100N-50-X7R-10

# Check what KiCad will see.
partslib kicad categories
partslib kicad parts 2
partslib kicad part C-0603-100N-50-X7R-10

# Print the API contract (OpenAPI 3.1) for code generation or review.
partslib schema > openapi.json
```

Add a typed part through `resistor`, `capacitor`, `microcontroller`,
`regulator`, `inductor` or `connector`, not through `part`: `part add` creates
only the shared `Part` row,
and the `type` field is read-only. Use `part` for symbols that have no typed
child row (ICs, diodes and so on), or to inspect and edit the shared fields
of any part.

### Payload sources

Each source is merged over the previous one, then `--set` overrides individual
fields:

1. a JSON argument after the command,
2. `--file <path>`,
3. piped stdin when no argument or file is given,
4. `--set key=value` (repeatable).

`--set` values that parse as JSON become numbers, booleans, objects and
arrays; everything else stays a string. Use `--file` or inline JSON when the
distinction matters.

### Output and exit codes

- Success: JSON from the server on stdout, exit `0`.
- Validation or HTTP error: the server's error payload on stderr, exit `2`.
- Usage or connection error: a message on stderr, exit `1`.

## Tests

```sh
npm test
```

The tests start a local HTTP stub and exercise the argument handling, payload
merging and request shaping without a running Django service. For an end-to-end
check, start the stack with `just serve` from the repository root and run a
command such as `partslib kicad ping`.
