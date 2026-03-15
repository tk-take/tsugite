"""FastAPI exception handlers."""

from fastapi import Request
from fastapi.responses import JSONResponse

from app.exceptions import TaskManagerError


async def task_manager_error_handler(
    request: Request, exc: TaskManagerError
) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        content={"error": exc.error_code, "message": str(exc)},
    )
