/**
 * MDファイルビューワー。
 * TaskInfoPanelの左パネル上にオーバーレイ表示され、taskbase内のMDファイルをレンダリングする。
 * MD内のリンクをクリックすると別のMDファイルに遷移できる。
 */
import { useFile } from "../../hooks/useFile";
import { TaskContent } from "./TaskContent";

interface MdViewerProps {
  /** taskbaseルートからの相対パス */
  filePath: string;
  onClose: () => void;
  onLinkClick: (path: string) => void;
}

export function MdViewer({ filePath, onClose, onLinkClick }: MdViewerProps) {
  const { data, error, isLoading } = useFile(filePath);

  return (
    <div className="h-full flex flex-col overflow-hidden bg-bg-card">
      {/* ヘッダー */}
      <div className="flex items-center justify-between p-4 border-b border-border">
        <div className="flex items-center gap-2 min-w-0">
          <span className="font-mono text-sm text-text2 truncate">
            {filePath}
          </span>
        </div>
        <button
          type="button"
          onClick={onClose}
          className="text-text2 hover:text-text text-lg px-2"
          title="閉じる"
        >
          ×
        </button>
      </div>

      {/* コンテンツ */}
      <div className="flex-1 overflow-y-auto p-4">
        {isLoading && <div className="text-text2 text-sm">読み込み中...</div>}
        {error && (
          <div className="text-waiting text-sm">
            {error.status === 403
              ? "アクセスが許可されていないファイルです"
              : error.status === 404
                ? "ファイルが見つかりません"
                : "ファイルを読み込めませんでした"}
          </div>
        )}
        {data && (
          <TaskContent
            body={data.content}
            onLinkClick={onLinkClick}
            baseMdPath={filePath}
          />
        )}
      </div>
    </div>
  );
}
