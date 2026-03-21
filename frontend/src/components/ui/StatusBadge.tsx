/**
 * タスクまたはセッションのステータスを色付きバッジで表示するコンポーネント。
 * ステータスごとに背景色・テキスト色・ラベルが定義されている。
 */
import type { SessionStatus, TaskStatus } from "../../lib/types.ts";

/** タスクステータス・セッションステータス・セッションなしを統合した型 */
type BadgeStatus = TaskStatus | SessionStatus | "no_session";

/** ステータスごとのラベル・背景色・テキスト色の定義 */
const config: Record<BadgeStatus, { label: string; bg: string; text: string }> =
  {
    running: { label: "Running", bg: "bg-active-bg", text: "text-active" },
    suspended: { label: "Waiting", bg: "bg-waiting-bg", text: "text-waiting" },
    stopped: { label: "Stopped", bg: "bg-bg-warm", text: "text-text2" },
    finished: { label: "Finished", bg: "bg-bg-warm", text: "text-text-m" },
    no_session: { label: "No Session", bg: "bg-bg-warm", text: "text-text-m" },
    backlog: { label: "Backlog", bg: "bg-bg-warm", text: "text-text2" },
    todo: { label: "Todo", bg: "bg-bg-warm", text: "text-text" },
    in_progress: {
      label: "In Progress",
      bg: "bg-active-bg",
      text: "text-active",
    },
    waiting: {
      label: "Waiting",
      bg: "bg-waiting-bg",
      text: "text-waiting",
    },
    done: { label: "Done", bg: "bg-bg-warm", text: "text-text-m" },
    archive: { label: "Archive", bg: "bg-bg-warm", text: "text-text-m" },
  };

export function StatusBadge({ status }: { status: BadgeStatus }) {
  const c = config[status];
  return (
    <span
      className={`${c.bg} ${c.text} text-xs font-medium px-2 py-0.5 rounded whitespace-nowrap`}
    >
      {c.label}
    </span>
  );
}
