import useSWR from "swr";
import type { FileResponse } from "../lib/types";

/** taskbase内のファイルをGET /filesで取得するSWRフック。MdViewerで使用 */
export function useFile(path: string | null) {
  return useSWR<FileResponse>(
    path ? `/files/?path=${encodeURIComponent(path)}` : null,
  );
}
