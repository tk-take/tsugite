/**
 * Kanbanボード形式のタスク一覧ビュー。
 * Todo / In Progress / Waiting / Done の4カラムにタスクを表示し、
 * ドラッグ&ドロップでステータスを変更できる（楽観的更新）。
 */
import {
  DndContext,
  type DragEndEvent,
  DragOverlay,
  type DragStartEvent,
  MouseSensor,
  TouchSensor,
  useSensor,
  useSensors,
} from "@dnd-kit/core";
import { useMemo, useState } from "react";
import { mutate } from "swr";
import { useSessions } from "../../hooks/useSessions.ts";
import { useTasks } from "../../hooks/useTasks.ts";
import { api } from "../../lib/api.ts";
import type {
  SessionResponse,
  TaskStatus,
  TaskSummary,
} from "../../lib/types.ts";
import { KanbanColumn } from "./KanbanColumn.tsx";
import { TaskCard } from "./TaskCard.tsx";

interface ListViewProps {
  onTaskSelect: (taskId: string) => void;
}

/** Kanbanに表示するカラム定義 */
const COLUMNS: { title: string; status: TaskStatus }[] = [
  { title: "Todo", status: "todo" },
  { title: "In Progress", status: "in_progress" },
  { title: "Waiting", status: "waiting" },
  { title: "Done", status: "done" },
];

export function ListView({ onTaskSelect }: ListViewProps) {
  const { data: tasks } = useTasks();
  const { data: sessions } = useSessions();

  /** 各タスクの最新セッションをマップとして算出 */
  const latestSessionByTask = useMemo(() => {
    const map = new Map<string, SessionResponse>();
    if (sessions) {
      for (const session of sessions) {
        if (!session.task_id) continue;
        const existing = map.get(session.task_id);
        if (!existing || session.started_at > existing.started_at) {
          map.set(session.task_id, session);
        }
      }
    }
    return map;
  }, [sessions]);

  /** タスクをステータスごとにグルーピング */
  const tasksByStatus = useMemo(() => {
    const grouped = new Map<string, TaskSummary[]>();
    for (const col of COLUMNS) {
      grouped.set(col.status, []);
    }
    if (tasks) {
      for (const task of tasks) {
        const bucket = grouped.get(task.status);
        if (bucket) {
          bucket.push(task);
        }
      }
    }
    return grouped;
  }, [tasks]);

  const mouseSensor = useSensor(MouseSensor, {
    activationConstraint: {
      distance: 8,
    },
  });
  const touchSensor = useSensor(TouchSensor, {
    activationConstraint: {
      delay: 200,
      tolerance: 5,
    },
  });
  const sensors = useSensors(mouseSensor, touchSensor);

  const [activeTask, setActiveTask] = useState<TaskSummary | null>(null);

  function handleDragStart(event: DragStartEvent) {
    const taskId = event.active.data.current?.taskId;
    if (taskId && tasks) {
      setActiveTask(tasks.find((t) => t.id === taskId) ?? null);
    }
  }

  async function handleArchive(taskId: string) {
    mutate(
      "/tasks",
      (current: TaskSummary[] | undefined) =>
        current?.filter((t) => t.id !== taskId),
      { revalidate: false },
    );
    try {
      await api.post(`/tasks/${taskId}/archive`);
    } finally {
      mutate("/tasks");
    }
  }

  /** ドラッグ完了時にステータスを楽観的更新し、バックエンドにPATCHリクエストを送信 */
  async function handleDragEnd(event: DragEndEvent) {
    setActiveTask(null);
    const { active, over } = event;
    if (!over) return;

    const taskId = active.data.current?.taskId;
    const currentStatus = active.data.current?.currentStatus;
    if (!taskId || !currentStatus) return;

    const newStatus = over.id as string;
    if (currentStatus === newStatus) return;

    // Optimistic update
    mutate(
      "/tasks",
      (current: TaskSummary[] | undefined) =>
        current?.map((t) =>
          t.id === taskId ? { ...t, status: newStatus as TaskStatus } : t,
        ),
      { revalidate: false },
    );

    try {
      await api.patch(`/tasks/${taskId}`, { status: newStatus });
    } finally {
      mutate("/tasks");
    }
  }

  return (
    <DndContext
      sensors={sensors}
      onDragStart={handleDragStart}
      onDragEnd={handleDragEnd}
    >
      <div className="flex gap-4 p-6 overflow-x-auto h-full">
        {COLUMNS.map((col) => (
          <KanbanColumn
            key={col.status}
            title={col.title}
            status={col.status}
            tasks={tasksByStatus.get(col.status) ?? []}
            latestSessionMap={latestSessionByTask}
            onTaskSelect={onTaskSelect}
            onArchive={handleArchive}
          />
        ))}
      </div>
      <DragOverlay dropAnimation={{ duration: 150 }}>
        {activeTask ? (
          <div className="w-72">
            <TaskCard
              task={activeTask}
              latestSession={latestSessionByTask.get(activeTask.id)}
              onClick={() => {}}
            />
          </div>
        ) : null}
      </DragOverlay>
    </DndContext>
  );
}
