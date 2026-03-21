import type { SessionResponse } from "../../lib/types.ts";

/**
 * AIからの質問待ちプロンプト。
 * 最新セッションがsuspendedの場合に表示され、ユーザーにターミナルでの返答を促す。
 */
export function WaitingPrompt({ session }: { session: SessionResponse }) {
  return (
    <div className="bg-waiting-bg border-l-4 border-waiting p-3 mx-4 mb-4 rounded-r">
      <p className="text-sm font-medium text-waiting">AIからの質問があります</p>
      <p className="text-xs text-text2 mt-1">
        ターミナルで返答してください:{" "}
        <code className="bg-bg-warm px-1 py-0.5 rounded font-mono">
          tmux attach -t {session.tmux_name}
        </code>
      </p>
    </div>
  );
}
