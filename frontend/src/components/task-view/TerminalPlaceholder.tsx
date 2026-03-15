export function TerminalPlaceholder({ tmuxName }: { tmuxName: string | null }) {
  return (
    <div className="h-full bg-bg-warm flex flex-col">
      {/* macOS-style title bar */}
      <div className="flex items-center gap-2 px-4 py-3 border-b border-border">
        <span className="w-3 h-3 rounded-full bg-red-500" />
        <span className="w-3 h-3 rounded-full bg-yellow-500" />
        <span className="w-3 h-3 rounded-full bg-green-500" />
        <span className="ml-2 text-sm text-text2 font-mono">
          {tmuxName ?? "セッションなし"}
        </span>
      </div>

      {/* Content */}
      <div className="flex-1 flex flex-col items-center justify-center text-text2">
        <p className="text-lg mb-1">ターミナル</p>
        <p className="text-sm mb-4">Phase 5 で実装予定</p>
        {tmuxName && (
          <div className="text-sm">
            <p className="mb-1">CLIからアクセス:</p>
            <code className="bg-bg-card px-3 py-1.5 rounded font-mono text-text text-sm">
              tmux attach -t {tmuxName}
            </code>
          </div>
        )}
      </div>
    </div>
  );
}
