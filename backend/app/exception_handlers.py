"""FastAPI例外ハンドラ。

ドメイン例外(TaskManagerError)をHTTPレスポンスに変換する。
main.pyでapp.add_exception_handlerとして登録される。
"""

from fastapi import Request
from fastapi.responses import JSONResponse

from app.exceptions import TaskManagerError


async def task_manager_error_handler(
    request: Request, exc: TaskManagerError
) -> JSONResponse:
    """TaskManagerErrorをJSON形式のエラーレスポンスに変換する。"""
    return JSONResponse(
        status_code=exc.status_code,
        content={"error": exc.error_code, "message": str(exc)},
    )
