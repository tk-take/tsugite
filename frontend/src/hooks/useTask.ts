import useSWR from "swr";
import type { TaskDetail } from "../lib/types.ts";

export function useTask(taskId: string | null) {
  return useSWR<TaskDetail>(taskId ? `/tasks/${taskId}` : null);
}
