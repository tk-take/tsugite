"""Domain exceptions for tsugite."""


class TaskManagerError(Exception):
    status_code: int = 500
    error_code: str = "INTERNAL_ERROR"


class TaskNotFound(TaskManagerError):
    status_code = 404
    error_code = "TASK_NOT_FOUND"

    def __init__(self, task_id: str):
        super().__init__(f"Task not found: {task_id}")


class MdFileNotFound(TaskManagerError):
    status_code = 404
    error_code = "MD_FILE_NOT_FOUND"

    def __init__(self, md_path: str):
        super().__init__(f"MD file not found: {md_path}")


class TaskNotDispatchable(TaskManagerError):
    status_code = 409
    error_code = "TASK_NOT_DISPATCHABLE"

    def __init__(self, task_id: str, current_status: str):
        super().__init__(
            f"Task {task_id} is not dispatchable "
            f"(status: {current_status}). "
            "Only 'todo' and 'in_progress' tasks can be dispatched."
        )


class SessionNotFound(TaskManagerError):
    status_code = 404
    error_code = "SESSION_NOT_FOUND"

    def __init__(self, session_id: str):
        super().__init__(f"Session not found: {session_id}")


class TmuxCommandFailed(TaskManagerError):
    status_code = 502
    error_code = "TMUX_COMMAND_FAILED"

    def __init__(self, message: str = "tmux command failed"):
        super().__init__(message)


class SessionNotResumable(TaskManagerError):
    status_code = 409
    error_code = "SESSION_NOT_RESUMABLE"

    def __init__(self, session_id: str):
        super().__init__(
            f"Session {session_id} has no Claude session ID recorded"
            " and cannot be resumed."
        )


class InvalidProjectId(TaskManagerError):
    status_code = 400
    error_code = "INVALID_PROJECT_ID"

    def __init__(self, project_id: str):
        super().__init__(f"Project not found: {project_id}")


class ActiveSessionExists(TaskManagerError):
    status_code = 409
    error_code = "ACTIVE_SESSION_EXISTS"

    def __init__(self, task_id: str, tmux_name: str):
        self.tmux_name = tmux_name
        super().__init__(
            f"Task {task_id} has an active session: {tmux_name}. "
            f"Use 'task attach {tmux_name}' to connect."
        )
