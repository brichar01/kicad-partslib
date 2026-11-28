from __future__ import annotations

import os
from typing import Any

import httpx

DEFAULT_URL = "http://localhost:8000"
DEFAULT_TIMEOUT = 30.0


class PartslibError(Exception):
    """A failed catalogue request.

    ``status`` is the HTTP status for a rejected request, or ``None`` when the
    service could not be reached. ``errors`` carries the API's field-keyed
    validation errors when the server sent them.
    """

    def __init__(
        self,
        message: str,
        *,
        status: int | None = None,
        errors: Any = None,
        retryable: bool = False,
    ) -> None:
        super().__init__(message)
        self.status = status
        self.errors = errors
        self.retryable = retryable


def base_url() -> str:
    return os.environ.get("PARTSLIB_URL", DEFAULT_URL).rstrip("/") + "/"


def _decode(response: httpx.Response) -> Any:
    text = response.text
    if not text:
        return {}
    try:
        return response.json()
    except ValueError:
        return {"body": text}


async def request(
    method: str,
    path: str,
    payload: dict[str, Any] | None = None,
) -> tuple[int, Any]:
    url = base_url() + path.lstrip("/")

    try:
        async with httpx.AsyncClient(timeout=DEFAULT_TIMEOUT) as client:
            response = await client.request(method, url, json=payload)
    except httpx.HTTPError as exc:
        raise PartslibError(
            f"cannot reach {url}: {exc}",
            retryable=True,
        ) from exc

    data = _decode(response)
    if response.status_code >= 400:
        message = f"{method} /{path.lstrip('/')} returned {response.status_code}"
        errors: Any = None
        if isinstance(data, dict):
            if "error" in data:
                message = str(data["error"])
            errors = data.get("errors")
        raise PartslibError(
            message,
            status=response.status_code,
            errors=errors,
        )

    return response.status_code, data
