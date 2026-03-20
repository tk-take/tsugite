"""Claude Code hooks configuration generator."""

import json
import logging
import re
from pathlib import Path

logger = logging.getLogger(__name__)

# Pattern: curl -s -X POST http://localhost:<port>/hooks/<path> ... || true
_ALLOWED_COMMAND_RE = re.compile(
    r"^curl -s -X POST http://localhost:\d+/hooks/[a-z-]+ "
    r"-H 'Content-Type: application/json' "
    r"""-d '\{"session_id": "'\$SESSION_ID'"\}' \|\| true$"""
)

_SENSITIVE_PATTERNS = (".env", ".git/", "id_rsa", "id_ed25519", ".pem", ".key")


def _validate_hook_command(command: str) -> bool:
    """Validate that a hook command matches the allowed pattern.

    Returns True if the command is safe, False otherwise.
    """
    if ".." in command:
        logger.warning("Path traversal detected in hook command: %s", command)
        return False

    for pattern in _SENSITIVE_PATTERNS:
        if pattern in command:
            logger.warning(
                "Sensitive file pattern '%s' detected in hook command: %s",
                pattern,
                command,
            )
            return False

    if not _ALLOWED_COMMAND_RE.match(command):
        logger.warning("Hook command does not match allowed pattern: %s", command)
        return False

    return True


def _build_hooks_config(port: int) -> dict:
    """Build the hooks configuration dict for Claude Code."""
    hooks = {}
    endpoints = {
        "Stop": "stop",
        "Notification": "notification",
        "UserPromptSubmit": "user-prompt-submit",
    }
    for event_name, path in endpoints.items():
        command = (
            f"curl -s -X POST http://localhost:{port}/hooks/{path} "
            f"-H 'Content-Type: application/json' "
            f"-d '{{\"session_id\": \"'$SESSION_ID'\"}}' || true"
        )
        hooks[event_name] = [
            {
                "matcher": "",
                "hooks": [
                    {
                        "type": "command",
                        "command": command,
                    }
                ],
            }
        ]
    return hooks


def _extract_commands_from_hooks(hooks_config: dict) -> list[str]:
    """Extract all command strings from a hooks configuration dict."""
    commands = []
    for event_entries in hooks_config.values():
        for entry in event_entries:
            for hook in entry.get("hooks", []):
                if hook.get("type") == "command" and "command" in hook:
                    commands.append(hook["command"])
    return commands


def ensure_hooks_config(project_dir: Path, port: int = 8000) -> None:
    """Ensure .claude/settings.json has hooks configuration.

    Reads existing settings.json, merges only the 'hooks' section, and writes back.
    Other settings are preserved. Does not touch .claude/local.settings.json.
    """
    settings_path = project_dir / ".claude" / "settings.json"
    settings_path.parent.mkdir(parents=True, exist_ok=True)

    new_hooks = _build_hooks_config(port)

    # Validate all commands before writing
    commands = _extract_commands_from_hooks(new_hooks)
    for cmd in commands:
        if not _validate_hook_command(cmd):
            logger.warning("Aborting hooks config write: invalid command detected")
            return

    existing: dict = {}
    if settings_path.exists():
        try:
            existing = json.loads(settings_path.read_text())
        except (json.JSONDecodeError, OSError):
            logger.warning("Failed to read existing %s, will overwrite", settings_path)
            existing = {}

        if "hooks" in existing:
            logger.info("Overwriting existing hooks section in %s", settings_path)

    existing["hooks"] = new_hooks
    existing.setdefault("permissions", {}).setdefault("allow", [])
    allow_list: list[str] = existing["permissions"]["allow"]
    curl_permission = "Bash(curl -s * http://localhost:*)"
    if curl_permission not in allow_list:
        allow_list.append(curl_permission)

    settings_path.write_text(json.dumps(existing, indent=2, ensure_ascii=False) + "\n")
    logger.info("Hooks config written to %s", settings_path)
