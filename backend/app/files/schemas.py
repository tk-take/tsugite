"""Pydantic models for file operations."""

from pydantic import BaseModel


class FileResponse(BaseModel):
    path: str
    content: str
