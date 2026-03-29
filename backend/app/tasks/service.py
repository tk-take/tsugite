"""タスクのビジネスロジック。

RepositoryとMD storeを組み合わせて、タスクの作成・取得・一覧・更新を行う。
DB登録失敗時のMDファイル補償削除など、整合性維持のロジックを含む。
"""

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
    """絶対パスからtaskbase相対パスを算出する。taskbase外のパスはNone。"""
    try:
        md_abs = Path(md_path).expanduser().resolve()
        return str(md_abs.relative_to(config.TASKBASE_DIR.resolve()))
    except ValueError:
        return None


class TaskService:
    """タスクCRUDのビジネスロジック。Repository + md_store を調整する。"""

    def _validate_project_id(self, project_id: str | None) -> None:
        """project_idが_projects.mdに存在するか検証する。"""
        if project_id is not None and not project_service.validate_project_id(
            project_id
        ):
            raise InvalidProjectId(project_id)

    async def create_task(
        self, db: aiosqlite.Connection, create: TaskCreate
    ) -> TaskDetail:
        """タスクを新規作成する。MDファイル作成 → DB登録の順で実行。"""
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
            # DB登録失敗時の補償: 作成済みMDファイルを削除（best-effort）
            if not md_store.delete(md_path):
                logger.warning("Failed to clean up MD file: %s", md_path)
            raise

        md_rel = _compute_md_relative_path(row["md_path"])
        return TaskDetail(body=create.body, md_relative_path=md_rel, **row)

    async def get_task(self, db: aiosqlite.Connection, task_id: str) -> TaskDetail:
        """タスク詳細を取得する。MDファイルが消失していてもmd_missing=Trueで返す。"""
        row = await repository.get_by_id(db, task_id)
        if row is None:
            raise TaskNotFound(task_id)

        md_rel = _compute_md_relative_path(row["md_path"])
        md_data = md_store.read_full(row["md_path"])
        if md_data is None:
            return TaskDetail(**row, md_relative_path=md_rel, md_missing=True)

        links = md_data.get("links") or []
        return TaskDetail(
            **row,
            body=md_data.get("body", ""),
            md_relative_path=md_rel,
            links=links,
        )

    async def list_tasks(
        self, db: aiosqlite.Connection, status: TaskStatus | None = None
    ) -> list[TaskSummary]:
        """タスク一覧を取得する。MD存在チェックはN+1だがファイル確認のみなので許容。"""
        rows = await repository.get_all(db, status=status.value if status else None)
        results = []
        for row in rows:
            missing = not md_store.exists(row["md_path"])
            md_rel = _compute_md_relative_path(row["md_path"])
            results.append(
                TaskSummary(**row, md_missing=missing, md_relative_path=md_rel)
            )
        return results

    async def archive_task(
        self, db: aiosqlite.Connection, task_id: str
    ) -> TaskSummary:
        """タスクをアーカイブする。MDファイルをarchive/に移動しstatusをarchiveに更新する。"""
        row = await repository.get_by_id(db, task_id)
        if row is None:
            raise TaskNotFound(task_id)

        archive_dir = config.TASKS_DIR / "archive"
        new_md_path = md_store.move(row["md_path"], archive_dir)

        try:
            updated = await repository.update(
                db, task_id, status="archive", md_path=str(new_md_path)
            )
        except Exception:
            # DB更新失敗時の補償: ファイルを元の場所に戻す（best-effort）
            try:
                new_md_path.rename(Path(row["md_path"]).expanduser())
            except Exception:
                logger.warning(
                    "Failed to restore MD file after archive DB error: %s",
                    new_md_path,
                )
            raise

        if updated is None:
            raise TaskNotFound(task_id)

        md_rel = _compute_md_relative_path(str(new_md_path))
        return TaskSummary(**updated, md_missing=False, md_relative_path=md_rel)

    async def update_task(
        self, db: aiosqlite.Connection, task_id: str, update: TaskUpdate
    ) -> TaskSummary:
        """タスクを部分更新する。未指定フィールドは変更しない。"""
        fields = update.model_dump(exclude_unset=True)

        if "project_id" in fields:
            self._validate_project_id(fields["project_id"])
        # enum値を文字列に変換してrepositoryに渡す
        fields = {k: v.value if hasattr(v, "value") else v for k, v in fields.items()}

        row = await repository.update(db, task_id, **fields)
        if row is None:
            raise TaskNotFound(task_id)

        missing = not md_store.exists(row["md_path"])
        md_rel = _compute_md_relative_path(row["md_path"])
        return TaskSummary(**row, md_missing=missing, md_relative_path=md_rel)
