export type TaskStatus =
  | "backlog"
  | "todo"
  | "in_progress"
  | "waiting"
  | "done"
  | "archive";
export type TaskPriority = "low" | "medium" | "high";
export type SessionStatus = "running" | "suspended" | "stopped" | "finished";

export interface Project {
  id: string;
  name: string;
  description: string;
}

export interface TaskSummary {
  id: string;
  title: string;
  status: TaskStatus;
  priority: TaskPriority;
  tags: string[];
  created_at: string;
  updated_at: string;
  md_path: string;
  md_missing: boolean;
  md_relative_path: string | null;
  project_id: string | null;
}

export interface TaskDetail extends TaskSummary {
  body: string;
}

export interface SessionResponse {
  id: string;
  task_id: string | null;
  tmux_name: string;
  started_at: string;
  ended_at: string | null;
  status: SessionStatus;
  status_changed_at: string | null;
  tmux_alive: boolean;
  claude_session_id: string | null;
}

export interface TaskCreateInput {
  title: string;
  body: string;
  priority?: TaskPriority;
  tags?: string[];
  project_id?: string | null;
}

export interface TaskUpdateInput {
  status?: TaskStatus;
  priority?: TaskPriority;
}

export interface WsEvent {
  type: string;
  data: Record<string, unknown>;
}

export interface SessionStatusChangedEvent extends WsEvent {
  type: "session_status_changed";
  data: {
    session_id: string;
    task_id: string;
    new_status: SessionStatus;
  };
}

export interface TaskCreatedEvent extends WsEvent {
  type: "task_created";
  data: {
    session_id: string;
    task_id: string;
  };
}

export interface FileResponse {
  path: string;
  content: string;
}
