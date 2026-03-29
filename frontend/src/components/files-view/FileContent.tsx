/**
 * ファイルコンテンツ表示コンポーネント。
 * MDファイルはreact-markdownでレンダリング、その他はコードブロックで表示。
 */
import { useFile } from "../../hooks/useFile";
import { TaskContent } from "../task-view/TaskContent";

interface FileContentProps {
  filePath: string;
  onNavigate: (path: string) => void;
}

export function FileContent({ filePath, onNavigate }: FileContentProps) {
  const { data, error, isLoading } = useFile(filePath);
  const isMd = filePath.endsWith(".md");

  return (
    <div className="h-full flex flex-col overflow-hidden bg-bg-card">
      {/* ヘッダー */}
      <div className="flex items-center px-4 py-3 border-b border-border">
        <span className="font-mono text-sm text-text2 truncate">
          {filePath}
        </span>
      </div>

      {/* コンテンツ */}
      <div className="flex-1 overflow-y-auto p-4">
        {isLoading && <div className="text-text2 text-sm">読み込み中...</div>}
        {error && (
          <div className="text-waiting text-sm">
            {error.status === 404
              ? "ファイルが見つかりません"
              : "ファイルを読み込めませんでした"}
          </div>
        )}
        {data && isMd && (
          <TaskContent
            body={data.content}
            onLinkClick={onNavigate}
            baseMdPath={filePath}
          />
        )}
        {data && !isMd && (
          <pre className="bg-bg-warm rounded p-3 overflow-x-auto text-sm font-mono text-text whitespace-pre-wrap">
            <code>{data.content}</code>
          </pre>
        )}
      </div>
    </div>
  );
}
