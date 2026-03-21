/**
 * ターミナルペイン。
 * アクティブなセッション（running/suspended/stopped）がある場合はxterm.jsターミナルを表示し、
 * ない場合はTerminalPlaceholderを表示する。macOS風のタイトルバー付き。
 */
import "@xterm/xterm/css/xterm.css";

import { useRef } from "react";
import { useTerminal } from "../../hooks/useTerminal.ts";
import type { SessionResponse } from "../../lib/types.ts";
import { TerminalPlaceholder } from "./TerminalPlaceholder.tsx";

/** ターミナル接続対象となるセッションステータス */
const ACTIVE_STATUSES = new Set(["running", "suspended", "stopped"]);

interface TerminalPaneProps {
  session: SessionResponse | null;
}

export function TerminalPane({ session }: TerminalPaneProps) {
  const containerRef = useRef<HTMLDivElement>(null);

  const activeSessionId =
    session && ACTIVE_STATUSES.has(session.status) ? session.id : null;

  const { status } = useTerminal({
    sessionId: activeSessionId,
    containerRef,
  });

  const statusLabel =
    status === "connecting"
      ? "接続中..."
      : status === "connected"
        ? "接続済み"
        : status === "error"
          ? "エラー"
          : "";

  return (
    <div className="h-full flex flex-col">
      {/* macOS-style title bar */}
      <div className="flex items-center gap-2 px-4 py-3 border-b border-border bg-bg-warm">
        <span className="w-3 h-3 rounded-full bg-red-500" />
        <span className="w-3 h-3 rounded-full bg-yellow-500" />
        <span className="w-3 h-3 rounded-full bg-green-500" />
        <span className="ml-2 text-sm text-text2 font-mono">
          {session?.tmux_name ?? "セッションなし"}
        </span>
        {statusLabel && (
          <span className="text-xs text-text2 ml-auto">{statusLabel}</span>
        )}
      </div>

      {/* Terminal body or placeholder */}
      {activeSessionId ? (
        <div ref={containerRef} className="flex-1 bg-bg-terminal" />
      ) : (
        <TerminalPlaceholder />
      )}
    </div>
  );
}
