import useSWR from "swr";
import type { FileTreeEntry } from "../lib/types";

/** 指定パス配下のディレクトリ一覧を取得するSWRフック */
export function useFileTree(path: string) {
  return useSWR<FileTreeEntry[]>(
    path ? `/files/tree?path=${encodeURIComponent(path)}` : "/files/tree",
  );
}
