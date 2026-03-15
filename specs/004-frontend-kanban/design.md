# Design: フロントエンドUI基盤

## Architecture Decision

### 状態管理方針（architecture.md §9 準拠）

- **サーバーデータ**: SWR（`GET /tasks`, `GET /tasks/{id}/sessions`）でフェッチ・キャッシュ
- **リアルタイム更新**: WebSocket `/ws/events` → SWR `mutate()` でキャッシュ無効化（楽観的更新は不採用）
- **ローカルUI状態**: `useState`（選択中タスク、アクティブビュー、フォーム入力値）
- **接続状態**: React Context（WebSocket接続状態の共有）
- **追加の状態管理ライブラリ**: 導入しない（SWRキャッシュがグローバル状態の役割を果たす）

### ルーティング

URL変更なしのSPA内画面遷移。React state でビュー切り替えを管理する（react-router は導入しない）。

### スタイリング

Tailwind CSS 4 のユーティリティクラスを使用。カスタムカラートークンは Tailwind の CSS カスタムプロパティとして定義する。

### APIプロキシ

Vite の開発サーバーでバックエンド（`localhost:8000`）へのプロキシを設定。フロントエンドからは `/tasks`, `/sessions`, `/ws` のパスでアクセスする。

---

## API Endpoints（既存・Phase 1-3 実装済み）

フロントエンドが使用するバックエンドAPIの一覧。全てlocalhostで動作する。

### GET /tasks

タスク一覧を取得。クエリパラメータ `status` でフィルタ可能。

**Response 200**
```json
[
  {
    "id": "task-001",
    "title": "ユーザー認証APIの実装",
    "status": "in_progress",
    "priority": "high",
    "tags": ["backend", "auth"],
    "created_at": "2025-01-15T10:00:00",
    "updated_at": "2025-01-15T12:00:00",
    "md_path": "~/tasks/task-001.md",
    "md_missing": false
  }
]
```

### GET /tasks/{task_id}

タスク詳細を取得（body含む）。

**Response 200**
```json
{
  "id": "task-001",
  "title": "ユーザー認証APIの実装",
  "status": "in_progress",
  "priority": "high",
  "tags": ["backend", "auth"],
  "created_at": "2025-01-15T10:00:00",
  "updated_at": "2025-01-15T12:00:00",
  "md_path": "~/tasks/task-001.md",
  "md_missing": false,
  "body": "## 目的\nJWT認証を使ったログインAPIを実装する。\n..."
}
```

### POST /tasks

タスク新規作成。

**Request**
```json
{
  "title": "ユーザー認証APIの実装",
  "body": "JWT認証を使ったログインAPIを実装する。",
  "priority": "high",
  "tags": ["backend", "auth"]
}
```

**Response 201**: `TaskDetail` と同じ形式

### PATCH /tasks/{task_id}

タスク更新（status / priority）。

**Request**
```json
{
  "status": "done"
}
```

**Response 200**: `TaskSummary` と同じ形式

### GET /tasks/{task_id}/sessions

タスクのセッション履歴を取得。

**Response 200**
```json
[
  {
    "id": "uuid-xxx",
    "task_id": "task-001",
    "tmux_name": "task-001-3",
    "started_at": "2025-01-15T10:00:00",
    "ended_at": null,
    "status": "running",
    "tmux_alive": true
  }
]
```

### POST /tasks/{task_id}/dispatch

新規セッションを作成してClaude Codeをdispatch。

**Response 201**: `SessionResponse` と同じ形式

### POST /sessions/{session_id}/finish

セッションを終了（tmux kill + DB status → finished）。

**Response 200**: `SessionResponse` と同じ形式

### GET /sessions

全セッション一覧。クエリパラメータ `status` でフィルタ可能。

**Response 200**: `SessionResponse[]`

### WS /ws/events

EventBusからのイベントをWebSocketでpush。

**イベント形式**
```json
{
  "type": "session_status_changed",
  "data": {
    "session_id": "uuid-xxx",
    "task_id": "task-001",
    "new_status": "suspended"
  }
}
```

**Error Cases（共通）**

| Status | Code | 条件 |
|--------|------|------|
| 404 | TASK_NOT_FOUND | 存在しないtask_id |
| 404 | SESSION_NOT_FOUND | 存在しないsession_id |
| 422 | VALIDATION_ERROR | リクエストボディ不正 |

---

## ディレクトリ構成

```
frontend/
├── src/
│   ├── main.tsx                   # エントリポイント
│   ├── App.tsx                    # ルートレイアウト（Sidebar + MainArea）
│   ├── providers.tsx              # SWRConfig + WebSocketProvider
│   │
│   ├── components/
│   │   ├── sidebar/
│   │   │   ├── Sidebar.tsx        # サイドバー全体
│   │   │   ├── SidebarHeader.tsx  # ロゴ + タブ + 新規作成ボタン
│   │   │   └── TaskItem.tsx       # サイドバーのタスク項目
│   │   │
│   │   ├── task-view/
│   │   │   ├── TaskView.tsx       # タスクビュー全体（左右分割）
│   │   │   ├── TaskInfoPanel.tsx  # 左パネル（情報 + タブ）
│   │   │   ├── TaskContent.tsx    # MDレンダリング
│   │   │   ├── SessionHistory.tsx # セッション履歴リスト
│   │   │   ├── WaitingPrompt.tsx  # AIからの質問表示
│   │   │   └── TerminalPlaceholder.tsx  # Phase 5 プレースホルダー
│   │   │
│   │   ├── list-view/
│   │   │   ├── ListView.tsx       # 一覧ビュー全体
│   │   │   └── TaskCard.tsx       # タスクカード
│   │   │
│   │   ├── create-view/
│   │   │   ├── CreateView.tsx     # 新規作成ビュー全体
│   │   │   ├── QuickCreate.tsx    # AIに指示モード
│   │   │   └── DetailCreate.tsx   # 手動入力モード
│   │   │
│   │   └── ui/
│   │       ├── StatusBadge.tsx    # ステータスバッジ
│   │       ├── PriorityDot.tsx    # 優先度ドット
│   │       └── Tag.tsx            # タグ
│   │
│   ├── hooks/
│   │   ├── useTaskEvents.ts       # WebSocket → SWR mutate
│   │   ├── useTasks.ts            # SWR: GET /tasks
│   │   ├── useTask.ts             # SWR: GET /tasks/{id}
│   │   ├── useTaskSessions.ts     # SWR: GET /tasks/{id}/sessions
│   │   ├── useSessions.ts         # SWR: GET /sessions
│   │   ├── useCreateTask.ts       # POST /tasks + POST /dispatch
│   │   └── useConnection.ts       # WebSocket接続状態管理
│   │
│   ├── lib/
│   │   ├── api.ts                 # fetch wrapper
│   │   ├── types.ts               # Task, Session 等の型定義
│   │   └── constants.ts           # カラートークン、APIベースURL
│   │
│   └── index.css                  # Tailwind CSSエントリ + カスタムプロパティ
│
├── biome.json
├── tsconfig.json
├── tsconfig.app.json
├── tsconfig.node.json
├── vite.config.ts
├── package.json
└── index.html
```

---

## カラートークン

`src/index.css` にCSS カスタムプロパティとして定義し、Tailwind のユーティリティクラスから参照する。

```css
@import "tailwindcss";

@theme {
  --color-bg: #FAF8F3;
  --color-bg-warm: #F3EDE2;
  --color-bg-sidebar: #ECE6DA;
  --color-bg-card: #FFFFFF;
  --color-bg-terminal: #1C1917;
  --color-text: #3D3329;
  --color-text2: #8C7E6F;
  --color-text-m: #B5A899;
  --color-accent: #8B6914;
  --color-border: #DDD5C8;
  --color-waiting: #C4540A;
  --color-waiting-bg: #FEF3E8;
  --color-active: #2D7A3A;
  --color-active-bg: #EEF7EF;
}
```

Tailwind での使用例: `bg-bg`, `text-text`, `border-border`, `bg-waiting-bg`, `text-waiting`

---

## コンポーネント詳細

### App.tsx — ルートレイアウト

```
┌──────────────┬─────────────────────────────────┐
│   Sidebar    │          MainArea               │
│   (272px)    │   currentView に応じて切り替え   │
│              │                                 │
└──────────────┴─────────────────────────────────┘
```

**状態管理**:
- `currentView`: `"task" | "list" | "create"` — メインエリアのビュー切り替え
- `selectedTaskId`: `string | null` — 選択中のタスクID
- `sidebarTab`: `"tasks" | "list"` — サイドバーのアクティブタブ

**ビュー遷移ロジック**:
- サイドバーでタスク項目クリック → `currentView = "task"`, `selectedTaskId = taskId`
- 「一覧」タブ選択 → `currentView = "list"`
- 「+」ボタンクリック → `currentView = "create"`
- タスク作成完了 → `currentView = "task"`, `selectedTaskId = newTaskId`

### providers.tsx

```tsx
// SWRConfig + WebSocketProvider をネスト
<SWRConfig value={{ fetcher, revalidateOnFocus: false }}>
  <WebSocketProvider>
    {children}
  </WebSocketProvider>
</SWRConfig>
```

`fetcher` は `lib/api.ts` の fetch wrapper を使用。`revalidateOnFocus: false` は開発中のバックグラウンドリクエスト抑制のため。

### WebSocketProvider（providers.tsx）

単一のWebSocket `/ws/events` 接続を管理し、接続状態と `onMessage` コールバック登録を React Context で共有する。アプリ全体で WebSocket 接続は1本のみ。

```typescript
type ConnectionStatus = "connected" | "reconnecting" | "disconnected";
type WsMessageHandler = (event: WsEvent) => void;

// Context で提供する値
interface WebSocketContextValue {
  status: ConnectionStatus;
  subscribe: (handler: WsMessageHandler) => () => void;  // unsubscribe を返す
}
```

- `subscribe(handler)`: メッセージハンドラを登録し、unsubscribe 関数を返す。複数の hook が独立してハンドラを登録可能
- WebSocket `onmessage` でメッセージを受信 → 登録済みの全ハンドラに配信

**再接続ロジック**:
- 切断検知 → `status = "reconnecting"` → 1秒後に再接続試行
- 再接続成功 → `status = "connected"`
- 最大リトライ回数（10回）超過 → `status = "disconnected"`
- 指数バックオフ（1s, 2s, 4s, ... 最大30s）

### Sidebar

```
┌─────────────────────┐
│ [TM] Task Manager [+]│
├─────────────────────┤
│ [タスク]       [一覧]│
├─────────────────────┤
│ 要対応  2            │
│  ┌─ タスク項目 ──── │
│  ┌─ タスク項目 ──── │
│                     │
│ 実行中  1            │
│  ┌─ タスク項目 ──── │
│                     │
│ その他  3            │
│  ┌─ タスク項目 ──── │
│  ┌─ タスク項目 ──── │
│  ┌─ タスク項目 ──── │
├─────────────────────┤
│ ● 接続中             │
└─────────────────────┘
```

**タスク項目の分類ロジック**:

サイドバーにタスクを表示するため、`GET /tasks` と `GET /sessions` の両方をフェッチし、以下のロジックで分類する。

```typescript
// セッション情報からタスクごとの「最新セッション状態」を算出
function classifyTasks(tasks: TaskSummary[], sessions: SessionResponse[]) {
  // 各タスクの最新セッションを特定
  const latestSessionByTask = new Map<string, SessionResponse>();
  for (const session of sessions) {
    const existing = latestSessionByTask.get(session.task_id);
    if (!existing || session.started_at > existing.started_at) {
      latestSessionByTask.set(session.task_id, session);
    }
  }

  const waiting: TaskWithSession[] = [];  // in_progress + 最新セッションが suspended
  const active: TaskWithSession[] = [];   // in_progress + 最新セッションが running
  const other: TaskWithSession[] = [];    // それ以外

  for (const task of tasks) {
    if (task.status === "done" || task.status === "archive") continue;
    const latestSession = latestSessionByTask.get(task.id);
    if (task.status === "in_progress" && latestSession?.status === "suspended") {
      waiting.push({ ...task, latestSession });
    } else if (task.status === "in_progress" && latestSession?.status === "running") {
      active.push({ ...task, latestSession });
    } else {
      other.push({ ...task, latestSession });
    }
  }

  return { waiting, active, other };
}
```

**TaskItem コンポーネント**:
- 1行目: タスクタイトル（太字）+ StatusBadge（右端）
- 2行目: 最新セッション名（例: `task-001-3`）
- 選択状態: 左ボーダー（waiting=`#C4540A`, active=`#2D7A3A`, その他=`#8B6914`）+ 白背景 + `shadow-sm`

### TaskView

左右分割レイアウト。

```
左パネル: TaskInfoPanel (38%, min 320px, max 480px)
右パネル: TerminalPlaceholder (残り)
```

#### TaskInfoPanel

**ヘッダー**:
- タスクID: `font-mono text-sm text-text2`
- StatusBadge: ステータスに応じた色付きバッジ
- PriorityDot: high=赤, medium=黄, low=グレーの小円
- タイトル: `text-xl font-bold text-text`
- タグ: `Tag` コンポーネントのリスト

**タブ**: 「タスク内容」「セッション履歴」

**TaskContent（タスク内容タブ）**:
- `GET /tasks/{id}` の `body` フィールドをレンダリング
- Markdownのシンプルなレンダリング（見出し・リスト・段落・コードブロック）
- ライブラリ不使用。正規表現ベースの軽量パーサーで十分（セキュリティ上の懸念がないローカルツール）

**SessionHistory（セッション履歴タブ）**:
- `GET /tasks/{id}/sessions` → SWR でフェッチ
- 各セッション: tmux_name + started_at + StatusBadge + tmux_alive表示
- running/suspended/stopped セッションに「終了」ボタン

**WaitingPrompt（条件付き表示）**:
- 最新セッションが `suspended` の場合のみ表示
- `bg-waiting-bg border-l-4 border-waiting` スタイル
- 「ターミナルで返答してください」の動線テキスト

**Dispatchボタン**:
- タスクにアクティブセッション（running/suspended）がない場合に表示
- クリック → `POST /tasks/{id}/dispatch` → セッション履歴を再フェッチ

#### TerminalPlaceholder

Phase 5 までのプレースホルダー。

```
┌────────────────────────────────┐
│ ● ● ●  {tmuxセッション名}      │
├────────────────────────────────┤
│                                │
│    ターミナル                   │
│    Phase 5 で実装予定           │
│                                │
│    CLIからアクセス:             │
│    tmux attach -t {セッション名} │
│                                │
└────────────────────────────────┘
```

- 背景: `bg-bg-warm`（#F3EDE2）
- テキスト色: `text-text2`（#8C7E6F）
- タイトルバー: macOS風ウィンドウボタン（赤・黄・緑の小円、装飾のみ）
- 最新セッションの tmux_name を表示。セッションがなければ「セッションなし」

### ListView

`in_progress` タスクのカードグリッド。

```
grid grid-cols-[repeat(auto-fill,minmax(400px,1fr))] gap-4
```

**TaskCard**:
- ヘッダー: PriorityDot + タイトル
- メタ: タスクID + StatusBadge
- suspended の場合: オレンジ背景のメッセージエリア
- タグ一覧
- クリック → `selectedTaskId = card.id`, `currentView = "task"`

### CreateView

センター配置のフォーム（`max-w-2xl mx-auto`）。

**QuickCreate（AIに指示モード）**:
- テキストエリア: 指示内容入力（複数行、autosize）
- オプション: 優先度（High/Medium/Low トグル）、タグ（カンマ区切りテキスト入力）
- ボタン: 「セッションを起動」（プライマリ）、「キャンセル」

処理フロー:
```
1. POST /tasks { title: テキスト先頭行, body: テキスト全文, priority, tags }
2. POST /tasks/{id}/dispatch
3. selectedTaskId = newTask.id, currentView = "task"
```

`title` は入力テキストの1行目（最大50文字、超過時は切り詰め）を自動抽出。

**DetailCreate（手動入力モード）**:
- タイトル入力
- 優先度選択
- タグ入力
- タスク内容（Markdown テキストエリア）
- ボタン: 「作成のみ」、「作成+セッション起動」、「キャンセル」

---

## カスタムhook 詳細

### useTasks

```typescript
function useTasks(status?: TaskStatus) {
  const key = status ? `/tasks?status=${status}` : "/tasks";
  return useSWR<TaskSummary[]>(key);
}
```

### useTask

```typescript
function useTask(taskId: string | null) {
  return useSWR<TaskDetail>(taskId ? `/tasks/${taskId}` : null);
}
```

### useTaskSessions

```typescript
function useTaskSessions(taskId: string | null) {
  return useSWR<SessionResponse[]>(taskId ? `/tasks/${taskId}/sessions` : null);
}
```

### useSessions

```typescript
function useSessions(status?: SessionStatus) {
  const key = status ? `/sessions?status=${status}` : "/sessions";
  return useSWR<SessionResponse[]>(key);
}
```

### useTaskEvents

アプリルートに1つだけ配置。`WebSocketProvider` が管理する単一接続からイベントを受け取り、SWR キャッシュを無効化する。自身で WebSocket 接続を作成しない。

```typescript
function useTaskEvents() {
  const { mutate } = useSWRConfig();
  const { subscribe } = useWebSocket();  // WebSocketProvider の Context から取得

  useEffect(() => {
    const unsubscribe = subscribe((event: WsEvent) => {
      // 全イベントタイプで /tasks と /sessions のキャッシュを無効化
      // 現在: session_status_changed
      // 将来追加予定: task_status_changed, session_started, session_finished 等
      mutate((key: string) => key.startsWith("/tasks") || key.startsWith("/sessions"));
    });

    return unsubscribe;
  }, [mutate, subscribe]);
}
```

**設計判断**: イベントタイプごとにキャッシュ無効化対象を分岐させず、全イベントで `/tasks` と `/sessions` を一律無効化する。理由: localhost 環境でレイテンシ≒0のため無効化コストが極めて低く、イベントタイプごとの分岐ロジックは複雑さに見合わない。将来バックエンドにイベントタイプが追加されても、フロントエンド側の変更は不要。

### useCreateTask

```typescript
function useCreateTask() {
  const { mutate } = useSWRConfig();

  async function createTask(input: TaskCreateInput): Promise<TaskDetail> {
    const res = await api.post<TaskDetail>("/tasks", input);
    mutate((key: string) => key.startsWith("/tasks"));
    return res;
  }

  async function createAndDispatch(input: TaskCreateInput): Promise<{ task: TaskDetail; session: SessionResponse }> {
    const task = await createTask(input);
    const session = await api.post<SessionResponse>(`/tasks/${task.id}/dispatch`);
    mutate((key: string) => key.startsWith("/tasks") || key.startsWith("/sessions"));
    return { task, session };
  }

  return { createTask, createAndDispatch };
}
```

### useConnection

`WebSocketProvider` の Context から接続状態を取得するシンプルなラッパー。

```typescript
function useConnection(): ConnectionStatus {
  const { status } = useWebSocket();
  return status;
}
```

`WebSocketProvider` 自体は `providers.tsx` に配置。実装の詳細は「WebSocketProvider」セクションを参照。

```typescript
// providers.tsx 内の WebSocketProvider 実装概要
function WebSocketProvider({ children }: { children: ReactNode }) {
  const [status, setStatus] = useState<ConnectionStatus>("disconnected");
  const wsRef = useRef<WebSocket | null>(null);
  const handlersRef = useRef<Set<WsMessageHandler>>(new Set());
  const retriesRef = useRef(0);

  const subscribe = useCallback((handler: WsMessageHandler) => {
    handlersRef.current.add(handler);
    return () => handlersRef.current.delete(handler);
  }, []);

  // WebSocket接続・再接続ロジック
  // onopen → setStatus("connected"), retries = 0
  // onmessage → JSON.parse → handlersRef.current の全ハンドラに配信
  // onclose → setStatus("reconnecting"), 指数バックオフで再接続
  // 最大10回失敗 → setStatus("disconnected")

  return (
    <WebSocketContext.Provider value={{ status, subscribe }}>
      {children}
    </WebSocketContext.Provider>
  );
}
```

---

## lib/api.ts

```typescript
const BASE_URL = "";  // Vite proxy 経由のため空文字

async function get<T>(path: string): Promise<T> {
  const res = await fetch(`${BASE_URL}${path}`);
  if (!res.ok) throw new ApiError(res.status, await res.json());
  return res.json();
}

async function post<T>(path: string, body?: unknown): Promise<T> {
  const res = await fetch(`${BASE_URL}${path}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: body ? JSON.stringify(body) : undefined,
  });
  if (!res.ok) throw new ApiError(res.status, await res.json());
  return res.json();
}

async function patch<T>(path: string, body: unknown): Promise<T> {
  const res = await fetch(`${BASE_URL}${path}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!res.ok) throw new ApiError(res.status, await res.json());
  return res.json();
}
```

SWR の `fetcher` はこの `get` を使用:

```typescript
const fetcher = (url: string) => api.get(url);
```

---

## lib/types.ts

バックエンドの Pydantic schemas と対応する TypeScript 型。

```typescript
type TaskStatus = "backlog" | "todo" | "in_progress" | "done" | "archive";
type TaskPriority = "low" | "medium" | "high";
type SessionStatus = "running" | "suspended" | "stopped" | "finished";

interface TaskSummary {
  id: string;
  title: string;
  status: TaskStatus;
  priority: TaskPriority;
  tags: string[];
  created_at: string;
  updated_at: string;
  md_path: string;
  md_missing: boolean;
}

interface TaskDetail extends TaskSummary {
  body: string;
}

interface SessionResponse {
  id: string;
  task_id: string;
  tmux_name: string;
  started_at: string;
  ended_at: string | null;
  status: SessionStatus;
  tmux_alive: boolean;
}

interface TaskCreateInput {
  title: string;
  body: string;  // required, default ""（バックエンドの TaskCreate.body と一致）
  priority?: TaskPriority;
  tags?: string[];
}

interface TaskUpdateInput {
  status?: TaskStatus;
  priority?: TaskPriority;
}

// WebSocket event
interface WsEvent {
  type: string;
  data: Record<string, unknown>;
}

interface SessionStatusChangedEvent extends WsEvent {
  type: "session_status_changed";
  data: {
    session_id: string;
    task_id: string;
    new_status: SessionStatus;
  };
}
```

---

## Vite 設定

`vite.config.ts` にプロキシ設定を追加。

```typescript
import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    port: 3000,
    proxy: {
      "/tasks": {
        target: "http://localhost:8000",
      },
      "/sessions": {
        target: "http://localhost:8000",
      },
      "/hooks": {
        target: "http://localhost:8000",
      },
      "/health": {
        target: "http://localhost:8000",
      },
      "/ws": {
        target: "ws://localhost:8000",
        ws: true,
      },
    },
  },
});
```

---

## 追加 npm パッケージ

```bash
npm install swr
```

SWR 以外の追加パッケージは不要。React 19, Tailwind CSS 4, Biome は既にインストール済み。

---

## UIコンポーネント共通仕様

### StatusBadge

| status | ラベル | 背景色 | テキスト色 |
|--------|--------|--------|------------|
| running | Running | `bg-active-bg` | `text-active` |
| suspended | Waiting | `bg-waiting-bg` | `text-waiting` |
| stopped | Stopped | `bg-bg-warm` | `text-text2` |
| finished | Finished | `bg-bg-warm` | `text-text-m` |
| backlog | Backlog | `bg-bg-warm` | `text-text2` |
| todo | Todo | `bg-bg-warm` | `text-text` |
| in_progress | In Progress | `bg-active-bg` | `text-active` |
| done | Done | `bg-bg-warm` | `text-text-m` |
| archive | Archive | `bg-bg-warm` | `text-text-m` |

### PriorityDot

| priority | 色 |
|----------|-----|
| high | `bg-red-500` |
| medium | `bg-yellow-500` |
| low | `bg-gray-400` |

サイズ: `w-2 h-2 rounded-full inline-block`

### Tag

`bg-bg-warm text-text2 text-xs px-2 py-0.5 rounded`

---

## Markdown レンダリング（TaskContent）

外部ライブラリ不使用。シンプルな正規表現ベースのレンダリング。

対応する要素:
- 見出し（`#`, `##`, `###`）→ `<h1>`, `<h2>`, `<h3>`
- リスト（`-`, `*`）→ `<ul><li>`
- 段落 → `<p>`
- コードブロック（` ``` `）→ `<pre><code>`
- インラインコード → `<code>`
- 強調（`**bold**`）→ `<strong>`
- 空行 → 段落区切り

ローカルツールのためXSSの懸念なし。`dangerouslySetInnerHTML` は使わず、Reactエレメントとして構築する。

---

## Error Handling

### APIエラー

```typescript
class ApiError extends Error {
  constructor(
    public status: number,
    public body: { error: string; message: string },
  ) {
    super(body.message);
  }
}
```

- 404: UI上で「タスクが見つかりません」を表示
- 422: フォームバリデーションエラーとして表示
- ネットワークエラー: SWRの `onError` でトースト表示（画面右上に固定表示、3秒後に自動消去。シンプルな`div`、ライブラリ不使用）

### WebSocketエラー

- 切断時は自動再接続（useConnection hook が管理）
- 再接続中は接続状態インジケーターに反映

---

## Security Considerations

- ローカルツールのため認証は不要
- CORSはバックエンド側で `localhost:3000` のみ許可（設定済み）
- WebSocketはViteプロキシ経由でlocalhost接続のみ
- ユーザー入力のMarkdownはReactエレメントとして構築（innerHTML不使用）
