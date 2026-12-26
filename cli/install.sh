#!/bin/sh
# Install the partslib command by symlinking it into a directory on PATH.
#
#   ./install.sh                     # install into ~/.local/bin
#   PARTSLIB_PREFIX=/usr/local/bin ./install.sh
#   ./install.sh --uninstall
#
# The CLI has no dependencies beyond Node 20, so there is nothing to download.

set -eu

here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
prefix=${PARTSLIB_PREFIX:-"$HOME/.local/bin"}

if [ "${1:-}" = "--uninstall" ]; then
    rm -f "$prefix/partslib"
    echo "removed $prefix/partslib"
    exit 0
fi

if ! command -v node >/dev/null 2>&1; then
    echo "error: node is required (version 20 or newer)" >&2
    exit 1
fi

major=$(node -p 'Number(process.versions.node.split(".")[0])')
if [ "$major" -lt 20 ]; then
    echo "error: node 20 or newer is required, found $(node --version)" >&2
    exit 1
fi

chmod +x "$here/partslib.mjs"
mkdir -p "$prefix"
ln -sf "$here/partslib.mjs" "$prefix/partslib"

echo "installed $prefix/partslib -> $here/partslib.mjs"
case ":$PATH:" in
    *":$prefix:"*) ;;
    *) echo "warning: $prefix is not on PATH; add it to use the partslib command" >&2 ;;
esac
