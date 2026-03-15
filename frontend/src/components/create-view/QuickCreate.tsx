import { useState } from "react";
import { useCreateTask } from "../../hooks/useCreateTask.ts";
import { ApiError } from "../../lib/api.ts";
import type { TaskPriority } from "../../lib/types.ts";

const priorities: TaskPriority[] = ["high", "medium", "low"];

interface QuickCreateProps {
  onCreated: (taskId: string) => void;
  onCancel: () => void;
  onError: (message: string) => void;
}

export function QuickCreate({
  onCreated,
  onCancel,
  onError,
}: QuickCreateProps) {
  const [text, setText] = useState("");
  const [priority, setPriority] = useState<TaskPriority>("medium");
  const [tagsInput, setTagsInput] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [validationError, setValidationError] = useState<string | null>(null);

  const { createAndDispatch } = useCreateTask();

  function extractTitle(input: string): string {
    const firstLine = input.split("\n")[0].trim();
    return firstLine.length > 50 ? firstLine.slice(0, 50) : firstLine;
  }

  function parseTags(input: string): string[] {
    return input
      .split(",")
      .map((t) => t.trim())
      .filter((t) => t.length > 0);
  }

  async function handleSubmit() {
    const trimmed = text.trim();
    if (!trimmed) {
      setValidationError("指示内容を入力してください");
      return;
    }
    setValidationError(null);
    setSubmitting(true);

    try {
      const result = await createAndDispatch({
        title: extractTitle(trimmed),
        body: trimmed,
        priority,
        tags: parseTags(tagsInput),
      });
      onCreated(result.task.id);
    } catch (e) {
      if (e instanceof ApiError) {
        onError(e.body.message);
      } else {
        onError("タスクの作成に失敗しました");
      }
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="space-y-4">
      <div>
        <textarea
          className="w-full border border-border rounded-lg p-3 bg-bg-card text-text resize-none focus:outline-none focus:ring-2 focus:ring-accent"
          rows={6}
          placeholder="AIへの指示を入力..."
          value={text}
          onChange={(e) => {
            setText(e.target.value);
            if (validationError) setValidationError(null);
          }}
        />
        {validationError && (
          <p className="text-red-500 text-sm mt-1">{validationError}</p>
        )}
      </div>

      <div className="flex gap-6">
        <div>
          <span className="block text-sm text-text2 mb-1">優先度</span>
          <div className="flex gap-1">
            {priorities.map((p) => (
              <button
                key={p}
                type="button"
                onClick={() => setPriority(p)}
                className={`px-3 py-1 text-sm rounded capitalize ${
                  priority === p
                    ? "bg-accent text-white"
                    : "bg-bg-warm text-text2 hover:bg-border"
                }`}
              >
                {p}
              </button>
            ))}
          </div>
        </div>

        <div className="flex-1">
          <label className="block text-sm text-text2 mb-1">
            タグ
            <input
              type="text"
              className="mt-1 w-full border border-border rounded px-3 py-1 text-sm bg-bg-card text-text focus:outline-none focus:ring-2 focus:ring-accent"
              placeholder="カンマ区切り（例: backend, auth）"
              value={tagsInput}
              onChange={(e) => setTagsInput(e.target.value)}
            />
          </label>
        </div>
      </div>

      <div className="flex gap-3 justify-end pt-2">
        <button
          type="button"
          onClick={onCancel}
          className="px-4 py-2 text-sm text-text2 hover:text-text"
          disabled={submitting}
        >
          キャンセル
        </button>
        <button
          type="button"
          onClick={handleSubmit}
          disabled={submitting}
          className="px-4 py-2 text-sm bg-accent text-white rounded-lg hover:opacity-90 disabled:opacity-50"
        >
          {submitting ? "作成中..." : "セッションを起動"}
        </button>
      </div>
    </div>
  );
}
