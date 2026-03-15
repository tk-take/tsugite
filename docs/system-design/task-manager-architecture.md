# Task Manager — アーキテクチャ設計書

ローカル完結 / 個人ツール / Slack統合

-----

## 1. プロジェクト概要

ターミナル作業・タスク管理・Slack通知を統合した個人用ローカルツール。タスクをMarkdownファイルで管理しながら、Claude Codeに自律実行させ、ブラウザUIでKanbanボード形式で状態を確認できる。

### 設計原則

- ローカル完結 — 外部サービスへの依存ゼロ（Slack連携を除く）
- タスク : セッション = 1 : N — タスクは永続的な単位、セッションは一時的な実行環境
- MDファイルとDBの役割分離 — MDはClaude Codeへのコンテキスト（指示・進捗・アーカイブ）、DBはシステム運用状態（status・セッション履歴）
- Claude Codeは自律エージェントとして動作、ユーザーは必要時だけ介入

### データの役割分離

| 管理対象 | 保存先 | 理由 |
|---|---|---|
| タスクの目的・要件・制約 | MDファイル（body） | Claude Codeへの指示書として毎回渡す |
| 実施ログ・進捗記録 | MDファイル（body） | セッション再開時のコンテキスト復元に必要 |
| 完了条件と結果 | MDファイル（body） | アーカイブとして残す |
| status（backlog/todo/in_progress/done/archive） | DB | プログラムが頻繁に更新、Claude Codeは参照しない |
| セッション履歴（開始・終了・通番） | DB | 1:Nの関係を管理 |
| tmuxセッション名 | DB | システム運用情報（pty永続化のインフラ層） |
| Slackイベント紐付け | DB | イベント管理 |

**書き込みパスの原則:**

- MDへの書き込み → タスク作成時（CLI/ブラウザ）、セッション完了時（Claude Code/ユーザーが進捗追記）
- DBへの書き込み → status変更、セッションライフサイクル、Slackイベント受信

MDとDBで書き込みが競合するケースは発生しない。

### 確定スタック一覧

| レイヤー | 技術 | 役割 |
|---|---|---|
| CLI | Python + Typer | task new / list / dispatch / attach コマンド |
| Backend | FastAPI + asyncio | REST API / WebSocket / Slack Watcher |
| DB | SQLite（~/.task-manager/db.sqlite） | セッション永続化・システム状態管理 |
| Frontend | Vite + React 19 + Tailwind | Kanbanボード・Slackパネル・ターミナル |
| ターミナル管理 | tmux + xterm.js | tmuxがpty永続化のインフラ層、xterm.jsがブラウザ側のレンダリング |
| タスク管理 | Markdownファイル + python-frontmatter | ~/tasks/*.md |
| Slack連携 | slack-sdk + Socket Mode | リアルタイムメンション受信 |
| 通知 | macOS通知センター | waiting状態の割り込み通知 |

### 起動方法

Dockerなし、ローカルで直接起動する。

```
uvicorn app.main:app --reload   # Backend
npm run dev                      # Frontend
```

-----

## 2. システムアーキテクチャ

### 2.1 全体構成

システムは大きく4つのレイヤーで構成される。

- ① CLI Layer — typerベースのコマンドラインインターフェース
- ② Backend Layer — FastAPI（REST + WebSocket + Slack Watcher）
- ③ Data Layer — SQLite（~/.task-manager/db.sqlite）+ ~/tasks/*.md
- ④ UI Layer — Vite + React（ブラウザ）+ xterm.js（ターミナル埋め込み）

### 2.2 データモデル

#### テーブル設計

```sql
-- タスク（永続的な単位）
tasks
  id          TEXT PK        -- "task-001"
  md_path     TEXT           -- "~/tasks/task-001.md"
  status      TEXT           -- backlog / todo / in_progress / done / archive
  priority    TEXT
  created_at  DATETIME
  updated_at  DATETIME

-- セッション（一時的な実行環境、1タスクに0〜N回）
sessions
  id          TEXT PK        -- UUID
  task_id     TEXT FK        -- tasks.id
  tmux_name   TEXT           -- "task-001-3"（タスクID + 通番）
  started_at  DATETIME
  ended_at    DATETIME
  status      TEXT           -- running / suspended / stopped / finished

-- Slackイベント
slack_events
  id          TEXT PK
  task_id     TEXT FK NULL   -- 紐付け前はNULL
  channel     TEXT
  message     TEXT
  received_at DATETIME
```

#### タスクID採番ルール

タスクIDは `task-XXX` 形式の連番（例: task-001, task-002）。CLIの `task new` またはブラウザからのタスク作成時に、Backend側で現在の最大番号 + 1 を自動採番する。手動指定は許可しない（一意性の保証をシステム側に寄せる）。このIDがMDファイル名（`task-001.md`）、tmuxセッション名のプレフィックス（`task-001-3`）、DB PKとして一貫して使われる。

#### MDファイル構造

```markdown
---
id: task-001
title: ユーザー認証APIの実装
priority: high
tags: [backend, auth]
created: 2025-01-15
---

## 目的
JWT認証を使ったログインAPIを実装する。

## 要件
- POST /auth/login エンドポイント
- bcryptでパスワードハッシュ化
- アクセストークン + リフレッシュトークン

## 実施ログ

### セッション 1（2025-01-15）
- プロジェクト初期セットアップ完了
- JWTライブラリ選定 → python-jose を採用
- /auth/login の基本実装完了、テスト未着手

### セッション 2（2025-01-16）
- テスト追加、リフレッシュトークン実装
- TODO: エラーハンドリングの改善
```

frontmatterにはstatusを含めない（DBが管理する）。Claude Codeはbody部分の指示と実施ログを参照する。

### 2.3 Claude Code Hooks 連携

Claude Codeのhooksを使い、セッションの状態変化（完了・待機）をTask Managerに自動通知する。ptyの出力パターン解析のような不安定な方法ではなく、Claude Codeが公式に提供するライフサイクルイベントを利用する。

#### 利用するイベント

| イベント | 発火タイミング | Task Managerでの用途 |
|---|---|---|
| Stop | Claude Codeが応答を完了した時 | セッション停止の検知 → sessions.status を stopped に |
| Notification（permission_prompt） | Claude Codeが権限承認を待っている時 | 待機状態の検知 → sessions.status を suspended に、macOS通知発火 |
| Notification（idle_prompt） | Claude Codeがアイドル状態の時 | 待機状態の検知（同上） |
| UserPromptSubmit | ユーザーがClaude Codeにプロンプトを送信した時 | 作業再開の検知 → sessions.status を running に戻す |

#### hooks方式

プロジェクトの `.claude/settings.json` にhooks設定を配置する。各hookイベントのcommandから `curl` でFastAPIのwebhookエンドポイント（`POST /hooks/stop`, `/hooks/notification`, `/hooks/user-prompt-submit`）にPOSTする。リクエストボディには `session_id` を含める。

#### 環境変数によるタスク紐付け

dispatch時にtmuxセッションへ `TASK_ID` と `SESSION_ID` を環境変数として注入する。これらはtmuxセッション内のプロセスに継承され、Claude Code hooksのcommand内で参照できる。

```bash
# dispatch時の内部処理（概要）
tmux new-session -s task-001-3 -d -e TASK_ID="task-001" -e SESSION_ID="<uuid>"
tmux send-keys -t task-001-3 'claude ...' Enter
```

#### Backend側のwebhookエンドポイント

| エンドポイント | 動作 |
|---|---|
| POST /hooks/stop | sessions.status → stopped、イベントバス → ブラウザ更新（tasks.status は変更しない） |
| POST /hooks/notification | sessions.status → suspended、macOS通知発火、イベントバス → ブラウザ🔴表示（tasks.status は変更しない） |
| POST /hooks/user-prompt-submit | sessions.status → running、イベントバス → ブラウザ更新（tasks.status は変更しない） |

#### 状態遷移まとめ

タスク status とセッション status は分離して管理する。hooks はセッション status のみ変更し、タスク status はユーザーの手動操作でのみ変更する（dispatch 時の todo → in_progress 自動変更のみ例外）。

```
【タスク status の遷移（ユーザー手動 + dispatch時の例外）】
dispatch時:          tasks.status → in_progress（todo の場合のみ。既に in_progress ならそのまま）
ユーザー手動操作:     tasks.status → backlog / todo / in_progress / done / archive  (ブラウザ or CLI)

【セッション status の遷移（hooks による自動変更）】
dispatch時:          sessions.status → running   (Task Manager内部)
Notification:        sessions.status → suspended (hooks → POST /hooks/notification)
UserPromptSubmit:    sessions.status → running   (hooks → POST /hooks/user-prompt-submit)
Stop:                sessions.status → stopped   (hooks → POST /hooks/stop)
```

タスク status をhooksで自動変更しない理由: Stopイベントは「Claude Codeの1回の応答完了」で発火するため、タスクが本当に終わったかどうかの判断には使えない。タスクの状態管理はユーザーに委ね、セッションの状態管理のみシステムが自動で行う。

#### ステータスの意味

| status | 意味 | 操作主体 |
|--------|------|---------|
| backlog | いつかやりたいが直近は着手しない | ユーザー |
| todo | 次にdispatch可能な待ち行列 | ユーザー |
| in_progress | 作業中（セッションの running/suspended/stopped/finished とは独立） | ユーザー / dispatch時に自動変更（todoの場合のみ） |
| done | 完了 | ユーザー |
| archive | 完了済みかつ一覧から非表示にしたい | ユーザー |

#### dispatch時のClaude Code起動コマンド

`claude` コマンドの対話モードで起動し、初回プロンプトとしてMDファイルの内容を送り込む。`--print` フラグ（単発実行で終了）は使わない。Claude Codeが対話的にセッションを維持し、hooks（Stop / Notification / UserPromptSubmit）による状態管理が機能するようにする。具体的な起動フラグはClaude Code CLIの仕様確認後に確定する。

### 2.4 コンポーネント詳細

#### CLI (task コマンド)

| コマンド | 動作 |
|---|---|
| task new | MDファイル作成 + DBに登録 |
| task list | fzfでタスク一覧表示 → アタッチ |
| task dispatch | タスク選択 → 新規セッション作成 → tmuxセッション起動 → Claude Code起動 |
| task attach \<id\> | 既存セッションにアタッチ（ブラウザWebSocket or tmux attach -t） |
| task status | 全タスク・セッションの状態一覧 |

CLIはBackendのREST APIを叩くHTTPクライアントとして動作する。Backend未起動時はエラーメッセージを表示し、起動を促す（自動起動はしない）。

#### Backend (FastAPI)

| エンドポイント | 種別 | 説明 |
|---|---|---|
| GET /tasks | REST | タスク一覧（DB状態 + MDメタ情報のマージ） |
| POST /tasks | REST | 新規タスク作成（MDファイル + DB登録） |
| PATCH /tasks/{id} | REST | タスク更新（status / priority等 → DB） |
| GET /tasks/{id}/sessions | REST | タスクのセッション履歴 |
| POST /tasks/{id}/dispatch | REST | 新規セッション作成 → Claude Codeにディスパッチ |
| GET /sessions | REST | 全セッション一覧と状態 |
| POST /hooks/stop | REST | Claude Code Stopイベント受信 → セッション停止処理 |
| POST /hooks/notification | REST | Claude Code Notificationイベント受信 → 待機状態処理 |
| POST /hooks/user-prompt-submit | REST | Claude Code UserPromptSubmitイベント受信 → 作業再開処理 |
| WS /ws/terminal/{session_id} | WebSocket | tmux pipe-pane + send-keys によるターミナルブリッジ |
| WS /ws/events | WebSocket | 状態変化をブラウザにpush |

#### リアルタイムイベント配信

アプリ内部にイベントバス（asyncioキュー）を持ち、DB書き込み時に明示的にWebSocketへpushする。watchfilesによるSQLiteファイル監視は外部プロセスがDBを直接変更した場合の保険として補助的に利用する。

#### Slack Socket Mode ライフサイクル管理

Slack Socket ModeクライアントはFastAPIのlifespanイベント内でasyncioタスクとして起動する。Slackはオプショナルな連携機能であり、環境変数（`SLACK_APP_TOKEN`, `SLACK_BOT_TOKEN`）が未設定の場合はSocket Modeを起動せず、他機能だけで正常に動作する。

再接続はslack-sdkの `auto_reconnect_enabled=True`（デフォルト）に任せる。再接続失敗が続いた場合は、イベントバス経由でブラウザに接続状態（connected / reconnecting / disconnected）を通知する。

イベントハンドラの責務は薄く保つ。`slack_events` テーブルへのINSERTとイベントバスへの発行のみを行い、タスク登録・dispatch判断はブラウザUI側のユーザー操作に委ねる。

**制約事項:** Socket Modeはリアルタイム接続のため、ツール停止中に届いたメンションは受信できない。起動時のキャッチアップ（Web APIによる差分取得）は行わない。停止中のメンションはSlack本体で確認する運用とする。

#### xterm.js ターミナル埋め込み

tmuxをpty永続化のインフラ層として利用し、FastAPIがtmuxコマンド経由で入出力を中継する。tmuxはUI層としては使わず、セッションの永続化・多重化のみを担当する。これにより、FastAPIが再起動してもtmuxセッション（とClaude Code）は生き残る。

**通信方式:**

- 出力: `tmux pipe-pane` でtmuxの出力をUnixソケット/パイプに流し、FastAPIがリアルタイムに読み取ってWebSocketでxterm.jsに送信
- 入力: xterm.js → WebSocket → FastAPI → `tmux send-keys` でtmuxセッションに入力
- FastAPI再起動時: `tmux list-sessions` で既存セッションを再発見し、pipe-paneを再接続
- リサイズ: xterm.jsからリサイズイベント受信 → FastAPIが `tmux resize-window` を実行

**アクセス方式:**

- ブラウザ: xterm.js → WebSocket → FastAPI → tmux（pipe-pane + send-keys）
- CLI: `task attach <id>` → `tmux attach -t <session>` を直接実行（tmuxネイティブ）
- 同時接続: ブラウザとCLIから同じtmuxセッションに同時にアクセス可能

-----

## 3. UXフロー

### 3.1 タスクのディスパッチフロー

| ステップ | 操作 | 内部動作 |
|---|---|---|
| 1 | task dispatch または ブラウザから[Dispatch] | fzf / ブラウザでtodo/in_progressタスクを選択 |
| 2 | task-001を選択 | sessionsに新規レコード作成（task-001-3） |
| 3 | セッション作成 | tmux new-session + 環境変数注入 |
| 4 | 自動起動 | tmux send-keys で claude を対話モードで起動、MDファイル内容を初回プロンプトとして送信 |
| 5 | Claude Codeが自律実行 | コード実装 / 調査 / コマンド実行 |
| 6 | 確認が必要になったとき | Claude Code hooks → POST /hooks/notification → sessions.status → suspended / macOS通知 / ブラウザ🔴表示 |
| 7 | task attach task-001-3 | tmux attach -t task-001-3（CLI）またはブラウザのxterm.jsで接続 |
| 8 | 返答入力 | sessions.status → running に戻る（tasks.status は変更しない） |
| 9 | セッション停止 | Claude Code hooks → POST /hooks/stop → sessions.status → stopped（tasks.status は変更しない） |

### 3.2 セッション再開フロー

| ステップ | 操作 | 内部動作 |
|---|---|---|
| 1 | 前回のセッション終了 | sessions.status → stopped → finished / MDに実施ログ追記済み |
| 2 | 後日 task dispatch task-001 | 新しいsessionsレコードを作成（task-001-4） |
| 3 | セッション作成 | tmux new-session + 環境変数注入 |
| 4 | Claude Code起動 | MDファイル内容（蓄積された進捗ログ含む）を初回プロンプトとして送信 |
| 5 | Claude Codeが前回の続きから作業 | MDの実施ログにより前回のコンテキストを復元 |

### 3.3 Slack → タスク登録フロー

| ステップ | 動作 |
|---|---|
| 1. メンション受信 | Slack Watcher (asyncio + Socket Mode) がイベント受信 |
| 2. DB保存 | slack_eventsテーブルにINSERT → イベントバス経由でWebSocketへ通知 |
| 3. ブラウザ表示 | WebSocket経由でSlackパネルにリアルタイム表示 |
| 4. タスク登録 | [タスクに登録]ボタン → MDファイル作成 + tasks登録 |
| 5. ディスパッチ | [Claude Codeに流す]ボタン → 新規セッション作成 → dispatch |

### 3.4 ブラウザUIのレイアウト

- 左ペイン（固定）: タスク一覧 — backlog / todo / in_progress / done / archive のKanban列
- 右ペイン（メイン）: 選択中タスクのターミナル（xterm.js）— セッション履歴から選択可能
- サブパネル: Slackメンション一覧（リアルタイム更新）+ 接続状態インジケーター（connected / reconnecting / disconnected）
- 通知バッジ: suspended状態のセッションを持つタスクの数をリアルタイム表示

-----

## 4. 主要ライブラリ

### Backend (Python)

| ライブラリ | 用途 |
|---|---|
| fastapi | WebフレームワークおよびWebSocketサーバー |
| uvicorn | ASGIサーバー |
| aiosqlite | SQLite非同期ドライバー |
| watchfiles | SQLiteファイル変更監視（補助的、外部変更検知用） |
| ptyprocess | tmux pipe-paneの出力読み取り用（補助的） |
| slack-sdk | Slack Socket Modeクライアント |
| python-frontmatter | MDファイルのfrontmatter読み書き |
| typer | CLIフレームワーク（型安全・補完付き） |

### Frontend (TypeScript)

| ライブラリ | 用途 |
|---|---|
| Vite + React 19 (SPA) | フロントエンドフレームワーク |
| Tailwind CSS | スタイリング |
| @xterm/xterm | ブラウザ内ターミナルエミュレーター |
| @dnd-kit/core | Kanbanドラッグ&ドロップ |
| SWR | データフェッチ・キャッシュ |

### CLI / Infrastructure

| ツール | 用途 |
|---|---|
| tmux | pty永続化のインフラ層（UI層としては使わない。セッションの永続化・多重化のみ） |
| fzf | CLIからのインタラクティブなタスク選択 |

-----

## 5. コードアーキテクチャ

### 5.1 方針

3層レイヤードアーキテクチャ（Router → Service → Repository/Gateway）を採用する。クリーンアーキテクチャの恩恵（関心の分離・テスタビリティ）を得つつ、個人ツールとして現実的な粒度に収める。CQRSは導入しない（読み書きの構造がほぼ同一、ユーザー1人、データ量少のため）。

### 5.2 各層の責務

| 層 | 責務 |
|---|---|
| Router | HTTPの入出力（バリデーション・レスポンス整形）。ビジネスロジックを持たない |
| Service | ビジネスロジック（タスク作成時にMDとDBの両方に書く、dispatch時にtmuxを起動する等の調整）。読み取り時はRepository + md_storeを結合、書き込み時はそれぞれ単独で呼ぶ |
| Repository / Gateway | 外部リソースへのアクセス（SQLite、ファイルシステム、tmux、Slack）。生の例外をドメイン例外に変換してService層に返す |

依存の流れ:

```
Router → Service → Repository（DB）
                  → md_store（ファイル）
                  → tmux_gateway（tmux）
                  → event_bus（通知）
```

Serviceより下位の層同士は直接呼び合わず、必ずService経由で調整する。

### 5.3 CLIの位置づけ

CLIはFastAPIのREST APIを叩くHTTPクライアントとして動作する（「もう一つのフロントエンド」）。CLIが直接DB・MDを触ると書き込み経路が二重になりイベントバスとの整合性が崩れるため。

### 5.4 ディレクトリ構成

```
backend/
├── app/
│   ├── main.py                  # FastAPI app生成, lifespan, middleware
│   ├── dependencies.py          # Depends()で注入する共通依存
│   ├── event_bus.py             # asyncioベースのイベントバス
│   │
│   ├── tasks/
│   │   ├── router.py            # GET/POST/PATCH /tasks
│   │   ├── service.py           # タスク作成(MD+DB), status遷移ロジック
│   │   ├── repository.py        # SQLite操作（tasksテーブル）
│   │   ├── md_store.py          # MDファイルの読み書き（python-frontmatter）
│   │   └── schemas.py           # Pydanticモデル（リクエスト/レスポンス）
│   │
│   ├── sessions/
│   │   ├── router.py            # GET /sessions, POST /tasks/{id}/dispatch
│   │   ├── service.py           # セッション作成, tmux起動, attach
│   │   ├── repository.py        # SQLite操作（sessionsテーブル）
│   │   ├── tmux_gateway.py      # tmuxコマンドのラッパー
│   │   └── schemas.py
│   │
│   ├── hooks/
│   │   ├── router.py            # POST /hooks/stop, /waiting, /active
│   │   └── schemas.py           # webhook受信のPydanticモデル
│   │   （serviceなし — task_service, session_serviceを直接呼ぶ）
│   │
│   ├── slack/
│   │   ├── watcher.py           # Socket Modeクライアントの起動・ハンドラ
│   │   ├── repository.py        # slack_eventsテーブル操作
│   │   └── schemas.py
│   │
│   ├── terminal/
│   │   └── ws_handler.py        # WS /ws/terminal/{session_id}
│   │
│   └── db/
│       ├── connection.py        # aiosqlite接続管理
│       └── migrations/          # スキーマ管理
│
├── cli/
│   ├── main.py                  # typerアプリのエントリポイント
│   ├── commands/
│   │   ├── new.py
│   │   ├── list.py
│   │   ├── dispatch.py
│   │   ├── attach.py
│   │   └── status.py
│   └── api_client.py            # FastAPIのREST APIを叩くクライアント
│
├── tests/
│   ├── unit/
│   │   ├── tasks/
│   │   │   ├── test_service.py
│   │   │   ├── test_repository.py
│   │   │   └── test_md_store.py
│   │   ├── sessions/
│   │   │   ├── test_service.py
│   │   │   └── test_tmux_gateway.py
│   │   └── hooks/
│   │       └── test_hook_handlers.py
│   ├── integration/
│   │   ├── test_task_api.py
│   │   └── test_hook_api.py
│   ├── conftest.py              # 共通fixture（test DB等）
│   └── smoke_checklist.md       # 手動テスト用
│
frontend/
├── src/                         # Vite + React SPA
├── components/
│   ├── KanbanBoard.tsx
│   ├── TerminalPane.tsx
│   └── SlackPanel.tsx
├── hooks/
│   ├── useTaskEvents.ts         # WebSocket /ws/events 購読 → SWR mutate
│   ├── useTasks.ts              # SWR wrapper for /api/tasks
│   ├── useTerminal.ts           # xterm.js + WebSocket管理
│   ├── useSlackEvents.ts        # SWR wrapper for /api/slack/events
│   └── useConnection.ts         # WebSocket接続状態管理
└── lib/
    └── api.ts                   # API client utilities
```

-----

## 6. 設定管理

### 6.1 設定ファイル

`~/.task-manager/config.toml` にアプリケーション設定を集約する。環境変数でのオーバーライドも可能とし、環境変数が設定されている場合はconfig.tomlより優先する。

| 設定項目 | デフォルト値 | 環境変数 |
|---|---|---|
| タスクディレクトリ | ~/tasks | TASK_MANAGER_TASKS_DIR |
| Backendポート | 8000 | TASK_MANAGER_PORT |
| Slack App Token | （なし） | SLACK_APP_TOKEN |
| Slack Bot Token | （なし） | SLACK_BOT_TOKEN |
| ログレベル | INFO | TASK_MANAGER_LOG_LEVEL |

### 6.2 ディレクトリ構造

```
~/.task-manager/
├── config.toml        # アプリケーション設定
├── db.sqlite          # SQLiteデータベース
└── logs/              # ログファイル（永続化有効時のみ）
```

-----

## 7. セキュリティ方針

個人ローカルツールのため、認証・認可は導入しない。ただし以下の対策は行う。

- **CORS**: FastAPIのCORSミドルウェアで `localhost` のみ許可する。外部オリジンからのリクエストを遮断する
- **WebSocket**: 同様に `localhost` からの接続のみ受け付ける
- **Slackトークン**: config.tomlには書かず、環境変数またはシークレット管理（macOS Keychain等）で管理する。リポジトリにはコミットしない
- **hookエンドポイント**: `/hooks/*` はlocalhost上のClaude Codeからのみ呼ばれる想定。外部公開しないことが前提

認証を入れない理由: ユーザーは1人でlocalhostのみで動作するため、認証のコストに見合う脅威が存在しない。

-----

## 8. エラーハンドリング

### 8.1 方針

Python標準の例外ベースを主軸とする。「存在しないかもしれない」はOptional（型チェッカーが強制）、「起きてはいけない障害」はドメイン例外で表現する。Result型は導入しない（Pythonの言語支援が弱く、FastAPIエコシステムと相性が悪いため）。

### 8.2 ドメイン例外の設計

全ドメイン例外は共通基底クラス `TaskManagerError` を継承する。各例外は `error_code` 属性を持つ。FastAPIの例外ハンドラで一括キャッチし、HTTPステータスコードと構造化されたエラーレスポンス `{"error": "<error_code>", "message": "<人間向けメッセージ>"}` に変換する。

主要なドメイン例外: TaskNotFound（404）、SessionNotFound（404）、SessionLost（409、tmuxセッション消失時にDB修復した場合）、TmuxCommandFailed（502）、MdFileNotFound（404）。

### 8.3 各層でのエラー処理ルール

- **Gateway/Repository層**: 外部リソース固有の例外をキャッチし、ドメイン例外に変換する。生の例外をService層に漏らさない
- **Service層**: ビジネスロジック上のリカバリ処理を担当する。Optionalからドメイン例外への変換もここで行う
- **Router層**: ドメイン例外をHTTPレスポンスに変換する。FastAPIの例外ハンドラに委ね、Router自体はロジックを持たない

### 8.4 コンポーネント別の障害パターンと対処

| 障害パターン | 対処方針 |
|---|---|
| tmuxセッション消失 | DBを自動修復（sessions.statusをfinishedに）。tasks.statusは変更しない。SessionLostを返す |
| tmux未起動 | dispatch不可のエラーを明示的に返す（TmuxCommandFailed） |
| Claude Code hookが届かない（異常終了） | 定期的な死活チェック（tmuxセッション生存確認）+ ブラウザUIで手動status変更 |
| Slack Socket Mode切断 | slack-sdkの自動再接続に任せる。接続状態をイベントバス経由でブラウザに通知。タスク管理側に影響させない |
| MDファイル消失 | DBにレコードがあってもorphanとして扱い、UI上で警告表示 |
| SQLiteロック | aiosqliteのリトライに任せる |

-----

## 9. フロントエンド状態管理

### 9.1 方針

SWR（REST API経由のデータフェッチ・キャッシュ）+ WebSocket（イベントによるキャッシュ無効化）。Zustand・Jotai等の状態管理ライブラリは導入しない（SWRのキャッシュがグローバル状態の役割を果たすため）。

### 9.2 データソースの分類

| データ | ソース | 方式 |
|---|---|---|
| タスク一覧 | REST `GET /tasks` | SWR（キャッシュ + 自動再フェッチ） |
| セッション履歴 | REST `GET /tasks/{id}/sessions` | SWR |
| Slackイベント一覧 | REST `GET /slack/events` | SWR |
| status変更通知 | WebSocket `/ws/events` | SWRのmutate()を叩いてキャッシュ無効化 |
| ターミナル出力 | WebSocket `/ws/terminal/{session_id}` | xterm.jsに直接流す（SWR無関係） |
| 接続状態 | WebSocket | React Context |

### 9.3 WebSocket → SWRキャッシュ統合

WebSocketイベント受信時にSWRの `mutate()` を呼んでキャッシュを無効化し、SWRが自動で再フェッチする方式（キャッシュ無効化パターン）を採用する。楽観的更新（WebSocketペイロードで直接キャッシュ書き換え）は整合性バグのリスクがあり、個人ツール（イベント頻度低・localhostでレイテンシ≒0）では不要。

### 9.4 カスタムhookの構成

| Hook | 責務 | 配置 |
|---|---|---|
| `useTaskEvents()` | WebSocket `/ws/events` 購読 → SWR mutate | アプリルートに1つだけ |
| `useTasks()` | `useSWR("/api/tasks")` ラッパー | Kanbanボード |
| `useTerminal(sessionId)` | xterm.js + WebSocket管理（生成・接続・リサイズ・クリーンアップ） | ターミナルペイン |
| `useSlackEvents()` | `useSWR("/api/slack/events")` ラッパー | Slackパネル |
| `useConnection()` | WebSocket接続状態をReact stateで保持 | ステータスバー |

-----

## 10. ログ戦略

### 10.1 方針

Python標準の `logging` モジュールを使用する。loguruは導入しない（uvicorn・slack-sdkが標準loggingを使用しており、統合が自然なため）。APMは導入しない（個人ツールでは過剰）。

### 10.2 ログレベルの定義

| レベル | 用途 | 例 |
|---|---|---|
| ERROR | リカバリできない障害 | tmux起動失敗、DB接続不可 |
| WARNING | リカバリしたが注意が必要 | Slack再接続、orphan MDファイル検知 |
| INFO | 正常な業務イベント | タスク作成、dispatch、hook受信、status遷移 |
| DEBUG | 開発時のみ必要な詳細 | SQLクエリ、WebSocketフレーム、tmuxコマンド引数 |

### 10.3 ルール

- 出力先はstderr（stdoutはCLIの「本来の出力」のために空けておく）
- 開発中はプレーンテキスト形式、必要に応じてJSON形式に切り替え可能にする
- 全ログに `task_id` と `session_id` を一貫して含める（この2つで横断的に流れを追跡可能）
- 各層のログ方針: Gateway/Repository層はDEBUG、Service層はINFO、Router層はログなし（uvicornに委ねる）
- 外部ライブラリ（uvicorn.access, aiosqlite）のログレベルはWARNING以上に抑制する
- 永続化が必要になった場合は `~/.task-manager/logs/` に日次ローテーションで書き出す

-----

## 11. テスト方針

### 11.1 方針

Service層の単体テストを最も厚くし、薄い統合テストで補完、E2Eは手動スモークテストで代替する。「どこを守ればシステムが壊れにくいか」に集中し、個人ツールとしてのコスパを重視する。

### 11.2 テストピラミッド

```
                  少ない
                 ┌──────┐
                 │ E2E  │  ← 手動スモークテスト
                ┌┴──────┴┐
                │統合テスト │  ← API + SQLite in-memory
              ┌─┴────────┴─┐
              │  単体テスト   │  ← Service層 + Gateway層（モック）
              └────────────┘
                  多い
```

### 11.3 単体テスト（最も厚く）

Service層のビジネスロジックをGateway/Repositoryをモック（AsyncMock）して検証する。テストの主戦場。

**テスト対象:**
- dispatch時の処理順序（MD読み取り → DB登録 → tmux起動 → イベント発行）
- hook受信時のstatus遷移ロジック
- エラー時のリカバリ（tmux消失時のDB修復等）
- Gateway層のコマンド組み立てロジック

### 11.4 統合テスト（薄く）

FastAPIのTestClient（httpx AsyncClient）とSQLite in-memoryを使い、API → Service → DBの結合を検証する。tmux・Slackはモック。

### 11.5 E2E（手動スモークテスト）

tmux・Claude Code・Slackとの実際の結合は自動テストが困難。手動チェックリストで代替する。

```markdown
## スモークテスト（リリース前に手動確認）
- [ ] task new → MDファイル作成 + DB登録
- [ ] task dispatch → tmuxセッション起動 + Claude Code実行
- [ ] ブラウザでKanbanにin_progress表示
- [ ] Claude Codeがsuspended → macOS通知 + ブラウザ🔴表示
- [ ] task attach → ターミナル接続
- [ ] Slackメンション → ブラウザに表示
```

### 11.6 テストしないもの

md_storeのファイル読み書き（python-frontmatterの責務）、Pydanticのバリデーション（フレームワークの責務）、フロントエンドのUI（目視確認）、Router層（FastAPIの責務）。

### 11.7 テストツール

| ツール | 用途 |
|---|---|
| pytest | テストランナー |
| pytest-asyncio | async/awaitテスト対応 |
| unittest.mock (AsyncMock) | モック（外部ライブラリ不要） |
| httpx (AsyncClient) | FastAPI統合テスト |
