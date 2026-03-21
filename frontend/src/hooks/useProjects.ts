import useSWR from "swr";
import type { Project } from "../lib/types.ts";

/** _projects.mdからプロジェクト一覧を取得するSWRフック */
export function useProjects() {
  const { data, isLoading, error } = useSWR<Project[]>("/projects");

  return {
    projects: data ?? [],
    isLoading,
    error,
  };
}
