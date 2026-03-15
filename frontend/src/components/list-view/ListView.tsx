import { useSessions } from "../../hooks/useSessions.ts";
import { useTasks } from "../../hooks/useTasks.ts";
import type { SessionResponse } from "../../lib/types.ts";
import { TaskCard } from "./TaskCard.tsx";

interface ListViewProps {
  onTaskSelect: (taskId: string) => void;
}

export function ListView({ onTaskSelect }: ListViewProps) {
  const { data: tasks } = useTasks("in_progress");
  const { data: sessions } = useSessions();

  const latestSessionByTask = new Map<string, SessionResponse>();
  if (sessions) {
    for (const session of sessions) {
      const existing = latestSessionByTask.get(session.task_id);
      if (!existing || session.started_at > existing.started_at) {
        latestSessionByTask.set(session.task_id, session);
      }
    }
  }

  if (!tasks || tasks.length === 0) {
    return (
      <div className="flex items-center justify-center h-full text-text2">
        実行中のタスクはありません
      </div>
    );
  }

  return (
    <div className="p-6 overflow-auto h-full">
      <div className="grid grid-cols-[repeat(auto-fill,minmax(400px,1fr))] gap-4">
        {tasks.map((task) => (
          <TaskCard
            key={task.id}
            task={task}
            latestSession={latestSessionByTask.get(task.id)}
            onClick={onTaskSelect}
          />
        ))}
      </div>
    </div>
  );
}
