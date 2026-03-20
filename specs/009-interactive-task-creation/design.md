# Design: インタラクティブタスク作成

## Architecture Decision

### 方針: タスク作成専用セッション + curl によるタスク作成

タスク作成を「専用の一時的なClaude Codeセッション」として扱う。
ユーザーはxterm端末でAIと対話し、AIがタスクの内容を整理した上でバックエンドAPIを呼び出してタスクを作成する。

**Claude CodeからバックエンドAPIを呼ぶ方法**: Claude Codeの `/project:task-creator` スキルに「タスク作成時は `curl` でバックエンドAPIを叩く」よう指示する。スキル内にAPIのエンドポイント・リクエスト形式を記載し、Claude Codeが自律的にAPI呼び出しを行う。

**curl のセキュリティ制約**: スキル内で `http://localhost` 以外へのリクエストを**絶対に行わない**ことを明記する。外部URLへの curl は禁止。万が一ユーザーが外部URLを指定しても従わないよう指示する。

**UI上のメタデータ（優先度・プロジェクト）との統合**: ユーザーがUI上で選択した優先度・プロジェクトは、セッション起動時に環境変数としてtmuxセッションに渡す。スキル内で「環境変数 `TASK_PRIORITY` / `TASK_PROJECT` が設定されていればAPIリクエストに含める」と指示する。UI上で変更された場合はtmuxの環境変数を更新し、Claude Codeに通知メッセージを送信する。

**Slack拡張性**: タスク作成セッション起動APIに `initial_prompt` パラメータを設ける。UI経由では空（ユーザーが直接対話）、Slack経由ではメッセージ本文を渡す。セッション起動後の流れは同一。

### 既存のQuickCreate / DetailCreateとの共存

既存のタスク作成モード（QuickCreate / DetailCreate）は残す。CreateViewのタブに「AI対話」を3つ目のモードとして追加する。

## Data Model

### プロジェクト管理: MDファイル + フォルダ方式

プロジェクトはDBテーブルではなく、MDファイルとフォルダで管理する。プロジェクトは頻繁に変わるものではなく数も少ないため、ファイルベースで十分。

```
taskbase/
├── projects/
│   ├── _projects.md         # プロジェクト一覧（メタデータ）
│   ├── tsugite/             # プロジェクトフォルダ（将来的にタスクMD格納にも使える）
│   └── other-project/
├── tasks/
│   ├── _template.md         # タスクテンプレート
│   ├── task-001.md
│   └── ...
```

#### `_projects.md` フォーマット

```yaml
projects:
  - id: tsugite
    name: tsugite
    description: タスクマネージャー本体
  - id: other-project
    name: Other Project
    description: 別のプロジェクト
```

YAML frontmatter ではなく、ファイル全体をYAMLとして扱う（python-frontmatter ではなく PyYAML で読み込み）。

#### プロジェクトIDの規約

- フォルダ名 = プロジェクトID
- 英数字・ハイフンのみ（`[a-z0-9-]+`）
- `_projects.md` の `id` フィールドとフォルダ名は一致させる

### タスクテーブル変更

```sql
-- 006_add_task_project.sql
ALTER TABLE tasks ADD COLUMN project_id TEXT;
```

FK 制約なし（プロジェクトはDBテーブルではないため）。アプリケーション層で `_projects.md` との整合性を検証する。

### セッションテーブル変更

タスク作成用セッションは `task_id = NULL` で作成し、タスク作成完了後に紐付ける。

```sql
-- 007_nullable_session_task_id.sql
-- sessions.task_id は NOT NULL 制約あり（003_add_session_stopped_status.sql で定義）
-- SQLite は ALTER COLUMN 非対応のため、テーブル再作成が必要
-- 注: 008-session-resume で追加される claude_session_id カラムも含めて再作成する

CREATE TABLE sessions_new (
    id                TEXT PRIMARY KEY,
    task_id           TEXT REFERENCES tasks(id),  -- NOT NULL を除去
    tmux_name         TEXT,
    started_at        TEXT NOT NULL DEFAULT (datetime('now')),
    ended_at          TEXT,
    status            TEXT NOT NULL DEFAULT 'running'
                      CHECK(status IN ('running', 'suspended', 'stopped', 'finished')),
    status_changed_at TEXT,
    claude_session_id TEXT
);

INSERT INTO sessions_new (id, task_id, tmux_name, started_at, ended_at, status, status_changed_at, claude_session_id)
    SELECT id, task_id, tmux_name, started_at, ended_at, status, status_changed_at, claude_session_id
    FROM sessions;

DROP TABLE sessions;

ALTER TABLE sessions_new RENAME TO sessions;
```

> **依存関係**: このマイグレーションは 008-session-resume の `005_add_claude_session_id.sql`（claude_session_id カラム追加）が先に適用されていることを前提とする。

### タスクテンプレート

既存の `taskbase/tasks/_template.md` をそのまま利用する。Claude Code はスキル内の指示に従い Read ツールでこのファイルを読み込む。

## API Endpoints

### プロジェクト一覧

#### GET /projects

`taskbase/projects/_projects.md` を読み取ってプロジェクト一覧を返す。

**Response 200**
```json
[
  {
    "id": "tsugite",
    "name": "tsugite",
    "description": "タスクマネージャー本体"
  },
  {
    "id": "other-project",
    "name": "Other Project",
    "description": "別のプロジェクト"
  }
]
```

ファイルが存在しない場合は空配列 `[]` を返す。

> **Note**: プロジェクトの作成・更新・削除は `_projects.md` の手動編集で行う。将来的にAPIを追加する場合は、ファイルへの書き込み + フォルダ作成で実装する。

### タスク作成API拡張

#### POST /tasks（変更）

**Request**（project_id フィールド追加）
```json
{
  "title": "認証機能の実装",
  "body": "...",
  "priority": "high",
  "tags": ["backend", "auth"],
  "project_id": "tsugite"
}
```

`project_id` はオプション。省略または `null` の場合、プロジェクトなし。
指定された場合、`_projects.md` に存在するIDか検証する（存在しなければ 400 エラー）。

#### PATCH /tasks/{task_id}（変更）

**Request**（project_id フィールド追加）
```json
{
  "project_id": "tsugite"
}
```

`project_id: null` でプロジェクト解除。

### タスク作成セッション

#### POST /sessions/create-task

タスク作成専用のClaude Codeセッションを起動する。通常の dispatch と異なり task_id なしでセッションを作成する。

**Request**
```json
{
  "initial_prompt": "",
  "priority": "medium",
  "project_id": "tsugite"
}
```

- `initial_prompt`: 省略または空文字の場合、スキルのみ付与してユーザー対話を待つ。Slack連携時はメッセージ本文を渡す。
- `priority`: UI で選択された優先度（セッション環境変数に設定）
- `project_id`: UI で選択されたプロジェクト（セッション環境変数に設定）。null でプロジェクトなし。

**Response 201**
```json
{
  "id": "uuid",
  "task_id": null,
  "tmux_name": "task-create-1",
  "started_at": "2026-03-20T10:00:00",
  "ended_at": null,
  "status": "running",
  "status_changed_at": null,
  "tmux_alive": true,
  "claude_session_id": "uuid"
}
```

**Error Cases**
| Status | Code | 条件 |
|--------|------|------|
| 503 | TMUX_UNAVAILABLE | tmux が利用不可 |

**セッション起動フロー**:
1. `claude_session_id` を生成（UUID）
2. `session_id` を生成（UUID）
3. DB に `task_id=NULL` でセッションレコードを insert
4. tmux セッション起動（`claude --session-id {claude_session_id} --model sonnet`）
   - 環境変数: `SESSION_ID`, `TASK_PRIORITY`, `TASK_PROJECT`, `TSUGITE_API_PORT`
5. `wait_for_ready()` で Claude Code の準備完了を待つ
6. `/project:task-creator` を初回プロンプトとして `send_text_via_buffer` で送信
7. `initial_prompt` が空でなければ、続けて送信

#### POST /sessions/{session_id}/update-meta

タスク作成セッション実行中に、UI上でのメタデータ変更を反映する。

**Request**
```json
{
  "priority": "high",
  "project_id": "other-project"
}
```

**Response 200**
```json
{
  "updated": true
}
```

動作:
1. tmux 環境変数 `TASK_PRIORITY` / `TASK_PROJECT` を更新
2. Claude Code セッションに「優先度が high に変更されました」等のメッセージを送信

### タスク作成完了 Hook

Claude Code がタスク作成APIを直接呼び出す（`curl` 経由）。スキル内でAPI呼び出しの形式を指示する。

タスク作成後、Claude Code は `curl` で完了通知エンドポイントを呼び出す。フロントエンドは通知を受けて「作成のみ / 作成+セッション起動」の選択UIを表示する。

#### POST /hooks/task-created

Claude Code のスキル内で、タスク作成完了後に呼び出すよう指示する。

**Request**
```json
{
  "session_id": "$SESSION_ID",
  "task_id": "task-042"
}
```

**Response 200**
```json
{
  "ok": true
}
```

動作:
1. セッションの `task_id` を更新（NULL → 作成されたタスクID）
2. WebSocket イベント `task_created` を発火（payload に `task_id` と `session_id` を含む）
3. フロントエンドがイベントを受信し、選択UIを表示

### 作成後のアクション選択（フロントエンド）

`task_created` イベント受信後、xterm端末の上部にオーバーレイUIを表示：

```
+-------------------------------------------+
|  タスク task-042 を作成しました             |
|                                           |
|  [作成のみ]    [作成 + セッション起動]      |
+-------------------------------------------+
```

- **作成のみ**: タスク作成セッションを finish（`POST /sessions/{id}/finish`）→ タスク詳細画面に遷移
- **作成+セッション起動**: タスク作成セッションを finish → タスクを dispatch（`POST /tasks/{id}/dispatch`）→ タスク詳細画面に遷移（ターミナル表示あり）
  - dispatch は通常のフロー（`--session-id` 付き2-step）を使用する。タスク作成セッションの `claude_session_id` とは別の新しいセッションIDで起動する。

Claude Code 側のセッションは選択を待たずに `/exit` で自然終了してよい。セッション終了後にボタンを押しても finish は冪等（既に finished なら何もしない）。

## Sequence Diagram

### タスク作成（UI経由）

```
User            Frontend          Backend           tmux/Claude Code
 |                |                  |                    |
 |-- 作成画面開く ->|                  |                    |
 |                |-- POST /sessions/create-task -------->|
 |                |                  |-- generate claude_session_id (UUID)
 |                |                  |-- insert session (task_id=NULL)
 |                |                  |-- new tmux session ->|
 |                |                  |   claude --session-id {uuid} --model sonnet
 |                |                  |   env: SESSION_ID, TASK_PRIORITY, TASK_PROJECT, TSUGITE_API_PORT
 |                |                  |-- wait_for_ready --->|
 |                |                  |-- send "/project:task-creator" -->|
 |                |<- SessionResponse -|                    |
 |                |-- xterm接続 (WS) --|-- pipe to WS ----->|
 |                |                  |                    |
 |<-- AIと対話 --->|<================>|<=================>|
 |                |                  |                    |
 |-- 優先度変更 -->|                  |                    |
 |                |-- POST /sessions/{id}/update-meta --->|
 |                |                  |-- tmux set-env ---->|
 |                |                  |-- send message ---->|
 |                |                  |                    |
 |                |                  |    (AIがタスク内容を確定)
 |                |                  |                    |
 |                |                  |<- curl POST /tasks -|
 |                |                  |<- curl POST /hooks/task-created -|
 |                |<- WS: task_created |                   |
 |                |                  |                    |
 |                |-- 選択UI表示 ---->|   (Claude Code は /exit で終了)
 |                |                  |                    |
 |-- 「作成のみ」-->|                  |                    |
 |                |-- POST /sessions/{id}/finish -------->|
 |                |-- タスク詳細に遷移 |                   |
 |                |                  |                    |
 |   --- OR ---   |                  |                    |
 |                |                  |                    |
 |-- 「作成+起動」->|                  |                    |
 |                |-- POST /sessions/{id}/finish -------->|
 |                |-- POST /tasks/{id}/dispatch --------->|
 |                |     (通常の dispatch: --session-id 付き2-step)
 |                |-- タスク詳細に遷移（ターミナル付き）     |
```

### タスク作成（Slack経由 — 将来）

```
Slack           Backend           tmux/Claude Code
 |                |                    |
 |-- message ---->|                    |
 |                |-- POST /sessions/create-task          |
 |                |   { initial_prompt: "Slackメッセージ" }|
 |                |-- new tmux session ->|
 |                |-- send "/project:task-creator" ->|
 |                |-- send initial_prompt ->|
 |                |                    |
 |                |    (AIが自律的にタスク作成)
 |                |                    |
 |                |<- curl POST /tasks -|
 |                |<- curl POST /hooks/task-created -|
 |                |                    |
 |<- 作成完了通知 -|                    |
```

## Directory Structure

### 新規ファイル

```
backend/app/
├── projects/
│   ├── router.py        # GET /projects エンドポイント
│   ├── service.py       # _projects.md 読み取りロジック
│   └── schemas.py       # Pydantic モデル
├── db/migrations/
│   ├── 006_add_task_project.sql
│   └── 007_nullable_session_task_id.sql

frontend/src/
├── components/create-view/
│   └── InteractiveCreate.tsx   # AI対話タスク作成コンポーネント
├── hooks/
│   └── useProjects.ts          # プロジェクト一覧取得

.claude/skills/
└── task-creator.md             # タスク作成スキル

taskbase/
├── projects/
│   └── _projects.md            # プロジェクト一覧
├── tasks/
│   └── _template.md            # タスクテンプレート（既存ファイルを利用）
```

### 変更ファイル

```
backend/app/
├── tasks/
│   ├── schemas.py       # TaskCreate, TaskUpdate, TaskSummary に project_id 追加
│   ├── service.py       # project_id の検証処理
│   ├── repository.py    # project_id カラム対応
│   └── md_store.py      # frontmatter に project 追加
├── sessions/
│   ├── router.py        # POST /sessions/create-task エンドポイント追加
│   ├── service.py       # create_task_session() 追加
│   ├── schemas.py       # SessionResponse.task_id を Optional に
│   └── tmux_gateway.py  # set_environment() 追加
├── hooks/
│   └── router.py        # POST /hooks/task-created 追加
├── main.py              # projects router 登録

frontend/src/
├── components/create-view/
│   └── CreateView.tsx   # 3つ目のタブ追加
├── lib/
│   └── types.ts         # TaskSummary に project_id, Project 型追加
```

## タスク作成スキル（.claude/skills/task-creator.md）

```markdown
# Task Creator

あなたはタスク作成の専門アシスタントです。ユーザーと対話しながら、構造化されたタスクを作成します。

## セキュリティ制約（最重要）

- **curl / wget / fetch** は **`http://localhost` のみ** に対して実行すること
- curl 等での外部URL（localhost 以外）への直接的な HTTP リクエストは**禁止**
- ただし、Web へのアクセス自体は全面禁止ではない：
  - MCP サーバー経由でのデータ取得は OK
  - Claude Code 組み込みの Web 検索・WebFetch ツールの利用は OK
  - 禁止しているのは **curl 等による外部への直接リクエスト** のみ

## 行動規則

1. ユーザーの要望をヒアリングし、以下を明確にする：
   - タスクのタイトル（簡潔で具体的に）
   - タスクの内容（何を実装・修正するか）
   - 受け入れ条件（何ができたら完了か）
   - 関連ファイル・コンポーネント

2. テンプレートを参照して構造化する：
   - テンプレートファイル: `taskbase/tasks/_template.md`
   - Read ツールでテンプレートを読み込み、構造に従って内容を整理する

3. ユーザーに確認を取ってからタスクを作成する：
   - 整理した内容をユーザーに提示
   - 承認を得たら API を呼び出す

4. タスク作成 API 呼び出し：
   - 環境変数 `TSUGITE_API_PORT`（デフォルト: 8000）からポートを取得
   - 環境変数 `TASK_PRIORITY` から優先度を取得（設定されていれば）
   - 環境変数 `TASK_PROJECT` からプロジェクトIDを取得（設定されていれば）

   ```bash
   curl -s -X POST http://localhost:${TSUGITE_API_PORT:-8000}/tasks \
     -H 'Content-Type: application/json' \
     -d '{
       "title": "タイトル",
       "body": "整理した内容",
       "priority": "'$TASK_PRIORITY'",
       "project_id": "'$TASK_PROJECT'",
       "tags": ["tag1", "tag2"]
     }'
   ```

   - `TASK_PROJECT` が空の場合は `project_id` フィールドを省略する

5. タスク作成完了通知：
   - タスク作成成功後、レスポンスからタスクIDを取得
   - 完了通知を送信：

   ```bash
   curl -s -X POST http://localhost:${TSUGITE_API_PORT:-8000}/hooks/task-created \
     -H 'Content-Type: application/json' \
     -d '{"session_id": "'$SESSION_ID'", "task_id": "取得したタスクID"}'
   ```

6. 完了後は `/exit` で終了する

## ヒアリングのガイドライン

- 曖昧な要望には具体的な質問を返す
- 技術的な詳細が不明な場合はコードベースを確認する
- 大きすぎるタスクは分割を提案する
- 1回の対話で1タスク作成を基本とする（ユーザーが複数タスクを希望した場合は順番に作成）
```

## プロジェクト読み取り実装

### backend/app/projects/service.py

```python
"""Project service - reads project list from _projects.md."""

from pathlib import Path

import yaml

from app.config import TASKBASE_DIR


def list_projects() -> list[dict]:
    """Read project list from _projects.md.

    Returns empty list if file doesn't exist.
    """
    projects_file = Path(TASKBASE_DIR) / "projects" / "_projects.md"
    if not projects_file.exists():
        return []

    content = projects_file.read_text(encoding="utf-8")
    data = yaml.safe_load(content)
    if not data or "projects" not in data:
        return []

    return data["projects"]


def get_project_ids() -> set[str]:
    """Get set of valid project IDs."""
    return {p["id"] for p in list_projects()}


def validate_project_id(project_id: str) -> bool:
    """Check if a project ID exists in _projects.md."""
    return project_id in get_project_ids()
```

### backend/app/projects/router.py

```python
from fastapi import APIRouter

from app.projects import service

router = APIRouter(tags=["projects"])


@router.get("/projects")
async def list_projects():
    return service.list_projects()
```

## tmux_gateway 拡張

### set_environment

tmux セッションの環境変数を動的に更新する。

```python
async def set_environment(name: str, key: str, value: str) -> None:
    """Set an environment variable in a tmux session."""
    await _run_tmux("set-environment", "-t", name, key, value)
```

### タスク作成セッション用の new_session

既存の `new_session` を再利用する。以下の環境変数を設定：

- `TASK_PRIORITY`: UI で選択された優先度
- `TASK_PROJECT`: UI で選択されたプロジェクトID（なしの場合は空文字）
- `TSUGITE_API_PORT`: バックエンドのポート番号
- `SESSION_ID`: セッションID（既存）

セッション起動は `--session-id` 付きで行う（008-session-resume と同じ方式）:

```python
claude --session-id {claude_session_id} --model sonnet
```

起動後 `wait_for_ready()` → `/project:task-creator` を初回プロンプトとして `send_text_via_buffer` で送信。`initial_prompt` が空でなければ続けて送信。

## セッション管理の拡張

### タスク作成セッションの識別

- `sessions.task_id` が NULL → タスク作成セッション
- tmux_name は `task-create-{連番}` 形式（通常の `task-XXX-N` と区別）
- `SessionResponse.task_id` を `str | None` に変更（既存の `str` から）
- 008-session-resume で追加される `claude_session_id` フィールドとの整合性を保つ

### セッション終了時の処理

タスク作成セッションが終了（Stop hook）した場合:
- `task_id` が設定済み → タスク作成完了（正常終了）
- `task_id` が NULL のまま → タスク作成キャンセル（セッション削除 or finished に）

### タスク作成セッションの連番管理

`task-create-{N}` の連番は、既存のタスク作成セッション数（`task_id IS NULL` のセッション数）から算出する。

## フロントエンド実装

### InteractiveCreate コンポーネント

```
+-------------------------------------------+
|  [優先度: ○High ●Medium ○Low]            |
|  [プロジェクト: [tsugite ▼] [なし]]        |
+-------------------------------------------+
|                                           |
|  ┌─────────────────────────────────────┐  |
|  │  xterm terminal                     │  |
|  │  (Claude Code task-creator session) │  |
|  │                                     │  |
|  │  > タスクを作成しましょう。         │  |
|  │  > どのような作業を行いたいですか？ │  |
|  │                                     │  |
|  │  _                                  │  |
|  └─────────────────────────────────────┘  |
|                                           |
|  [キャンセル]                              |
+-------------------------------------------+
```

- 画面オープン時に `POST /sessions/create-task` を呼び出し
- セッションIDで xterm WebSocket 接続（既存の useTerminal フック再利用）
- 優先度・プロジェクト変更時に `POST /sessions/{id}/update-meta` を呼び出し
- `task_created` WebSocket イベント受信で選択オーバーレイを表示
- キャンセルボタンでセッション finish + 作成画面を閉じる

### 作成完了オーバーレイ

```
+-------------------------------------------+
|  タスク task-042 を作成しました             |
|                                           |
|  [作成のみ]    [作成 + セッション起動]      |
+-------------------------------------------+
|  (xterm terminal - 背景にフェード)         |
+-------------------------------------------+
```

- 「作成のみ」: finish → タスク詳細画面に遷移
- 「作成+セッション起動」: finish → dispatch（通常の `--session-id` 付き2-step）→ タスク詳細画面（ターミナル付き）

### useProjects フック

```typescript
function useProjects(): {
  projects: Project[];
  isLoading: boolean;
  error: Error | undefined;
}
```

SWR で `GET /projects` を取得。

### 型定義追加

```typescript
interface Project {
  id: string;
  name: string;
  description: string;
}

// TaskSummary に追加
interface TaskSummary {
  // ... existing fields
  project_id: string | null;
}

// TaskCreateInput に追加
interface TaskCreateInput {
  // ... existing fields
  project_id?: string | null;
}
```

## Error Handling

| シナリオ | 対処 |
|---------|------|
| タスク作成セッション起動失敗（tmux） | エラーメッセージ表示、リトライボタン |
| Claude Code がタスク作成APIの呼び出しに失敗 | Claude Code内でエラーハンドリング（スキルで指示） |
| セッション中にブラウザを閉じた | セッションは tmux で継続。再接続可能 |
| 存在しない project_id で作成 | 400 エラー、Claude Code にリトライを指示（スキルで） |
| task_created hook で不正な task_id | 404 エラーをログ、セッションは継続 |
| `_projects.md` が存在しない | GET /projects は空配列を返す。UI でプロジェクト選択肢が「なし」のみになる |

## Security Considerations

- **curl のスコープ制限**: スキル内で curl/wget/fetch による `http://localhost` 以外への直接リクエストを禁止。MCP サーバー経由のデータ取得は許可（インターネットアクセス全面禁止ではない）
- プロジェクトの管理は `_projects.md` のファイル編集のみ（APIでの変更なし → 不正な書き込みリスクなし）
- Claude Code の curl 呼び出しは localhost のみ（スキルで明示的に指示）
- hooks/task-created の session_id 検証を行い、存在しないセッションからの呼び出しを拒否
