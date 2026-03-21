import useSWR from "swr";
import type { TaskStatus, TaskSummary } from "../lib/types.ts";

/** タスク一覧を取得するSWRフック。statusでフィルタ可能 */
export function useTasks(status?: TaskStatus) {
  const key = status ? `/tasks?status=${status}` : "/tasks";
  return useSWR<TaskSummary[]>(key);
}
