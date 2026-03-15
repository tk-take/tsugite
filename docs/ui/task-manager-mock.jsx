import { useState } from "react";

// ── Mock Data ──────────────────────────────────────────────
const TASKS = [
  {
    id: "task-001",
    title: "ユーザー認証APIの実装",
    status: "waiting",
    priority: "high",
    tags: ["backend", "auth"],
    sessionName: "task-001-3",
    lastMessage: "bcryptのコスト値を10にしましたが、12に上げるべきですか？",
    terminalLines: [
      { type: "system", text: "Session task-001-3 started" },
      { type: "output", text: "$ claude --print \"$(cat ~/tasks/task-001.md)\"" },
      { type: "output", text: "" },
      { type: "ai", text: "タスクを確認しました。JWT認証APIの実装を開始します。" },
      { type: "ai", text: "まずプロジェクト構造を確認します..." },
      { type: "output", text: "$ ls -la src/auth/" },
      { type: "output", text: "total 8" },
      { type: "output", text: "drwxr-xr-x  2 user user 4096 Jan 15 10:00 ." },
      { type: "output", text: "-rw-r--r--  1 user user  256 Jan 15 10:00 __init__.py" },
      { type: "ai", text: "auth モジュールを作成し、bcrypt でパスワードハッシュ化を実装しました。" },
      { type: "output", text: "$ python -m pytest tests/auth/ -v" },
      { type: "output", text: "tests/auth/test_login.py::test_valid_login PASSED" },
      { type: "output", text: "tests/auth/test_login.py::test_invalid_password PASSED" },
      { type: "output", text: "tests/auth/test_login.py::test_hash_cost FAILED" },
      { type: "ai", text: "" },
      { type: "waiting", text: "⏳ bcryptのコスト値を10にしましたが、12に上げるべきですか？セキュリティ要件を確認させてください。" },
    ],
    mdContent: "## 目的\nJWT認証を使ったログインAPIを実装する。\n\n## 要件\n- POST /auth/login エンドポイント\n- bcryptでパスワードハッシュ化\n- アクセストークン + リフレッシュトークン\n\n## 実施ログ\n\n### セッション 1（2025-01-15）\n- プロジェクト初期セットアップ完了\n- JWTライブラリ選定 → python-jose を採用\n- /auth/login の基本実装完了、テスト未着手\n\n### セッション 2（2025-01-16）\n- テスト追加、リフレッシュトークン実装\n- TODO: エラーハンドリングの改善\n\n### セッション 3（進行中）\n- bcryptコスト値の検討中",
    sessions: [
      { name: "task-001-1", date: "2025-01-15", status: "finished" },
      { name: "task-001-2", date: "2025-01-16", status: "finished" },
      { name: "task-001-3", date: "2025-01-17", status: "suspended" },
    ],
  },
  {
    id: "task-002",
    title: "フロントエンドのダッシュボード",
    status: "active",
    priority: "medium",
    tags: ["frontend", "ui"],
    sessionName: "task-002-1",
    lastMessage: null,
    terminalLines: [
      { type: "system", text: "Session task-002-1 started" },
      { type: "output", text: "$ claude --print \"$(cat ~/tasks/task-002.md)\"" },
      { type: "ai", text: "ダッシュボードの実装を開始します。Next.js 15 + Tailwind CSS で構築します。" },
      { type: "output", text: "$ npx create-next-app@latest dashboard --typescript --tailwind" },
      { type: "output", text: "Creating a new Next.js app in /home/user/dashboard..." },
      { type: "output", text: "Installing dependencies: react, react-dom, next..." },
      { type: "output", text: "Installing devDependencies: typescript, @types/react..." },
      { type: "ai", text: "プロジェクト作成完了。コンポーネント設計に入ります。" },
      { type: "ai", text: "KanbanBoard.tsx を作成中..." },
    ],
    mdContent: "## 目的\nKanbanボード形式のダッシュボードを実装する。\n\n## 要件\n- タスク一覧表示\n- ドラッグ&ドロップ\n- リアルタイム更新",
    sessions: [{ name: "task-002-1", date: "2025-01-17", status: "running" }],
  },
  {
    id: "task-003",
    title: "Slack連携のSocket Mode",
    status: "waiting",
    priority: "high",
    tags: ["backend", "slack"],
    sessionName: "task-003-2",
    lastMessage: "SLACK_APP_TOKENが環境変数に見つかりません。",
    terminalLines: [
      { type: "system", text: "Session task-003-2 started" },
      { type: "output", text: "$ claude --print \"$(cat ~/tasks/task-003.md)\"" },
      { type: "ai", text: "Socket Mode の実装を進めます。slack-sdk を使用します。" },
      { type: "output", text: "$ pip install slack-sdk" },
      { type: "output", text: "Successfully installed slack-sdk-3.27.0" },
      { type: "output", text: "$ python -c \"import os; print(os.getenv('SLACK_APP_TOKEN'))\"" },
      { type: "output", text: "None" },
      { type: "waiting", text: "⏳ SLACK_APP_TOKENが環境変数に見つかりません。.envファイルに設定済みですか？" },
    ],
    mdContent: "## 目的\nSlack Socket Modeでメンション受信を実装する。\n\n## 要件\n- Socket Mode接続\n- メンション受信 → DB保存\n- 再接続ハンドリング",
    sessions: [
      { name: "task-003-1", date: "2025-01-16", status: "finished" },
      { name: "task-003-2", date: "2025-01-17", status: "suspended" },
    ],
  },
];

const CHATS = [
  {
    id: "slack-001",
    channel: "#dev-team",
    sender: "田中太郎",
    avatar: "田",
    message: "@bot 本番環境のDBマイグレーション、今週中にお願いできますか？スキーマ変更のPRはもうマージ済みです。",
    timestamp: "14:32",
    unread: true,
  },
  {
    id: "slack-002",
    channel: "#design",
    sender: "佐藤花子",
    avatar: "佐",
    message: "@bot ダッシュボードのモックアップ確認してもらえますか？Figmaのリンク貼っておきます。",
    timestamp: "13:15",
    unread: true,
  },
  {
    id: "slack-003",
    channel: "#backend",
    sender: "鈴木一郎",
    avatar: "鈴",
    message: "@bot CIのテストが落ちてるんだけど、認証周りの変更が原因っぽい。見てもらえる？",
    timestamp: "11:48",
    unread: false,
  },
];

// ── Colors & Tokens ────────────────────────────────────────
const C = {
  bg: "#FAF8F3", bgWarm: "#F3EDE2", bgSidebar: "#ECE6DA", bgCard: "#FFFFFF",
  bgTerminal: "#1C1917", text: "#3D3329", text2: "#8C7E6F", textM: "#B5A899",
  accent: "#8B6914", accentH: "#A37D1E", accentSoft: "#D4B96A",
  border: "#DDD5C8", borderL: "#EAE4D9",
  waiting: "#C4540A", waitingBg: "#FEF3E8",
  active: "#2D7A3A", activeBg: "#EEF7EF",
};
const ff = "'Noto Sans JP', system-ui, sans-serif";
const mono = "'JetBrains Mono', 'Fira Code', 'SF Mono', monospace";

// ── Micro Components ───────────────────────────────────────
const StatusBadge = ({ status }) => {
  const s = status === "waiting"
    ? { l: "Waiting", c: C.waiting, bg: C.waitingBg }
    : { l: "Active", c: C.active, bg: C.activeBg };
  return (
    <span style={{ display: "inline-flex", alignItems: "center", gap: 5, fontSize: 10, fontWeight: 600, color: s.c, background: s.bg, padding: "2px 8px", borderRadius: 10 }}>
      <span style={{ width: 6, height: 6, borderRadius: "50%", background: s.c, animation: status === "active" ? "pulse 2s infinite" : "none" }} />
      {s.l}
    </span>
  );
};

const PriorityDot = ({ p }) => (
  <span style={{ width: 8, height: 8, borderRadius: 2, background: { high: C.waiting, medium: C.accent, low: C.text2 }[p] || C.text2, flexShrink: 0 }} />
);

const Tag = ({ children }) => (
  <span style={{ fontSize: 10, color: C.text2, background: C.bgWarm, padding: "1px 6px", borderRadius: 4, border: `1px solid ${C.borderL}` }}>{children}</span>
);

const Btn = ({ children, primary, subtle, icon }) => (
  <button style={{
    display: "inline-flex", alignItems: "center", gap: 5, padding: "6px 14px", borderRadius: 6,
    fontSize: 12, fontWeight: 600, fontFamily: ff, whiteSpace: "nowrap", cursor: "pointer", transition: "all 0.12s",
    border: primary || subtle ? "none" : `1px solid ${C.border}`,
    background: primary ? C.accent : subtle ? "transparent" : C.bgCard,
    color: primary ? "#fff" : subtle ? C.textM : C.text,
  }}>
    {icon && <span style={{ fontSize: 13 }}>{icon}</span>}{children}
  </button>
);

// ── Sidebar ────────────────────────────────────────────────
const Sidebar = ({ tasks, chats, activeView, selectedId, onSelTask, onSelChat, onView, onNewTask }) => {
  const waiting = tasks.filter(t => t.status === "waiting");
  const active = tasks.filter(t => t.status === "active");
  const unreadCount = chats.filter(c => c.unread).length;

  return (
    <div style={{
      width: 272, minWidth: 272, height: "100vh",
      background: C.bgSidebar, borderRight: `1px solid ${C.border}`,
      display: "flex", flexDirection: "column", fontFamily: ff,
    }}>
      {/* ── Workspace Header ── */}
      <div style={{ padding: "12px 16px 10px" }}>
        <div style={{ display: "flex", alignItems: "center", gap: 10, marginBottom: 12 }}>
          <div style={{
            width: 28, height: 28, borderRadius: 8, background: C.accent,
            display: "flex", alignItems: "center", justifyContent: "center",
            color: "#fff", fontSize: 12, fontWeight: 800, letterSpacing: -0.5,
          }}>TM</div>
          <div style={{ flex: 1 }}>
            <div style={{ fontSize: 14, fontWeight: 700, color: C.text, lineHeight: 1.2 }}>Task Manager</div>
          </div>
          <button onClick={onNewTask} style={{
            width: 28, height: 28, borderRadius: 8, border: `1px solid ${C.border}`,
            background: C.bgCard, color: C.text, fontSize: 16, fontWeight: 400,
            display: "flex", alignItems: "center", justifyContent: "center",
            cursor: "pointer", transition: "all 0.12s", lineHeight: 1, fontFamily: ff,
          }}>+</button>
        </div>
        {/* Segmented Control */}
        <div style={{
          display: "flex", gap: 0, background: "rgba(0,0,0,0.06)",
          borderRadius: 8, padding: 3,
        }}>
          {[
            { k: "task", l: "タスク", badge: waiting.length > 0 ? waiting.length : null },
            { k: "chat", l: "チャット", badge: unreadCount > 0 ? unreadCount : null },
            { k: "list", l: "一覧", badge: null },
          ].map(v => (
            <button key={v.k} onClick={() => onView(v.k)} style={{
              flex: 1, padding: "6px 0", fontSize: 12,
              fontWeight: activeView === v.k ? 600 : 400,
              color: activeView === v.k ? C.text : C.text2,
              background: activeView === v.k ? C.bgCard : "transparent",
              border: "none", borderRadius: 6, cursor: "pointer", fontFamily: ff,
              boxShadow: activeView === v.k ? "0 1px 3px rgba(0,0,0,0.08)" : "none",
              transition: "all 0.15s ease",
              display: "flex", alignItems: "center", justifyContent: "center", gap: 4,
            }}>
              {v.l}
              {v.badge && (
                <span style={{
                  fontSize: 10, fontWeight: 700, color: "#fff", lineHeight: 1,
                  background: v.k === "task" ? C.waiting : C.accent,
                  borderRadius: 8, padding: "1px 5px", minWidth: 16, textAlign: "center",
                }}>{v.badge}</span>
              )}
            </button>
          ))}
        </div>
      </div>

      {/* ── Scrollable Items ── */}
      <div style={{ flex: 1, overflowY: "auto", padding: "2px 0 8px" }}>
        {/* Waiting Section */}
        {waiting.length > 0 && (
          <>
            <SideLabel color={C.waiting}>要対応</SideLabel>
            <div style={{ padding: "0 8px" }}>
              {waiting.map(t => (
                <SideTask key={t.id} task={t}
                  sel={selectedId === t.id && activeView === "task"}
                  onClick={() => onSelTask(t.id)} />
              ))}
            </div>
          </>
        )}

        {/* Active Section */}
        {active.length > 0 && (
          <>
            <SideLabel color={C.active}>実行中</SideLabel>
            <div style={{ padding: "0 8px" }}>
              {active.map(t => (
                <SideTask key={t.id} task={t}
                  sel={selectedId === t.id && activeView === "task"}
                  onClick={() => onSelTask(t.id)} />
              ))}
            </div>
          </>
        )}

        {/* Divider */}
        <div style={{ height: 1, background: C.border, margin: "8px 16px" }} />

        {/* Chat Section */}
        <SideLabel color={C.text2}>チャット</SideLabel>
        <div style={{ padding: "0 8px" }}>
          {chats.map(c => (
            <SideChat key={c.id} chat={c}
              sel={selectedId === c.id && activeView === "chat"}
              onClick={() => onSelChat(c.id)} />
          ))}
        </div>
      </div>

      {/* ── Footer ── */}
      <div style={{
        padding: "10px 16px", borderTop: `1px solid ${C.border}`,
        display: "flex", alignItems: "center", gap: 7,
      }}>
        <span style={{
          width: 8, height: 8, borderRadius: "50%", background: C.active,
          boxShadow: `0 0 0 2px ${C.bgSidebar}, 0 0 0 3px ${C.active}`,
        }} />
        <span style={{ fontSize: 11, color: C.text2, fontWeight: 500 }}>Slack 接続中</span>
      </div>
    </div>
  );
};

const SideLabel = ({ color, children }) => (
  <div style={{
    padding: "10px 16px 4px", fontSize: 11, fontWeight: 600,
    color, letterSpacing: 0.2, lineHeight: 1,
  }}>{children}</div>
);

const SideTask = ({ task, sel, onClick }) => (
  <div onClick={onClick} style={{
    padding: "8px 10px 8px 12px", borderRadius: 8, marginBottom: 2, cursor: "pointer",
    background: sel ? C.bgCard : "transparent",
    boxShadow: sel ? "0 1px 3px rgba(0,0,0,0.06)" : "none",
    borderLeft: sel ? `3px solid ${task.status === "waiting" ? C.waiting : C.active}` : "3px solid transparent",
    transition: "all 0.1s ease",
  }}>
    <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
      <div style={{ flex: 1, minWidth: 0 }}>
        <div style={{
          fontSize: 13, fontWeight: sel ? 700 : 500, color: C.text, lineHeight: 1.3,
          overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap",
        }}>{task.title}</div>
        {task.lastMessage ? (
          <div style={{
            fontSize: 12, color: task.status === "waiting" ? C.waiting : C.text2,
            lineHeight: 1.4, marginTop: 2,
            overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap",
            fontWeight: task.status === "waiting" ? 500 : 400,
          }}>{task.lastMessage}</div>
        ) : (
          <div style={{ fontSize: 12, color: C.textM, lineHeight: 1.4, marginTop: 2 }}>
            {task.sessionName}
          </div>
        )}
      </div>
      <StatusBadge status={task.status} />
    </div>
  </div>
);

const SideChat = ({ chat, sel, onClick }) => (
  <div onClick={onClick} style={{
    padding: "8px 10px 8px 12px", borderRadius: 8, marginBottom: 2, cursor: "pointer",
    background: sel ? C.bgCard : "transparent",
    boxShadow: sel ? "0 1px 3px rgba(0,0,0,0.06)" : "none",
    borderLeft: sel ? `3px solid ${C.accent}` : "3px solid transparent",
    transition: "all 0.1s ease",
  }}>
    <div style={{ display: "flex", alignItems: "flex-start", gap: 10 }}>
      <div style={{
        width: 28, height: 28, borderRadius: 6, flexShrink: 0, marginTop: 1,
        background: sel ? C.accent : C.accentSoft,
        display: "flex", alignItems: "center", justifyContent: "center",
        fontSize: 12, fontWeight: 700, color: sel ? "#fff" : C.text,
        transition: "all 0.1s ease",
      }}>{chat.avatar}</div>
      <div style={{ flex: 1, minWidth: 0 }}>
        <div style={{ display: "flex", alignItems: "center", gap: 6 }}>
          <span style={{
            fontSize: 13, fontWeight: chat.unread ? 700 : 500, color: C.text, lineHeight: 1.2,
          }}>{chat.sender}</span>
          <span style={{ fontSize: 11, color: C.textM, fontWeight: 400 }}>{chat.channel}</span>
          <span style={{ fontSize: 11, color: C.textM, marginLeft: "auto", flexShrink: 0 }}>{chat.timestamp}</span>
        </div>
        <div style={{
          fontSize: 12, color: chat.unread ? C.text2 : C.textM,
          lineHeight: 1.4, marginTop: 2,
          overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap",
          fontWeight: chat.unread ? 500 : 400,
        }}>{chat.message}</div>
      </div>
      {chat.unread && (
        <div style={{
          width: 8, height: 8, borderRadius: "50%",
          background: C.accent, flexShrink: 0, marginTop: 6,
        }} />
      )}
    </div>
  </div>
);

// ── Task View (Left-Right) ─────────────────────────────────
const TaskView = ({ task }) => {
  const [termInput, setTermInput] = useState("");
  const [infoTab, setInfoTab] = useState("md");

  if (!task) return (
    <div style={{ flex: 1, display: "flex", alignItems: "center", justifyContent: "center", color: C.textM, fontFamily: ff }}>
      サイドバーからタスクを選択
    </div>
  );

  return (
    <div style={{ flex: 1, display: "flex", fontFamily: ff, overflow: "hidden" }}>
      {/* ── Left Panel: Task Info ── */}
      <div style={{ width: "38%", minWidth: 320, maxWidth: 480, display: "flex", flexDirection: "column", borderRight: `1px solid ${C.border}`, background: C.bg }}>
        {/* Header */}
        <div style={{ padding: "14px 18px 10px", borderBottom: `1px solid ${C.border}` }}>
          <div style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 6 }}>
            <span style={{ fontSize: 10, color: C.textM, fontFamily: mono }}>{task.id}</span>
            <StatusBadge status={task.status} />
            <PriorityDot p={task.priority} />
          </div>
          <h2 style={{ fontSize: 16, fontWeight: 700, color: C.text, margin: "0 0 6px" }}>{task.title}</h2>
          <div style={{ display: "flex", gap: 4, flexWrap: "wrap" }}>
            {task.tags.map(t => <Tag key={t}>{t}</Tag>)}
          </div>
        </div>

        {/* Tabs */}
        <div style={{ display: "flex", borderBottom: `1px solid ${C.border}`, padding: "0 18px" }}>
          {[{ k: "md", l: "タスク内容" }, { k: "sessions", l: "セッション履歴" }].map(t => (
            <button key={t.k} onClick={() => setInfoTab(t.k)} style={{
              padding: "8px 12px", fontSize: 11, fontWeight: infoTab === t.k ? 700 : 500,
              color: infoTab === t.k ? C.accent : C.text2,
              borderBottom: infoTab === t.k ? `2px solid ${C.accent}` : "2px solid transparent",
              background: "transparent", border: "none", cursor: "pointer", fontFamily: ff, marginBottom: -1,
            }}>{t.l}</button>
          ))}
        </div>

        {/* Content */}
        <div style={{ flex: 1, overflowY: "auto", padding: "14px 18px" }}>
          {infoTab === "md" ? (
            <div style={{ fontSize: 12, color: C.text, lineHeight: 1.8, whiteSpace: "pre-wrap" }}>
              {task.mdContent.split("\n").map((line, i) => {
                if (line.startsWith("## ")) return <div key={i} style={{ fontSize: 13, fontWeight: 700, color: C.text, marginTop: i > 0 ? 14 : 0, marginBottom: 4 }}>{line.replace("## ", "")}</div>;
                if (line.startsWith("### ")) return <div key={i} style={{ fontSize: 12, fontWeight: 600, color: C.accent, marginTop: 10, marginBottom: 2 }}>{line.replace("### ", "")}</div>;
                if (line.startsWith("- ")) return <div key={i} style={{ paddingLeft: 12, position: "relative" }}><span style={{ position: "absolute", left: 0, color: C.textM }}>·</span>{line.replace("- ", "")}</div>;
                return <div key={i}>{line || "\u00A0"}</div>;
              })}
            </div>
          ) : (
            <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
              {task.sessions.map((s, i) => (
                <div key={i} style={{
                  padding: "8px 12px", borderRadius: 6,
                  background: s.status === "suspended" ? C.waitingBg : s.status === "running" ? C.activeBg : C.bgWarm,
                  border: `1px solid ${C.borderL}`,
                }}>
                  <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
                    <span style={{ fontFamily: mono, fontSize: 11, fontWeight: 600, color: C.text }}>{s.name}</span>
                    <span style={{ fontSize: 10, color: C.textM }}>{s.date}</span>
                    <span style={{ marginLeft: "auto", fontSize: 10, fontWeight: 600, color: s.status === "running" ? C.active : s.status === "suspended" ? C.waiting : C.textM }}>{s.status}</span>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Waiting prompt */}
        {task.status === "waiting" && (
          <div style={{ padding: "10px 18px", borderTop: `1px solid ${C.border}`, background: C.waitingBg }}>
            <div style={{ fontSize: 11, fontWeight: 600, color: C.waiting, marginBottom: 4 }}>⏳ AIからの質問</div>
            <div style={{ fontSize: 12, color: C.text, lineHeight: 1.5 }}>{task.lastMessage}</div>
          </div>
        )}
      </div>

      {/* ── Right Panel: Terminal ── */}
      <div style={{ flex: 1, display: "flex", flexDirection: "column", background: C.bgTerminal, overflow: "hidden" }}>
        <div style={{ padding: "7px 14px", background: "#292524", borderBottom: "1px solid #3D3835", display: "flex", alignItems: "center", gap: 8 }}>
          <div style={{ display: "flex", gap: 5 }}>
            <span style={{ width: 10, height: 10, borderRadius: "50%", background: "#EF4444" }} />
            <span style={{ width: 10, height: 10, borderRadius: "50%", background: "#EAB308" }} />
            <span style={{ width: 10, height: 10, borderRadius: "50%", background: "#22C55E" }} />
          </div>
          <span style={{ fontSize: 11, color: "#A8A29E", fontFamily: mono }}>tmux: {task.sessionName}</span>
          <span style={{ marginLeft: "auto", fontSize: 10, fontWeight: 600, fontFamily: mono, color: task.status === "waiting" ? "#FB923C" : C.active }}>
            {task.status === "waiting" ? "⏳ waiting for input" : "● running"}
          </span>
        </div>

        <div style={{ flex: 1, overflowY: "auto", padding: "10px 14px", fontFamily: mono, fontSize: 12, lineHeight: 1.7 }}>
          {task.terminalLines.map((line, i) => (
            <div key={i}>
              {line.type === "system" && <span style={{ color: "#6B7280" }}>--- {line.text} ---</span>}
              {line.type === "output" && <span style={{ color: "#D6D3D1" }}>{line.text}</span>}
              {line.type === "ai" && <span style={{ color: "#A3E635" }}>{line.text}</span>}
              {line.type === "waiting" && <span style={{ color: "#FB923C", fontWeight: 600 }}>{line.text}</span>}
            </div>
          ))}
        </div>

        <div style={{ padding: "8px 14px", borderTop: "1px solid #3D3835", display: "flex", alignItems: "center", gap: 8 }}>
          <span style={{ color: "#22C55E", fontFamily: mono, fontSize: 13 }}>❯</span>
          <input value={termInput} onChange={e => setTermInput(e.target.value)}
            placeholder={task.status === "waiting" ? "返答を入力して Enter..." : "コマンドを入力..."}
            style={{ flex: 1, background: "transparent", border: "none", color: "#F5F5F4", fontSize: 12, fontFamily: mono, outline: "none" }}
          />
        </div>
      </div>
    </div>
  );
};

// ── Chat View (Widescreen) ─────────────────────────────────
const ChatView = ({ chat }) => {
  const [reply, setReply] = useState("");

  if (!chat) return (
    <div style={{ flex: 1, display: "flex", alignItems: "center", justifyContent: "center", color: C.textM, fontFamily: ff }}>
      サイドバーからチャットを選択
    </div>
  );

  return (
    <div style={{ flex: 1, display: "flex", fontFamily: ff, overflow: "hidden" }}>
      {/* Main chat area */}
      <div style={{ flex: 1, display: "flex", flexDirection: "column", background: C.bg }}>
        <div style={{ padding: "12px 20px", borderBottom: `1px solid ${C.border}`, display: "flex", alignItems: "center", gap: 10 }}>
          <div style={{ width: 32, height: 32, borderRadius: "50%", background: C.accentSoft, display: "flex", alignItems: "center", justifyContent: "center", fontWeight: 700, color: C.text, fontSize: 13 }}>{chat.avatar}</div>
          <div>
            <div style={{ fontSize: 14, fontWeight: 700, color: C.text }}>{chat.sender}</div>
            <div style={{ fontSize: 11, color: C.textM }}>{chat.channel} · {chat.timestamp}</div>
          </div>
        </div>

        <div style={{ flex: 1, overflowY: "auto", padding: 20 }}>
          <div style={{ maxWidth: 600, background: C.bgCard, border: `1px solid ${C.borderL}`, borderRadius: 10, padding: 16 }}>
            <div style={{ fontSize: 13, color: C.text, lineHeight: 1.7 }}>{chat.message}</div>
          </div>
        </div>

        <div style={{ borderTop: `1px solid ${C.border}`, background: C.bgWarm, padding: "12px 20px" }}>
          <textarea value={reply} onChange={e => setReply(e.target.value)} placeholder="返信を入力..." rows={3}
            style={{ width: "100%", padding: "10px 14px", borderRadius: 8, border: `1px solid ${C.border}`, background: C.bgCard, fontSize: 13, fontFamily: ff, color: C.text, resize: "none", outline: "none", boxSizing: "border-box" }}
          />
          <div style={{ display: "flex", gap: 8, marginTop: 8 }}>
            <Btn primary icon="↩">返信する</Btn>
            <Btn icon="✨">AIで文章生成</Btn>
            <Btn icon="📋">タスクに変換</Btn>
            <div style={{ flex: 1 }} />
            <Btn subtle>スキップ</Btn>
          </div>
        </div>
      </div>

      {/* Context sidebar */}
      <div style={{ width: 260, borderLeft: `1px solid ${C.border}`, background: C.bgWarm, padding: 16, overflowY: "auto" }}>
        <div style={{ fontSize: 10, fontWeight: 700, color: C.text2, textTransform: "uppercase", letterSpacing: 0.8, marginBottom: 12 }}>コンテキスト</div>
        <div style={{ background: C.bgCard, borderRadius: 8, padding: 12, border: `1px solid ${C.borderL}`, marginBottom: 10 }}>
          <div style={{ fontSize: 11, fontWeight: 600, color: C.text, marginBottom: 4 }}>送信元</div>
          <div style={{ fontSize: 12, color: C.text2 }}>{chat.sender}</div>
          <div style={{ fontSize: 12, color: C.text2 }}>{chat.channel}</div>
        </div>
        <div style={{ background: C.bgCard, borderRadius: 8, padding: 12, border: `1px solid ${C.borderL}` }}>
          <div style={{ fontSize: 11, fontWeight: 600, color: C.text, marginBottom: 4 }}>関連タスク</div>
          <div style={{ fontSize: 12, color: C.textM, fontStyle: "italic" }}>なし</div>
        </div>
      </div>
    </div>
  );
};

// ── List View ──────────────────────────────────────────────
const ListView = ({ tasks, onSelTask }) => {
  const items = tasks.filter(t => t.status === "active" || t.status === "waiting");
  return (
    <div style={{ flex: 1, overflowY: "auto", fontFamily: ff, background: C.bg, padding: "20px 28px" }}>
      <div style={{ display: "flex", alignItems: "center", gap: 10, marginBottom: 16 }}>
        <h2 style={{ fontSize: 16, fontWeight: 700, color: C.text, margin: 0 }}>進行中のタスク</h2>
        <span style={{ fontSize: 12, color: C.textM }}>{items.length} 件</span>
      </div>
      <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fill, minmax(400px, 1fr))", gap: 12 }}>
        {items.map(task => (
          <div key={task.id} onClick={() => onSelTask(task.id)} style={{
            background: C.bgCard, border: `1px solid ${C.borderL}`, borderRadius: 10, padding: 16,
            cursor: "pointer", transition: "all 0.12s",
          }}
            onMouseEnter={e => { e.currentTarget.style.borderColor = C.accent; e.currentTarget.style.boxShadow = "0 2px 12px rgba(139,105,20,0.07)"; }}
            onMouseLeave={e => { e.currentTarget.style.borderColor = C.borderL; e.currentTarget.style.boxShadow = "none"; }}
          >
            <div style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 8 }}>
              <PriorityDot p={task.priority} />
              <span style={{ fontSize: 14, fontWeight: 700, color: C.text, flex: 1 }}>{task.title}</span>
              <StatusBadge status={task.status} />
            </div>
            <div style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 8, paddingLeft: 16 }}>
              <span style={{ fontSize: 10, color: C.textM, fontFamily: mono }}>{task.id}</span>
              <span style={{ fontSize: 10, color: C.textM }}>·</span>
              <span style={{ fontSize: 10, color: C.textM }}>{task.sessionName}</span>
              <div style={{ display: "flex", gap: 3, marginLeft: "auto" }}>{task.tags.map(t => <Tag key={t}>{t}</Tag>)}</div>
            </div>
            {task.lastMessage && (
              <div style={{
                fontSize: 11, lineHeight: 1.5, marginLeft: 16,
                color: task.status === "waiting" ? C.waiting : C.text2,
                background: task.status === "waiting" ? C.waitingBg : C.bgWarm,
                padding: "6px 10px", borderRadius: 6,
              }}>
                {task.status === "waiting" && "⏳ "}{task.lastMessage}
              </div>
            )}
          </div>
        ))}
      </div>
    </div>
  );
};

// ── New Task View ──────────────────────────────────────────
const NewTaskView = ({ onCancel }) => {
  const [mode, setMode] = useState("quick"); // "quick" | "detail"
  const [prompt, setPrompt] = useState("");
  const [title, setTitle] = useState("");
  const [priority, setPriority] = useState("medium");
  const [tags, setTags] = useState("");
  const [body, setBody] = useState("");

  return (
    <div style={{ flex: 1, display: "flex", fontFamily: ff, overflow: "hidden", background: C.bg }}>
      <div style={{ flex: 1, maxWidth: 720, margin: "0 auto", padding: "32px 40px", overflowY: "auto" }}>
        {/* Header */}
        <div style={{ marginBottom: 24 }}>
          <div style={{ display: "flex", alignItems: "center", gap: 12, marginBottom: 4 }}>
            <h2 style={{ fontSize: 18, fontWeight: 700, color: C.text, margin: 0 }}>新規タスク</h2>
          </div>
          <p style={{ fontSize: 13, color: C.text2, margin: 0 }}>
            AIに指示してセッションを起動するか、手動で詳細を入力できます
          </p>
        </div>

        {/* Mode Switch */}
        <div style={{
          display: "flex", gap: 0, background: "rgba(0,0,0,0.05)",
          borderRadius: 10, padding: 3, marginBottom: 24, maxWidth: 320,
        }}>
          {[
            { k: "quick", l: "AIに指示", icon: "⚡" },
            { k: "detail", l: "手動入力", icon: "📝" },
          ].map(m => (
            <button key={m.k} onClick={() => setMode(m.k)} style={{
              flex: 1, padding: "8px 16px", fontSize: 13, fontWeight: mode === m.k ? 600 : 400,
              color: mode === m.k ? C.text : C.text2,
              background: mode === m.k ? C.bgCard : "transparent",
              border: "none", borderRadius: 8, cursor: "pointer", fontFamily: ff,
              boxShadow: mode === m.k ? "0 1px 4px rgba(0,0,0,0.08)" : "none",
              transition: "all 0.15s ease",
              display: "flex", alignItems: "center", justifyContent: "center", gap: 6,
            }}>
              <span>{m.icon}</span>{m.l}
            </button>
          ))}
        </div>

        {/* ── Quick Mode: AI Prompt ── */}
        {mode === "quick" && (
          <div>
            <div style={{
              background: C.bgCard, border: `1px solid ${C.borderL}`,
              borderRadius: 12, padding: 20, marginBottom: 16,
            }}>
              <label style={{ fontSize: 12, fontWeight: 600, color: C.text, display: "block", marginBottom: 8 }}>
                Claude Code への指示
              </label>
              <textarea
                value={prompt}
                onChange={e => setPrompt(e.target.value)}
                placeholder={"例: JWT認証を使ったログインAPIを実装して。\nbcryptでハッシュ化、リフレッシュトークンも対応。\nテストも書いてね。"}
                rows={6}
                style={{
                  width: "100%", padding: "12px 14px", borderRadius: 8,
                  border: `1px solid ${C.border}`, background: C.bg,
                  fontSize: 13, fontFamily: ff, color: C.text, resize: "vertical",
                  outline: "none", lineHeight: 1.7, boxSizing: "border-box",
                }}
              />
              <div style={{ fontSize: 11, color: C.textM, marginTop: 8, lineHeight: 1.5 }}>
                入力した内容がそのまま Claude Code に渡されます。MDファイルが自動生成され、新しい tmux セッションが起動します。
              </div>
            </div>

            {/* Optional quick settings */}
            <div style={{
              background: C.bgCard, border: `1px solid ${C.borderL}`,
              borderRadius: 12, padding: 16, marginBottom: 24,
            }}>
              <div style={{ fontSize: 12, fontWeight: 600, color: C.text2, marginBottom: 10 }}>
                オプション
              </div>
              <div style={{ display: "flex", gap: 12, flexWrap: "wrap" }}>
                <div style={{ flex: 1, minWidth: 140 }}>
                  <label style={{ fontSize: 11, color: C.text2, display: "block", marginBottom: 4 }}>優先度</label>
                  <div style={{ display: "flex", gap: 6 }}>
                    {["high", "medium", "low"].map(p => (
                      <button key={p} onClick={() => setPriority(p)} style={{
                        padding: "5px 12px", fontSize: 12, borderRadius: 6, cursor: "pointer",
                        fontFamily: ff, fontWeight: priority === p ? 600 : 400, transition: "all 0.1s",
                        border: priority === p ? `1.5px solid ${{ high: C.waiting, medium: C.accent, low: C.text2 }[p]}` : `1px solid ${C.border}`,
                        background: priority === p ? { high: C.waitingBg, medium: "#FDF8ED", low: C.bgWarm }[p] : C.bgCard,
                        color: priority === p ? { high: C.waiting, medium: C.accent, low: C.text2 }[p] : C.text2,
                      }}>
                        {{ high: "High", medium: "Medium", low: "Low" }[p]}
                      </button>
                    ))}
                  </div>
                </div>
                <div style={{ flex: 1, minWidth: 180 }}>
                  <label style={{ fontSize: 11, color: C.text2, display: "block", marginBottom: 4 }}>タグ（カンマ区切り）</label>
                  <input
                    value={tags}
                    onChange={e => setTags(e.target.value)}
                    placeholder="backend, auth"
                    style={{
                      width: "100%", padding: "5px 10px", borderRadius: 6,
                      border: `1px solid ${C.border}`, background: C.bg,
                      fontSize: 12, fontFamily: ff, color: C.text, outline: "none",
                      boxSizing: "border-box",
                    }}
                  />
                </div>
              </div>
            </div>

            {/* Actions */}
            <div style={{ display: "flex", gap: 10, alignItems: "center" }}>
              <button style={{
                padding: "10px 24px", borderRadius: 8, border: "none",
                background: C.accent, color: "#fff", fontSize: 13, fontWeight: 600,
                fontFamily: ff, cursor: "pointer", display: "flex", alignItems: "center", gap: 6,
                boxShadow: "0 2px 6px rgba(139,105,20,0.2)", transition: "all 0.12s",
              }}>
                <span style={{ fontSize: 15 }}>▶</span>
                セッションを起動
              </button>
              <button onClick={onCancel} style={{
                padding: "10px 20px", borderRadius: 8, border: `1px solid ${C.border}`,
                background: "transparent", color: C.text2, fontSize: 13, fontWeight: 500,
                fontFamily: ff, cursor: "pointer",
              }}>キャンセル</button>
            </div>
          </div>
        )}

        {/* ── Detail Mode: Manual Form ── */}
        {mode === "detail" && (
          <div>
            <div style={{
              background: C.bgCard, border: `1px solid ${C.borderL}`,
              borderRadius: 12, padding: 20, marginBottom: 16,
            }}>
              {/* Title */}
              <div style={{ marginBottom: 16 }}>
                <label style={{ fontSize: 12, fontWeight: 600, color: C.text, display: "block", marginBottom: 6 }}>
                  タスクタイトル
                </label>
                <input
                  value={title}
                  onChange={e => setTitle(e.target.value)}
                  placeholder="例: ユーザー認証APIの実装"
                  style={{
                    width: "100%", padding: "10px 14px", borderRadius: 8,
                    border: `1px solid ${C.border}`, background: C.bg,
                    fontSize: 14, fontFamily: ff, color: C.text, outline: "none",
                    boxSizing: "border-box",
                  }}
                />
              </div>

              {/* Priority + Tags */}
              <div style={{ display: "flex", gap: 16, marginBottom: 16, flexWrap: "wrap" }}>
                <div>
                  <label style={{ fontSize: 11, color: C.text2, display: "block", marginBottom: 6 }}>優先度</label>
                  <div style={{ display: "flex", gap: 6 }}>
                    {["high", "medium", "low"].map(p => (
                      <button key={p} onClick={() => setPriority(p)} style={{
                        padding: "5px 12px", fontSize: 12, borderRadius: 6, cursor: "pointer",
                        fontFamily: ff, fontWeight: priority === p ? 600 : 400, transition: "all 0.1s",
                        border: priority === p ? `1.5px solid ${{ high: C.waiting, medium: C.accent, low: C.text2 }[p]}` : `1px solid ${C.border}`,
                        background: priority === p ? { high: C.waitingBg, medium: "#FDF8ED", low: C.bgWarm }[p] : C.bgCard,
                        color: priority === p ? { high: C.waiting, medium: C.accent, low: C.text2 }[p] : C.text2,
                      }}>
                        {{ high: "High", medium: "Medium", low: "Low" }[p]}
                      </button>
                    ))}
                  </div>
                </div>
                <div style={{ flex: 1, minWidth: 180 }}>
                  <label style={{ fontSize: 11, color: C.text2, display: "block", marginBottom: 6 }}>タグ（カンマ区切り）</label>
                  <input
                    value={tags}
                    onChange={e => setTags(e.target.value)}
                    placeholder="backend, auth, api"
                    style={{
                      width: "100%", padding: "5px 10px", borderRadius: 6,
                      border: `1px solid ${C.border}`, background: C.bg,
                      fontSize: 12, fontFamily: ff, color: C.text, outline: "none",
                      boxSizing: "border-box",
                    }}
                  />
                </div>
              </div>

              {/* Body */}
              <div>
                <label style={{ fontSize: 12, fontWeight: 600, color: C.text, display: "block", marginBottom: 6 }}>
                  タスク内容（Markdown）
                </label>
                <textarea
                  value={body}
                  onChange={e => setBody(e.target.value)}
                  placeholder={"## 目的\n\n## 要件\n- \n- \n\n## 備考"}
                  rows={10}
                  style={{
                    width: "100%", padding: "12px 14px", borderRadius: 8,
                    border: `1px solid ${C.border}`, background: C.bg,
                    fontSize: 13, fontFamily: mono, color: C.text, resize: "vertical",
                    outline: "none", lineHeight: 1.7, boxSizing: "border-box",
                  }}
                />
              </div>
            </div>

            {/* Actions */}
            <div style={{ display: "flex", gap: 10, alignItems: "center" }}>
              <button style={{
                padding: "10px 24px", borderRadius: 8, border: "none",
                background: C.accent, color: "#fff", fontSize: 13, fontWeight: 600,
                fontFamily: ff, cursor: "pointer", display: "flex", alignItems: "center", gap: 6,
                boxShadow: "0 2px 6px rgba(139,105,20,0.2)",
              }}>
                <span style={{ fontSize: 14 }}>📋</span>
                作成のみ
              </button>
              <button style={{
                padding: "10px 24px", borderRadius: 8, border: `1.5px solid ${C.accent}`,
                background: "transparent", color: C.accent, fontSize: 13, fontWeight: 600,
                fontFamily: ff, cursor: "pointer", display: "flex", alignItems: "center", gap: 6,
              }}>
                <span style={{ fontSize: 14 }}>▶</span>
                作成 + セッション起動
              </button>
              <button onClick={onCancel} style={{
                padding: "10px 20px", borderRadius: 8, border: `1px solid ${C.border}`,
                background: "transparent", color: C.text2, fontSize: 13, fontWeight: 500,
                fontFamily: ff, cursor: "pointer",
              }}>キャンセル</button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
};

// ── App ────────────────────────────────────────────────────
export default function App() {
  const [view, setView] = useState("task");
  const [selId, setSelId] = useState("task-001");

  const onSelTask = id => { setSelId(id); setView("task"); };
  const onSelChat = id => { setSelId(id); setView("chat"); };
  const onNewTask = () => setView("create");

  return (
    <div style={{ display: "flex", height: "100vh", width: "100vw", background: C.bg, overflow: "hidden" }}>
      <style>{`
        @import url('https://fonts.googleapis.com/css2?family=Noto+Sans+JP:wght@400;500;600;700&display=swap');
        @keyframes pulse{0%,100%{opacity:1}50%{opacity:.4}}
        *{box-sizing:border-box;margin:0;padding:0}
        ::-webkit-scrollbar{width:5px}
        ::-webkit-scrollbar-track{background:transparent}
        ::-webkit-scrollbar-thumb{background:${C.border};border-radius:3px}
      `}</style>

      <Sidebar tasks={TASKS} chats={CHATS} activeView={view} selectedId={selId}
        onSelTask={onSelTask} onSelChat={onSelChat} onView={setView} onNewTask={onNewTask} />

      {view === "task" && <TaskView task={TASKS.find(t => t.id === selId)} />}
      {view === "chat" && <ChatView chat={CHATS.find(c => c.id === selId)} />}
      {view === "list" && <ListView tasks={TASKS} onSelTask={onSelTask} />}
      {view === "create" && <NewTaskView onCancel={() => setView("task")} />}
    </div>
  );
}
