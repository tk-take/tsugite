"""Task business logic."""

import logging
from pathlib import Path

import aiosqlite

from app import config
from app.exceptions import InvalidProjectId, TaskNotFound
from app.projects import service as project_service
from app.tasks import md_store, repository
from app.tasks.schemas import (
    TaskCreate,
    TaskDetail,
    TaskStatus,
    TaskSummary,
    TaskUpdate,
)

logger = logging.getLogger(__name__)


def _compute_md_relative_path(md_path: str) -> str | None:
    """Compute taskbase-relative path from an absolute md_path."""
    try:
        md_abs = Path(md_path).expanduser().resolve()
        return str(md_abs.relative_to(config.TASKBASE_DIR.resolve()))
    except ValueError:
        return None


class TaskService:
    def _validate_project_id(self, project_id: str | None) -> None:
        """Validate project_id against _projects.md if specified."""
        if project_id is not None and not project_service.validate_project_id(
            project_id
        ):
            raise InvalidProjectId(project_id)

    async def create_task(
        self, db: aiosqlite.Connection, create: TaskCreate
    ) -> TaskDetail:
        self._validate_project_id(create.project_id)

        max_num = await repository.get_max_task_number(db)
        task_id = f"task-{max_num + 1:03d}"

        md_path = md_store.create(
            config.TASKS_DIR,
            id=task_id,
            title=create.title,
            priority=create.priority.value,
            tags=create.tags,
            body=create.body,
            project=create.project_id,
        )

        try:
            row = await repository.insert(
                db,
                id=task_id,
                title=create.title,
                md_path=str(md_path),
                status="todo",
                priority=create.priority.value,
                tags=create.tags,
                project_id=create.project_id,
            )
        except Exception:
            if not md_store.delete(md_path):
                logger.warning("Failed to clean up MD file: %s", md_path)
            raise

        md_rel = _compute_md_relative_path(row["md_path"])
        return TaskDetail(body=create.body, md_relative_path=md_rel, **row)

    async def get_task(self, db: aiosqlite.Connection, task_id: str) -> TaskDetail:
        row = await repository.get_by_id(db, task_id)
        if row is None:
            raise TaskNotFound(task_id)

        md_rel = _compute_md_relative_path(row["md_path"])
        md_data = md_store.read_full(row["md_path"])
        if md_data is None:
            return TaskDetail(**row, md_relative_path=md_rel, md_missing=True)

        return TaskDetail(**row, body=md_data.get("body", ""), md_relative_path=md_rel)

    async def list_tasks(
        self, db: aiosqlite.Connection, status: TaskStatus | None = None
    ) -> list[TaskSummary]:
        rows = await repository.get_all(db, status=status.value if status else None)
        results = []
        for row in rows:
            missing = not md_store.exists(row["md_path"])
            md_rel = _compute_md_relative_path(row["md_path"])
            results.append(
                TaskSummary(**row, md_missing=missing, md_relative_path=md_rel)
            )
        return results

    async def update_task(
        self, db: aiosqlite.Connection, task_id: str, update: TaskUpdate
    ) -> TaskSummary:
        fields = update.model_dump(exclude_unset=True)

        if "project_id" in fields:
            self._validate_project_id(fields["project_id"])
        # Convert enums to values
        fields = {k: v.value if hasattr(v, "value") else v for k, v in fields.items()}

        row = await repository.update(db, task_id, **fields)
        if row is None:
            raise TaskNotFound(task_id)

        missing = not md_store.exists(row["md_path"])
        md_rel = _compute_md_relative_path(row["md_path"])
        return TaskSummary(**row, md_missing=missing, md_relative_path=md_rel)
