"""Integration tests for the partslib MCP server.

A stub HTTP service stands in for the Django catalogue; the MCP client talks to
the real server over stdio, so tool registration, schemas, transport and result
serialization are all exercised.
"""

from __future__ import annotations

import json
import sys
import threading
from collections.abc import AsyncIterator, Callable, Iterator
from contextlib import asynccontextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, cast

import pytest
from mcp import Client
from mcp.client.stdio import StdioServerParameters

PROJECT_ROOT = Path(__file__).resolve().parents[1]

Responder = Callable[[str, str, Any], tuple[int, Any]]


class StubServer(ThreadingHTTPServer):
    """An HTTP server whose responses and request log each test controls."""

    respond: Responder
    requests: list[dict[str, Any]]


class StubHandler(BaseHTTPRequestHandler):
    def _handle(self) -> None:
        server = cast(StubServer, self.server)
        length = int(self.headers.get("content-length") or 0)
        raw = self.rfile.read(length) if length else b""
        body = json.loads(raw) if raw else None
        server.requests.append(
            {"method": self.command, "path": self.path, "body": body}
        )

        status, payload = server.respond(self.command, self.path, body)
        self.send_response(status)
        if status == 204:
            self.end_headers()
            return

        data = json.dumps(payload).encode()
        self.send_header("content-type", "application/json")
        self.send_header("content-length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    do_GET = _handle
    do_POST = _handle
    do_PUT = _handle
    do_PATCH = _handle
    do_DELETE = _handle

    def log_message(self, format: str, *args: object) -> None:
        """Keep the stub quiet during tests."""


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.fixture
def stub_api() -> Iterator[tuple[StubServer, str]]:
    """Start a stub catalogue API and return it with its base URL."""
    server = StubServer(("127.0.0.1", 0), StubHandler)
    server.respond = lambda method, path, body: (200, {"ok": True})
    server.requests = []
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    try:
        host, port = server.server_address[:2]
        yield server, f"http://{host}:{port}"
    finally:
        server.shutdown()
        server.server_close()
        thread.join()


@asynccontextmanager
async def mcp_client(url: str) -> AsyncIterator[Client]:
    """Start the real MCP server over stdio against ``url``."""
    parameters = StdioServerParameters(
        command=sys.executable,
        args=["-c", "from kicad_partslib_mcp import main; main()"],
        env={"PARTSLIB_URL": url},
        cwd=PROJECT_ROOT,
    )
    async with Client(parameters) as client:
        yield client


async def call(
    client: Client,
    name: str,
    arguments: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Call a tool and return its structured envelope."""
    result = await client.call_tool(name, arguments or {})
    assert not result.is_error
    assert isinstance(result.structured_content, dict)
    return result.structured_content


@pytest.mark.anyio
async def test_registers_the_catalogue_tools(stub_api: tuple[StubServer, str]) -> None:
    _, url = stub_api
    async with mcp_client(url) as client:
        result = await client.list_tools()

    assert {tool.name for tool in result.tools} == {
        "part_add",
        "part_list",
        "part_filter",
        "part_get",
        "part_update",
        "part_replace",
        "part_delete",
        "partslib_schema",
        "kicad_ping",
        "kicad_categories",
        "kicad_category_parts",
        "kicad_part",
    }


@pytest.mark.anyio
async def test_add_routes_to_the_kind_endpoint(
    stub_api: tuple[StubServer, str],
) -> None:
    server, url = stub_api
    server.respond = lambda method, path, body: (
        201,
        {"capacitor": {"pn": "C-1"}},
    )

    async with mcp_client(url) as client:
        result = await call(
            client,
            "part_add",
            {"kind": "capacitor", "fields": {"pn": "C-1", "capacitance_f": "100n"}},
        )

    assert result == {
        "ok": True,
        "status": 201,
        "capacitor": {"pn": "C-1"},
    }
    assert server.requests == [
        {
            "method": "POST",
            "path": "/capacitor/add",
            "body": {"pn": "C-1", "capacitance_f": "100n"},
        }
    ]


@pytest.mark.anyio
async def test_list_and_filter_use_the_resource(
    stub_api: tuple[StubServer, str],
) -> None:
    server, url = stub_api
    server.respond = lambda method, path, body: (200, {"parts": []})

    async with mcp_client(url) as client:
        await call(client, "part_list", {"kind": "part"})
        await call(
            client,
            "part_filter",
            {"kind": "resistor", "filters": {"value": "10k"}},
        )

    assert [(request["method"], request["path"]) for request in server.requests] == [
        ("GET", "/part/list"),
        ("POST", "/resistor/filter"),
    ]
    assert server.requests[1]["body"] == {"value": "10k"}


@pytest.mark.anyio
async def test_get_update_replace_and_delete(
    stub_api: tuple[StubServer, str],
) -> None:
    server, url = stub_api
    server.respond = lambda method, path, body: (
        (204, {}) if method == "DELETE" else (200, {"part": {"pn": "R-1"}})
    )

    async with mcp_client(url) as client:
        await call(client, "part_get", {"kind": "resistor", "pn": "R-1"})
        await call(
            client,
            "part_update",
            {"kind": "resistor", "pn": "R-1", "fields": {"mfn": "Vishay"}},
        )
        await call(
            client,
            "part_replace",
            {"kind": "resistor", "pn": "R-1", "fields": {"pn": "R-1"}},
        )
        deleted = await call(client, "part_delete", {"kind": "resistor", "pn": "R-1"})

    assert [(request["method"], request["path"]) for request in server.requests] == [
        ("GET", "/resistor/R-1"),
        ("PATCH", "/resistor/R-1"),
        ("PUT", "/resistor/R-1"),
        ("DELETE", "/resistor/R-1"),
    ]
    assert deleted == {
        "ok": True,
        "status": 204,
        "deleted": "R-1",
        "resource": "resistor",
    }


@pytest.mark.anyio
async def test_http_errors_are_enveloped(stub_api: tuple[StubServer, str]) -> None:
    server, url = stub_api
    server.respond = lambda method, path, body: (
        400,
        {"errors": {"dielectric": ["'X9R' is not a known dielectric."]}},
    )

    async with mcp_client(url) as client:
        result = await call(
            client,
            "part_add",
            {"kind": "capacitor", "fields": {"pn": "C-1", "dielectric": "X9R"}},
        )

    assert result == {
        "ok": False,
        "status": 400,
        "error": "POST /capacitor/add returned 400",
        "errors": {"dielectric": ["'X9R' is not a known dielectric."]},
        "retryable": False,
    }


@pytest.mark.anyio
async def test_unreachable_service_is_retryable(
    stub_api: tuple[StubServer, str],
) -> None:
    async with mcp_client("http://127.0.0.1:1") as client:
        result = await call(client, "part_list", {"kind": "part"})

    assert result["ok"] is False
    assert result["status"] is None
    assert result["retryable"] is True
    assert result["error"].startswith("cannot reach http://127.0.0.1:1/part/list")


@pytest.mark.anyio
async def test_schema_returns_the_openapi_document(
    stub_api: tuple[StubServer, str],
) -> None:
    server, url = stub_api
    document = {"openapi": "3.1.0", "paths": {}}
    server.respond = lambda method, path, body: (200, document)

    async with mcp_client(url) as client:
        result = await call(client, "partslib_schema")

    assert result == {"ok": True, "status": 200, **document}
    assert server.requests == [
        {"method": "GET", "path": "/openapi.json", "body": None}
    ]


@pytest.mark.anyio
async def test_kicad_library_endpoints(stub_api: tuple[StubServer, str]) -> None:
    server, url = stub_api
    server.respond = lambda method, path, body: (200, {"categories": []})

    async with mcp_client(url) as client:
        await call(client, "kicad_ping")
        await call(client, "kicad_categories")
        await call(client, "kicad_category_parts", {"category_id": "2"})
        await call(client, "kicad_part", {"pn": "C/1"})

    assert [request["path"] for request in server.requests] == [
        "/kicad-api/v1/",
        "/kicad-api/v1/categories.json",
        "/kicad-api/v1/parts/category/2.json",
        "/kicad-api/v1/parts/C%2F1.json",
    ]
