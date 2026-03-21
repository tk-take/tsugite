"""tsugiteバックエンドへのREST APIクライアント。

各関数はhttpxを使ってバックエンドのエンドポイントを呼び出す。
接続エラーやHTTPエラーは共通ハンドラで処理し、CLIに適切なメッセージを表示する。
"""

from typing import NoReturn

import httpx

BASE_URL = "http://localhost:8000"


def _handle_connection_error() -> NoReturn:
    """バックエンド未起動時のエラーハンドリング。"""
    import typer

    typer.echo(
        "Error: Backend is not running. Start it with: uv run uvicorn app.main:app",
        err=True,
    )
    raise typer.Exit(1)


def _handle_http_error(exc: httpx.HTTPStatusError) -> NoReturn:
    """HTTPステータスエラーのハンドリング。レスポンスからdetailを抽出して表示する。"""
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
    """新規タスクを作成する。"""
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
    """タスク一覧を取得する。statusで絞り込み可能。"""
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
    """タスク詳細を取得する。"""
    try:
        resp = httpx.get(f"{BASE_URL}/tasks/{task_id}")
        resp.raise_for_status()
        return resp.json()
    except httpx.ConnectError:
        _handle_connection_error()
    except httpx.HTTPStatusError as exc:
        _handle_http_error(exc)


def patch_task(task_id: str, **fields: str) -> dict:
    """タスクのフィールドを部分更新する。"""
    try:
        resp = httpx.patch(f"{BASE_URL}/tasks/{task_id}", json=fields)
        resp.raise_for_status()
        return resp.json()
    except httpx.ConnectError:
        _handle_connection_error()
    except httpx.HTTPStatusError as exc:
        _handle_http_error(exc)


def dispatch_task(task_id: str) -> dict:
    """タスクをディスパッチし、新規セッションを開始する。"""
    try:
        resp = httpx.post(f"{BASE_URL}/tasks/{task_id}/dispatch")
        resp.raise_for_status()
        return resp.json()
    except httpx.ConnectError:
        _handle_connection_error()
    except httpx.HTTPStatusError as exc:
        _handle_http_error(exc)


def get_sessions(status: str | None = None) -> list[dict]:
    """セッション一覧を取得する。statusで絞り込み可能。"""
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
    """タスクに紐づくセッション履歴を取得する。"""
    try:
        resp = httpx.get(f"{BASE_URL}/tasks/{task_id}/sessions")
        resp.raise_for_status()
        return resp.json()
    except httpx.ConnectError:
        _handle_connection_error()
    except httpx.HTTPStatusError as exc:
        _handle_http_error(exc)


def get_session(session_id: str) -> dict:
    """セッション詳細を取得する。"""
    try:
        resp = httpx.get(f"{BASE_URL}/sessions/{session_id}")
        resp.raise_for_status()
        return resp.json()
    except httpx.ConnectError:
        _handle_connection_error()
    except httpx.HTTPStatusError as exc:
        _handle_http_error(exc)


def finish_session(session_id: str) -> dict:
    """セッションを手動終了する。"""
    try:
        resp = httpx.post(f"{BASE_URL}/sessions/{session_id}/finish")
        resp.raise_for_status()
        return resp.json()
    except httpx.ConnectError:
        _handle_connection_error()
    except httpx.HTTPStatusError as exc:
        _handle_http_error(exc)
