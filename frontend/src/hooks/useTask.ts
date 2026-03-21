import useSWR from "swr";
import type { TaskDetail } from "../lib/types.ts";

/** 指定タスクの詳細（body含む）を取得するSWRフック */
export function useTask(taskId: string | null) {
  return useSWR<TaskDetail>(taskId ? `/tasks/${taskId}` : null);
}
