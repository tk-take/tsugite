/**
 * タスクMDファイルからの相対リンクを taskbase ルートからの相対パスに解決する。
 *
 * @param linkHref - リンクの href（例: "../projects/design.md"）
 * @param baseMdPath - 基準となるMDファイルのtaskbase相対パス（例: "tasks/task-001.md"）
 * @returns taskbaseルートからの相対パス（例: "projects/design.md"）、または null（解決不能）
 */
export function resolveRelativePath(
  linkHref: string,
  baseMdPath: string,
): string | null {
  // 外部URL（http:// 等）はリンク解決しない
  if (/^https?:\/\//.test(linkHref)) return null;

  // 基準ファイルの親ディレクトリを取得
  const baseDir = baseMdPath.substring(0, baseMdPath.lastIndexOf("/") + 1);

  // パスを結合して正規化
  const combined = baseDir + linkHref;
  const parts = combined.split("/");
  const resolved: string[] = [];

  for (const part of parts) {
    if (part === "" || part === ".") continue;
    if (part === "..") {
      if (resolved.length === 0) return null; // taskbase外への参照
      resolved.pop();
    } else {
      resolved.push(part);
    }
  }

  return resolved.join("/");
}
