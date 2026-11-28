"""Name indexes for the KiCad symbol and footprint libraries.

A ``.kicad_sym`` file holds top-level ``(symbol "NAME" ...)`` definitions plus
nested per-unit symbols such as ``(symbol "NAME_1_1" ...)``; a ``.pretty``
footprint library is a directory of single-footprint ``.kicad_mod`` files.
Only the names matter here, so this module walks the S-expression token stream
and tracks parenthesis depth instead of building a parse tree.

Indexes are cached per file modification time, so edits to the libraries are
picked up without restarting the server.
"""

from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path

#: Quoted strings, parentheses, and bare atoms.
TOKEN_RE = re.compile(r'"(?:[^"\\]|\\.)*"|[()]|[^\s()]+')


class LibraryUnavailable(Exception):
    """Raised when a configured library file or directory cannot be read."""


def _unquote(token: str) -> str:
    if len(token) >= 2 and token[0] == token[-1] == '"':
        return re.sub(r"\\(.)", r"\1", token[1:-1])
    return token


def _names_at_depth(
    text: str, kind: str, target_depths: int | frozenset[int]
) -> frozenset[str]:
    """Collect the names of ``(kind "NAME" ...)`` lists at the target depths."""
    depths = {target_depths} if isinstance(target_depths, int) else set(target_depths)
    names: set[str] = set()
    depth = 0
    expect_name = False

    for match in TOKEN_RE.finditer(text):
        token = match.group()
        if token == "(":
            depth += 1
        elif token == ")":
            depth -= 1
        elif expect_name:
            if depth in depths:
                names.add(_unquote(token))
            expect_name = False
        elif token == kind and depth in depths:
            expect_name = True
    return frozenset(names)


@lru_cache(maxsize=32)
def _symbol_names_cached(path: str, mtime: float) -> frozenset[str]:
    del mtime  # cache key only
    try:
        text = Path(path).read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        raise LibraryUnavailable(f"cannot read symbol library {path!r}: {exc}") from exc
    return _names_at_depth(text, "symbol", 2)


def symbol_names(path: str | Path) -> frozenset[str]:
    library = Path(path)
    try:
        mtime = library.stat().st_mtime
    except OSError as exc:
        raise LibraryUnavailable(
            f"cannot read symbol library {str(library)!r}: {exc}"
        ) from exc
    return _symbol_names_cached(str(library), mtime)


@lru_cache(maxsize=32)
def _footprint_names_cached(key: tuple[tuple[str, float], ...]) -> frozenset[str]:
    names: set[str] = set()
    for path, _mtime in key:
        try:
            text = Path(path).read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            raise LibraryUnavailable(f"cannot read footprint {path!r}: {exc}") from exc
        # A footprint file may be a bare ``(footprint ...)`` or the whole thing wrapped in
        # ``(kicad_footprint_lib ...)`` by the KiCad 10.99 footprint editor, which puts the
        # name one level deeper.
        names |= _names_at_depth(text, "footprint", frozenset({1, 2}))
    return frozenset(names)


def footprint_names(directory: str | Path) -> frozenset[str]:
    library = Path(directory)

    if not library.is_dir():
        raise LibraryUnavailable(
            f"cannot read footprint library {str(library)!r}: not a directory"
        )
    key: list[tuple[str, float]] = []

    for path in sorted(library.glob("*.kicad_mod")):
        try:
            key.append((str(path), path.stat().st_mtime))
        except OSError as exc:
            raise LibraryUnavailable(
                f"cannot read footprint {str(path)!r}: {exc}"
            ) from exc
    return _footprint_names_cached(tuple(key))
