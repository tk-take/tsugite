/**
 * 手動入力モードのタスク作成フォーム。
 * タイトル・優先度・プロジェクト・タグ・各セクション（概要/目的/作業内容/成果物/備考）を入力し、
 * 「作成のみ」または「作成+セッション起動」で送信する。
 */
import { useState } from "react";
import { useCreateTask } from "../../hooks/useCreateTask.ts";
import { useProjects } from "../../hooks/useProjects.ts";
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
  const [projectId, setProjectId] = useState<string | null>(null);
  const [tagsInput, setTagsInput] = useState("");
  const [overview, setOverview] = useState("");
  const [purpose, setPurpose] = useState("");
  const [tasks, setTasks] = useState("");
  const [deliverables, setDeliverables] = useState("");
  const [notes, setNotes] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [validationError, setValidationError] = useState<string | null>(null);

  const { createTask, createAndDispatch } = useCreateTask();
  const { projects } = useProjects();

  function parseTags(input: string): string[] {
    return input
      .split(",")
      .map((t) => t.trim())
      .filter((t) => t.length > 0);
  }

  /** 各セクションフィールドをMarkdown形式のbodyに組み立てる */
  function buildBody(): string {
    const sections: string[] = [];
    if (overview.trim()) {
      sections.push(`## 概要\n\n${overview.trim()}`);
    }
    if (purpose.trim()) {
      sections.push(`## 目的\n\n${purpose.trim()}`);
    }
    if (tasks.trim()) {
      sections.push(`## 作業内容\n\n${tasks.trim()}`);
    }
    if (deliverables.trim()) {
      sections.push(`## 成果物\n\n${deliverables.trim()}`);
    }
    if (notes.trim()) {
      sections.push(`## 備考\n\n${notes.trim()}`);
    }
    return sections.join("\n\n");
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
      body: buildBody(),
      priority,
      tags: parseTags(tagsInput),
      project_id: projectId,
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
    <div className="flex flex-col h-full">
      {/* Meta controls bar */}
      <div className="flex items-center gap-6 px-4 py-3 border-b border-border bg-bg-warm">
        <div className="flex items-center gap-2">
          <span className="text-sm text-text2">優先度:</span>
          {priorities.map((p) => (
            <label key={p} className="flex items-center gap-1 cursor-pointer">
              <input
                type="radio"
                name="priority"
                value={p}
                checked={priority === p}
                onChange={() => setPriority(p)}
                className="accent-accent"
              />
              <span className="text-sm text-text">
                {p === "high" ? "High" : p === "medium" ? "Medium" : "Low"}
              </span>
            </label>
          ))}
        </div>
        <div className="flex items-center gap-2">
          <span className="text-sm text-text2">プロジェクト:</span>
          <select
            value={projectId ?? ""}
            onChange={(e) => setProjectId(e.target.value || null)}
            className="text-sm border border-border rounded px-2 py-1 bg-bg text-text"
          >
            <option value="">なし</option>
            {projects.map((p) => (
              <option key={p.id} value={p.id}>
                {p.name}
              </option>
            ))}
          </select>
        </div>
        <div className="flex items-center gap-2">
          <span className="text-sm text-text2">タグ:</span>
          <input
            type="text"
            className="text-sm border border-border rounded px-2 py-1 bg-bg text-text w-48"
            placeholder="カンマ区切り"
            value={tagsInput}
            onChange={(e) => setTagsInput(e.target.value)}
          />
        </div>
      </div>

      {/* Form body */}
      <div className="flex-1 overflow-y-auto p-4 space-y-4">
        {/* Title */}
        <div>
          <label className="block text-sm font-medium text-text mb-1">
            タイトル <span className="text-red-500">*</span>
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

        {/* 概要 */}
        <SectionField
          label="概要"
          placeholder="タスクの簡潔な説明"
          value={overview}
          onChange={setOverview}
          rows={2}
        />

        {/* 目的 */}
        <SectionField
          label="目的"
          placeholder="なぜこのタスクが必要か。背景や動機"
          value={purpose}
          onChange={setPurpose}
          rows={2}
        />

        {/* 作業内容 */}
        <SectionField
          label="作業内容"
          placeholder="- [ ] 具体的にやること1&#10;- [ ] 具体的にやること2"
          value={tasks}
          onChange={setTasks}
          rows={4}
        />

        {/* 成果物 */}
        <SectionField
          label="成果物"
          placeholder="完了時に何ができているか"
          value={deliverables}
          onChange={setDeliverables}
          rows={2}
        />

        {/* 備考 */}
        <SectionField
          label="備考"
          placeholder="補足情報・制約・参考リンクなど"
          value={notes}
          onChange={setNotes}
          rows={2}
        />
      </div>

      {/* Footer */}
      <div className="flex gap-3 justify-end px-4 py-3 border-t border-border">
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

/** タスク内容の各セクション（概要・目的など）の入力フィールド */
function SectionField({
  label,
  placeholder,
  value,
  onChange,
  rows,
}: {
  label: string;
  placeholder: string;
  value: string;
  onChange: (v: string) => void;
  rows: number;
}) {
  return (
    <div>
      <label className="block text-sm font-medium text-text mb-1">
        {label}
        <textarea
          className="mt-1 w-full border border-border rounded-lg p-3 bg-bg-card text-text resize-none focus:outline-none focus:ring-2 focus:ring-accent font-mono text-sm"
          rows={rows}
          placeholder={placeholder}
          value={value}
          onChange={(e) => onChange(e.target.value)}
        />
      </label>
    </div>
  );
}
