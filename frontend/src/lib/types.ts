/** タスクのステータス。Kanbanレーンに対応する */
export type TaskStatus =
  | "backlog"
  | "todo"
  | "in_progress"
  | "waiting"
  | "done"
  | "archive";

/** タスクの優先度 */
export type TaskPriority = "low" | "medium" | "high";

/** Claude Codeセッションの状態 */
export type SessionStatus = "running" | "suspended" | "stopped" | "finished";

/** プロジェクト情報 */
export interface Project {
  id: string;
  name: string;
  description: string;
}

/** タスク一覧用の概要情報（bodyを含まない） */
export interface TaskSummary {
  id: string;
  title: string;
  status: TaskStatus;
  priority: TaskPriority;
  tags: string[];
  created_at: string;
  updated_at: string;
  completed_at: string | null;
  /** MDファイルの絶対パス（例: ~/tasks/task-001.md） */
  md_path: string;
  /** MDファイルが存在しない場合にtrue */
  md_missing: boolean;
  /** プロジェクトルートからの相対パス */
  md_relative_path: string | null;
  project_id: string | null;
}

/** タスクに紐づくリンク */
export interface LinkItem {
  label: string;
  href: string;
}

/** タスク詳細（MDファイルのbodyを含む） */
export interface TaskDetail extends TaskSummary {
  /** MDファイルのfrontmatter以降の本文 */
  body: string;
  /** frontmatterで定義されたリンク一覧 */
  links: LinkItem[];
}

/** セッション情報のAPIレスポンス */
export interface SessionResponse {
  id: string;
  task_id: string | null;
  /** tmuxセッション名（例: task-001-3） */
  tmux_name: string;
  started_at: string;
  ended_at: string | null;
  status: SessionStatus;
  /** DBのstatusと独立した、tmuxプロセスの実際の生存状態 */
  status_changed_at: string | null;
  tmux_alive: boolean;
  claude_session_id: string | null;
  session_type: string;
}

/** タスク新規作成のリクエスト */
export interface TaskCreateInput {
  title: string;
  body: string;
  priority?: TaskPriority;
  tags?: string[];
  project_id?: string | null;
}

/** タスク更新のリクエスト（部分更新） */
export interface TaskUpdateInput {
  status?: TaskStatus;
  priority?: TaskPriority;
}

/** WebSocketイベントの基底型 */
export interface WsEvent {
  type: string;
  data: Record<string, unknown>;
}

/** セッション状態変更イベント。SWRキャッシュ無効化のトリガーに使用 */
export interface SessionStatusChangedEvent extends WsEvent {
  type: "session_status_changed";
  data: {
    session_id: string;
    task_id: string;
    new_status: SessionStatus;
  };
}

/** タスク作成イベント */
export interface TaskCreatedEvent extends WsEvent {
  type: "task_created";
  data: {
    session_id: string;
    task_id: string;
  };
}

/** ファイル取得のレスポンス */
export interface FileResponse {
  path: string;
  content: string;
}

/** ディレクトリツリーのエントリ */
export interface FileTreeEntry {
  name: string;
  path: string;
  type: "file" | "directory";
}
