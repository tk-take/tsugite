import useSWR from "swr";
import type { TaskStatus, TaskSummary } from "../lib/types.ts";

export function useTasks(status?: TaskStatus) {
  const key = status ? `/tasks?status=${status}` : "/tasks";
  return useSWR<TaskSummary[]>(key);
}
