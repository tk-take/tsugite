"""File serving endpoints."""

from fastapi import APIRouter, Depends, Query

from app.dependencies import get_file_service
from app.files.schemas import FileResponse
from app.files.service import FileService

router = APIRouter(prefix="/files", tags=["files"])


@router.get("/", response_model=FileResponse)
async def get_file(
    path: str = Query(..., description="taskbase内の相対パス"),
    service: FileService = Depends(get_file_service),
) -> FileResponse:
    result = service.read_file(path)
    return FileResponse(**result)
