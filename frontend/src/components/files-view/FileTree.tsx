/**
 * ファイルツリーコンポーネント。
 * ディレクトリはクリックで展開/折り畳み、ファイルはクリックで選択。
 */
import { useState } from "react";
import { useFileTree } from "../../hooks/useFileTree";

interface FileTreeProps {
  selectedPath: string | null;
  onFileSelect: (path: string) => void;
}

function TreeNode({
  path,
  name,
  type,
  depth,
  selectedPath,
  onFileSelect,
}: {
  path: string;
  name: string;
  type: "file" | "directory";
  depth: number;
  selectedPath: string | null;
  onFileSelect: (path: string) => void;
}) {
  const [expanded, setExpanded] = useState(false);

  if (type === "directory") {
    return (
      <div>
        <button
          type="button"
          onClick={() => setExpanded(!expanded)}
          className="w-full text-left px-3 py-1 hover:bg-bg-warm text-sm text-text flex items-center gap-1.5 transition-colors"
          style={{ paddingLeft: `${depth * 16 + 12}px` }}
        >
          <span className="text-xs shrink-0">
            {expanded ? "\u25BC" : "\u25B6"}
          </span>
          <span className="shrink-0">📁</span>
          <span className="truncate">{name}</span>
        </button>
        {expanded && (
          <TreeChildren
            path={path}
            depth={depth + 1}
            selectedPath={selectedPath}
            onFileSelect={onFileSelect}
          />
        )}
      </div>
    );
  }

  const isSelected = path === selectedPath;
  return (
    <button
      type="button"
      onClick={() => onFileSelect(path)}
      className={`w-full text-left px-3 py-1 text-sm flex items-center gap-1.5 transition-colors ${
        isSelected ? "bg-accent/10 text-accent" : "text-text hover:bg-bg-warm"
      }`}
      style={{ paddingLeft: `${depth * 16 + 12}px` }}
    >
      <span className="shrink-0 opacity-0 text-xs">{"\u25B6"}</span>
      <span className="shrink-0">📄</span>
      <span className="truncate">{name}</span>
    </button>
  );
}

function TreeChildren({
  path,
  depth,
  selectedPath,
  onFileSelect,
}: {
  path: string;
  depth: number;
  selectedPath: string | null;
  onFileSelect: (path: string) => void;
}) {
  const { data, error, isLoading } = useFileTree(path);

  if (isLoading) {
    return (
      <div
        className="text-text2 text-xs py-1"
        style={{ paddingLeft: `${depth * 16 + 12}px` }}
      >
        読み込み中...
      </div>
    );
  }
  if (error) {
    return (
      <div
        className="text-waiting text-xs py-1"
        style={{ paddingLeft: `${depth * 16 + 12}px` }}
      >
        取得失敗
      </div>
    );
  }
  if (!data?.length) {
    return (
      <div
        className="text-text2 text-xs py-1"
        style={{ paddingLeft: `${depth * 16 + 12}px` }}
      >
        空のディレクトリ
      </div>
    );
  }

  return (
    <div>
      {data.map((entry) => (
        <TreeNode
          key={entry.path}
          path={entry.path}
          name={entry.name}
          type={entry.type}
          depth={depth}
          selectedPath={selectedPath}
          onFileSelect={onFileSelect}
        />
      ))}
    </div>
  );
}

export function FileTree({ selectedPath, onFileSelect }: FileTreeProps) {
  return (
    <div className="h-full flex flex-col overflow-hidden">
      <div className="px-4 py-3 border-b border-border">
        <span className="text-sm font-medium text-text">ファイル</span>
      </div>
      <div className="flex-1 overflow-y-auto py-1">
        <TreeChildren
          path=""
          depth={0}
          selectedPath={selectedPath}
          onFileSelect={onFileSelect}
        />
      </div>
    </div>
  );
}
