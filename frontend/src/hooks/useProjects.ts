import useSWR from "swr";
import type { Project } from "../lib/types.ts";

export function useProjects() {
  const { data, isLoading, error } = useSWR<Project[]>("/projects");

  return {
    projects: data ?? [],
    isLoading,
    error,
  };
}
