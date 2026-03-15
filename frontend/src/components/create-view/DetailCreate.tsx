import { useState } from "react";
import { useCreateTask } from "../../hooks/useCreateTask.ts";
import { ApiError } from "../../lib/api.ts";
import type { TaskPriority } from "../../lib/types.ts";

const priorities: TaskPriority[] = ["high", "medium", "low"];

interface DetailCreateProps {
  onCreated: (taskId: string) => void;
  onCancel: () => void;
  onError: (message: string) => void;
}

export function DetailCreate({
  onCreated,
  onCancel,
  onError,
}: DetailCreateProps) {
  const [title, setTitle] = useState("");
  const [priority, setPriority] = useState<TaskPriority>("medium");
  const [tagsInput, setTagsInput] = useState("");
  const [body, setBody] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [validationError, setValidationError] = useState<string | null>(null);

  const { createTask, createAndDispatch } = useCreateTask();

  function parseTags(input: string): string[] {
    return input
      .split(",")
      .map((t) => t.trim())
      .filter((t) => t.length > 0);
  }

  async function handleSubmit(withDispatch: boolean) {
    const trimmedTitle = title.trim();
    if (!trimmedTitle) {
      setValidationError("タイトルを入力してください");
      return;
    }
    setValidationError(null);
    setSubmitting(true);

    const input = {
      title: trimmedTitle,
      body,
      priority,
      tags: parseTags(tagsInput),
    };

    try {
      if (withDispatch) {
        const result = await createAndDispatch(input);
        onCreated(result.task.id);
      } else {
        const task = await createTask(input);
        onCreated(task.id);
      }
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
        <label className="block text-sm text-text2 mb-1">
          タイトル
          <input
            type="text"
            className="mt-1 w-full border border-border rounded-lg px-3 py-2 bg-bg-card text-text focus:outline-none focus:ring-2 focus:ring-accent"
            placeholder="タスクのタイトル"
            value={title}
            onChange={(e) => {
              setTitle(e.target.value);
              if (validationError) setValidationError(null);
            }}
          />
        </label>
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

      <div>
        <label className="block text-sm text-text2 mb-1">
          タスク内容（Markdown）
          <textarea
            className="mt-1 w-full border border-border rounded-lg p-3 bg-bg-card text-text resize-none focus:outline-none focus:ring-2 focus:ring-accent font-mono text-sm"
            rows={10}
            placeholder="タスクの詳細をMarkdownで入力..."
            value={body}
            onChange={(e) => setBody(e.target.value)}
          />
        </label>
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
          onClick={() => handleSubmit(false)}
          disabled={submitting}
          className="px-4 py-2 text-sm border border-border text-text rounded-lg hover:bg-bg-warm disabled:opacity-50"
        >
          {submitting ? "作成中..." : "作成のみ"}
        </button>
        <button
          type="button"
          onClick={() => handleSubmit(true)}
          disabled={submitting}
          className="px-4 py-2 text-sm bg-accent text-white rounded-lg hover:opacity-90 disabled:opacity-50"
        >
          {submitting ? "作成中..." : "作成+セッション起動"}
        </button>
      </div>
    </div>
  );
}
