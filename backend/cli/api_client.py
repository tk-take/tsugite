"""REST API client for the tsugite backend."""

from typing import NoReturn

import httpx

BASE_URL = "http://localhost:8000"


def _handle_connection_error() -> NoReturn:
    import typer

    typer.echo(
        "Error: Backend is not running. Start it with: uv run uvicorn app.main:app",
        err=True,
    )
    raise typer.Exit(1)


def _handle_http_error(exc: httpx.HTTPStatusError) -> NoReturn:
    import typer

    try:
        detail = exc.response.json().get("detail", exc.response.text)
    except Exception:
        detail = exc.response.text
    typer.echo(f"Error ({exc.response.status_code}): {detail}", err=True)
    raise typer.Exit(1)


def post_task(
    title: str,
    body: str = "",
    priority: str = "medium",
    tags: list[str] | None = None,
) -> dict:
    try:
        resp = httpx.post(
            f"{BASE_URL}/tasks/",
            json={
                "title": title,
                "body": body,
                "priority": priority,
                "tags": tags or [],
            },
        )
        resp.raise_for_status()
        return resp.json()
    except httpx.ConnectError:
        _handle_connection_error()
    except httpx.HTTPStatusError as exc:
        _handle_http_error(exc)


def get_tasks(status: str | None = None) -> list[dict]:
    try:
        params = {}
        if status:
            params["status"] = status
        resp = httpx.get(f"{BASE_URL}/tasks/", params=params)
        resp.raise_for_status()
        return resp.json()
    except httpx.ConnectError:
        _handle_connection_error()
    except httpx.HTTPStatusError as exc:
        _handle_http_error(exc)


def get_task(task_id: str) -> dict:
    try:
        resp = httpx.get(f"{BASE_URL}/tasks/{task_id}")
        resp.raise_for_status()
        return resp.json()
    except httpx.ConnectError:
        _handle_connection_error()
    except httpx.HTTPStatusError as exc:
        _handle_http_error(exc)


def patch_task(task_id: str, **fields: str) -> dict:
    try:
        resp = httpx.patch(f"{BASE_URL}/tasks/{task_id}", json=fields)
        resp.raise_for_status()
        return resp.json()
    except httpx.ConnectError:
        _handle_connection_error()
    except httpx.HTTPStatusError as exc:
        _handle_http_error(exc)


def dispatch_task(task_id: str) -> dict:
    try:
        resp = httpx.post(f"{BASE_URL}/tasks/{task_id}/dispatch")
        resp.raise_for_status()
        return resp.json()
    except httpx.ConnectError:
        _handle_connection_error()
    except httpx.HTTPStatusError as exc:
        _handle_http_error(exc)


def get_sessions(status: str | None = None) -> list[dict]:
    try:
        params = {}
        if status:
            params["status"] = status
        resp = httpx.get(f"{BASE_URL}/sessions", params=params)
        resp.raise_for_status()
        return resp.json()
    except httpx.ConnectError:
        _handle_connection_error()
    except httpx.HTTPStatusError as exc:
        _handle_http_error(exc)


def get_task_sessions(task_id: str) -> list[dict]:
    try:
        resp = httpx.get(f"{BASE_URL}/tasks/{task_id}/sessions")
        resp.raise_for_status()
        return resp.json()
    except httpx.ConnectError:
        _handle_connection_error()
    except httpx.HTTPStatusError as exc:
        _handle_http_error(exc)


def get_session(session_id: str) -> dict:
    try:
        resp = httpx.get(f"{BASE_URL}/sessions/{session_id}")
        resp.raise_for_status()
        return resp.json()
    except httpx.ConnectError:
        _handle_connection_error()
    except httpx.HTTPStatusError as exc:
        _handle_http_error(exc)


def finish_session(session_id: str) -> dict:
    """POST /sessions/{session_id}/finish を呼び出す"""
    try:
        resp = httpx.post(f"{BASE_URL}/sessions/{session_id}/finish")
        resp.raise_for_status()
        return resp.json()
    except httpx.ConnectError:
        _handle_connection_error()
    except httpx.HTTPStatusError as exc:
        _handle_http_error(exc)
