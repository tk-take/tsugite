/**
 * サイドバーのヘッダー部分。
 * アプリロゴ + 新規作成(+)ボタン + タスク/一覧タブ切り替えを提供する。
 */

interface SidebarHeaderProps {
  sidebarTab: "tasks" | "list" | "files";
  onTabChange: (tab: "tasks" | "list" | "files") => void;
  onCreateClick: () => void;
}

export function SidebarHeader({
  sidebarTab,
  onTabChange,
  onCreateClick,
}: SidebarHeaderProps) {
  return (
    <div>
      <div className="flex items-center justify-between px-4 py-3">
        <div className="flex items-center gap-2">
          <img
            src="/tsugite_icon_transparent.png"
            alt="tsugite"
            className="w-7 h-7 rounded"
          />
          <span className="font-semibold text-text tracking-widest text-base uppercase">
            Tsugite
          </span>
        </div>
        <button
          type="button"
          onClick={onCreateClick}
          className="w-7 h-7 flex items-center justify-center rounded-md hover:bg-bg-warm text-text2 hover:text-text transition-colors"
        >
          +
        </button>
      </div>
      <div className="flex mx-4 mb-3 bg-bg-warm rounded-md p-0.5">
        <button
          type="button"
          onClick={() => onTabChange("tasks")}
          className={`flex-1 text-sm py-1 rounded transition-colors ${
            sidebarTab === "tasks"
              ? "bg-bg-card text-text font-medium shadow-sm"
              : "text-text2 hover:text-text"
          }`}
        >
          タスク
        </button>
        <button
          type="button"
          onClick={() => onTabChange("list")}
          className={`flex-1 text-sm py-1 rounded transition-colors ${
            sidebarTab === "list"
              ? "bg-bg-card text-text font-medium shadow-sm"
              : "text-text2 hover:text-text"
          }`}
        >
          一覧
        </button>
        <button
          type="button"
          onClick={() => onTabChange("files")}
          className={`flex-1 text-sm py-1 rounded transition-colors ${
            sidebarTab === "files"
              ? "bg-bg-card text-text font-medium shadow-sm"
              : "text-text2 hover:text-text"
          }`}
        >
          ファイル
        </button>
      </div>
    </div>
  );
}
