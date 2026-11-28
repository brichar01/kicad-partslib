# kicad-partslib development tasks.
#
# Run from the repository root:
#   just partslib manage <args>   # any manage.py command in the dev container
#   just partslib shell           # Django shell against the dev database
#   just partslib serve           # start the stack for a local KiCad instance
#   just partslib cli-test        # run the partslib CLI tests
#   just partslib mcp-test        # run the partslib MCP server tests

set shell := ["bash", "-uc"]

root := source_directory()
compose := "podman compose -f " + quote(root / "compose.yaml")

# HTTP symbol library for a KiCad running on this host rather than in the dev
# container (the container uses bindings/benri-projects-parts.kicad_httplib).
symbol_library := "benri-projects-parts"
binding := root / "bindings" / "benri-projects-parts-local.kicad_httplib"
api_url := "http://localhost:8000/kicad-api"

# Footprint library the served symbols reference as `<library>:<footprint>`.
lib_dir := env_var_or_default("KICAD_LIB_DIR", parent_directory(root) / "kicad-libs" / "libs" / "benri-projects")
footprint_library := env_var_or_default("KICAD_LIBRARY", "benri-projects")
footprint_dir := lib_dir / "benri-projects.pretty"

default:
    @just --list --justfile {{root / "justfile"}}

# Run a manage.py command in the running dev container.
manage *args:
    {{compose}} exec web uv run manage.py {{args}}

# Open a Django shell in the running dev container.
shell *args:
    {{compose}} exec web uv run manage.py shell {{args}}

# Run the partslib CLI tests (Node 20+, no Django needed).
cli-test:
    cd {{root / "cli"}} && npm test

# Run the partslib MCP server tests (stub API, no Django needed).
mcp-test:
    cd {{root / "mcp"}} && uv run pytest -q

# Start the dev stack and register the symbol and footprint libraries with the
# local KiCad config.
serve:
    #!/usr/bin/env bash
    set -euo pipefail
    {{compose}} up -d

    cfg_root="${KICAD_CONFIG_HOME:-$HOME/.config/kicad}"
    version=""

    if [[ -d "$cfg_root" ]]; then
        version="$(find "$cfg_root" -mindepth 1 -maxdepth 1 -type d -printf '%f\n' \
            | sort -V | tail -n 1)"
    fi

    if [[ -z "$version" ]]; then
        echo "error: no KiCad config directory under $cfg_root; launch KiCad once, then re-run" >&2
        exit 1
    fi

    # Add or replace one library row. KiCad rewrites these tables itself, so
    # keep the edit line-level and leave the rest of the file untouched.
    register() {
        local table="$1" kind="$2" name="$3" type="$4" uri="$5" descr="$6"
        local row tmp line

        row="$(printf '\t(lib (name "%s") (type "%s") (uri "%s") (options "") (descr "%s"))' \
            "$name" "$type" "$uri" "$descr")"

        if [[ ! -f "$table" ]]; then
            printf '(%s_lib_table\n\t(version 7)\n)\n' "$kind" > "$table"
        fi

        if [[ "$(tail -n 1 "$table")" != ")" ]]; then
            echo "error: not registering $name: $table is not a plain $kind-lib-table" >&2
            exit 1
        fi

        tmp="$(mktemp)"

        if grep -Fq "(name \"$name\")" "$table"; then
            while IFS= read -r line; do
                if [[ "$line" == *"(name \"$name\")"* ]]; then
                    printf '%s\n' "$row"
                else
                    printf '%s\n' "$line"
                fi
            done < "$table" > "$tmp"
        else
            sed '$d' "$table" > "$tmp"
            printf '%s\n)\n' "$row" >> "$tmp"
        fi

        mv "$tmp" "$table"
    }

    cfg_dir="$cfg_root/$version"
    mkdir -p "$cfg_dir"

    register "$cfg_dir/sym-lib-table" sym \
        "{{symbol_library}}" "HTTP" "{{binding}}" \
        "kicad-partslib part library (local KiCad)"
    register "$cfg_dir/fp-lib-table" fp \
        "{{footprint_library}}" "KiCad" "{{footprint_dir}}" \
        "kicad-partslib footprint library (local KiCad)"

    for _ in {1..60}; do
        if curl -fs -o /dev/null "{{api_url}}/v1/"; then
            break
        fi
        sleep 1
    done

    echo "registered {{symbol_library}} -> {{api_url}}"
    echo "registered {{footprint_library}} -> {{footprint_dir}}"
    echo "restart KiCad if it is running; it may rewrite the library tables on exit"
