import useSWR from "swr";
import type { FileResponse } from "../lib/types";

export function useFile(path: string | null) {
  return useSWR<FileResponse>(
    path ? `/files/?path=${encodeURIComponent(path)}` : null,
  );
}
