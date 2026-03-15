import { useCallback, useState } from "react";
import { DetailCreate } from "./DetailCreate.tsx";
import { QuickCreate } from "./QuickCreate.tsx";

type CreateMode = "quick" | "detail";

interface CreateViewProps {
  onTaskCreated: (taskId: string) => void;
  onCancel: () => void;
}

export function CreateView({ onTaskCreated, onCancel }: CreateViewProps) {
  const [mode, setMode] = useState<CreateMode>("quick");
  const [toast, setToast] = useState<string | null>(null);

  const handleError = useCallback((message: string) => {
    setToast(message);
    setTimeout(() => setToast(null), 3000);
  }, []);

  return (
    <div className="h-full overflow-y-auto p-8">
      <div className="max-w-2xl mx-auto">
        <h1 className="text-xl font-bold text-text mb-6">新規タスク作成</h1>

        <div className="flex gap-1 mb-6">
          <button
            type="button"
            onClick={() => setMode("quick")}
            className={`px-4 py-2 text-sm rounded-t-lg ${
              mode === "quick"
                ? "bg-bg-card text-text font-medium border border-border border-b-0"
                : "text-text2 hover:text-text"
            }`}
          >
            AIに指示
          </button>
          <button
            type="button"
            onClick={() => setMode("detail")}
            className={`px-4 py-2 text-sm rounded-t-lg ${
              mode === "detail"
                ? "bg-bg-card text-text font-medium border border-border border-b-0"
                : "text-text2 hover:text-text"
            }`}
          >
            手動入力
          </button>
        </div>

        <div className="bg-bg-card border border-border rounded-lg p-6">
          {mode === "quick" ? (
            <QuickCreate
              onCreated={onTaskCreated}
              onCancel={onCancel}
              onError={handleError}
            />
          ) : (
            <DetailCreate
              onCreated={onTaskCreated}
              onCancel={onCancel}
              onError={handleError}
            />
          )}
        </div>
      </div>

      {toast && (
        <div className="fixed top-4 right-4 bg-red-500 text-white px-4 py-2 rounded-lg shadow-lg text-sm">
          {toast}
        </div>
      )}
    </div>
  );
}
