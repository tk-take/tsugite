"""Projects API endpoints."""

from fastapi import APIRouter

from app.projects import service

router = APIRouter(tags=["projects"])


@router.get("/projects")
async def list_projects():
    return service.list_projects()
