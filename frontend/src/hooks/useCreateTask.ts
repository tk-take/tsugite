import { useSWRConfig } from "swr";
import { api } from "../lib/api.ts";
import type {
  SessionResponse,
  TaskCreateInput,
  TaskDetail,
} from "../lib/types.ts";

/**
 * タスク作成のアクションを提供するフック。
 * createTask: タスクのみ作成、createAndDispatch: タスク作成後にClaude Codeセッションも起動する。
 */
export function useCreateTask() {
  const { mutate } = useSWRConfig();

  async function createTask(input: TaskCreateInput): Promise<TaskDetail> {
    const res = await api.post<TaskDetail>("/tasks", input);
    mutate(
      (key: unknown) => typeof key === "string" && key.startsWith("/tasks"),
    );
    return res;
  }

  async function createAndDispatch(
    input: TaskCreateInput,
  ): Promise<{ task: TaskDetail; session: SessionResponse }> {
    const task = await createTask(input);
    const session = await api.post<SessionResponse>(
      `/tasks/${task.id}/dispatch`,
    );
    mutate(
      (key: unknown) =>
        typeof key === "string" &&
        (key.startsWith("/tasks") || key.startsWith("/sessions")),
    );
    return { task, session };
  }

  return { createTask, createAndDispatch };
}
