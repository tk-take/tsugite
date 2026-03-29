/**
 * ファイル閲覧ビュー。左右リサイズ可能な分割レイアウト。
 * 左パネル: FileTree（ディレクトリツリー）
 * 右パネル: FileContent（ファイル内容表示）
 */
import { useRef, useState } from "react";
import { useResizable } from "../../hooks/useResizable";
import { resolveRelativePath } from "../../lib/resolve-path";
import { FileContent } from "./FileContent";
import { FileTree } from "./FileTree";

export function FilesView() {
  const [selectedPath, setSelectedPath] = useState<string | null>(null);
  const containerRef = useRef<HTMLDivElement>(null);
  const { width: leftWidth, handleMouseDown } = useResizable({
    minWidth: 200,
    maxWidth: 600,
    initialWidth: 280,
    containerRef,
  });

  function handleFileSelect(path: string) {
    setSelectedPath(path);
  }

  function handleNavigate(href: string) {
    if (!selectedPath) return;
    const resolved = resolveRelativePath(href, selectedPath);
    if (resolved) setSelectedPath(resolved);
  }

  return (
    <div ref={containerRef} className="flex h-full">
      {/* Left: FileTree */}
      <div
        className="shrink-0 overflow-hidden border-r border-border bg-bg-card"
        style={{ width: leftWidth }}
      >
        <FileTree selectedPath={selectedPath} onFileSelect={handleFileSelect} />
      </div>

      {/* biome-ignore lint/a11y/noStaticElementInteractions: resize handle requires mouse interaction */}
      <div
        className="shrink-0 w-1.5 cursor-col-resize bg-transparent hover:bg-border active:bg-accent transition-colors"
        onMouseDown={handleMouseDown}
      />

      {/* Right: FileContent */}
      <div className="flex-1 min-w-0">
        {selectedPath ? (
          <FileContent filePath={selectedPath} onNavigate={handleNavigate} />
        ) : (
          <div className="flex items-center justify-center h-full text-text2">
            ファイルを選択してください
          </div>
        )}
      </div>
    </div>
  );
}
