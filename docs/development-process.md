# tsugite — 開発プロセス

スペック駆動開発の運用ルールとフェーズ計画を定義する。

---

## 1. フェーズ計画

| Phase | スペック                       | 成果物             | 動くもの                                         |
| ----- | ------------------------------ | ------------------ | ------------------------------------------------ |
| **0** | `specs/000-project-setup/`     | プロジェクト基盤   | Python/Node環境、DB初期化、空アプリ起動          |
| **1** | `specs/001-task-crud/`         | タスクCRUD         | `task new` → MD + DB登録、`task list` で一覧表示 |
| **2** | `specs/002-session-dispatch/`  | セッションdispatch | `task dispatch` → tmux起動 → Claude Code実行     |
| **3** | `specs/003-hooks-integration/` | Hooks連携          | Stop/Notification/UserPromptSubmitで状態自動遷移 |
| **4** | `specs/004-frontend-kanban/`   | ブラウザUI基盤     | Vite + React + Kanbanボード + WebSocket状態更新  |
| **5** | `specs/005-terminal-bridge/`   | ターミナル埋め込み | xterm.js → WebSocket → tmux pipe-pane            |
| **6** | `specs/006-slack-integration/` | Slack連携          | Socket Mode受信 → ブラウザ表示                   |

---

## 2. スペックの構成

各フェーズのスペックは `specs/XXX/` ディレクトリに3ファイルで構成する。

```
specs/
├── _template/              # テンプレート
├── 000-project-setup/
│   ├── requirements.md     # 何を作るか・完了条件
│   ├── design.md           # どう作るか・API・データモデル
│   └── tasks.md            # タスク分解・進捗管理
├── 001-task-crud/
│   └── ...
└── ...
```

### 各ファイルの役割

| ファイル          | いつ書く                       | 誰が読む                  | 目的                                |
| ----------------- | ------------------------------ | ------------------------- | ----------------------------------- |
| `requirements.md` | 実装前に確定                   | 人間が判断基準として      | ゴールと完了条件の定義              |
| `design.md`       | 実装前に確定                   | Claude Codeが実装時に参照 | 実装仕様（API・モデル・シーケンス） |
| `tasks.md`        | 実装前にざっくり、実装中に更新 | 人間が進捗確認            | 作業の分解と進捗トラッキング        |

`design.md` が最も重要。Claude Codeセッションに渡す「実装指示書」として機能する。
architecture.md は全体方針、`design.md` は「このフェーズで何をどう作るか」の具体。

### requirements.md の記述ルール

- 基本は**日本語**で記述する（User Stories、説明文、Acceptance Criteria 等）
- **EARS形式の約束語**（WHEN, IF, WHILE, WHERE, the system SHALL, SHALL NOT 等）は**英語のまま**使用する
- 例: `WHEN ユーザーがタスクを作成した場合、the system SHALL タスクIDを自動採番する。`
- これにより、仕様の厳密さ（EARS形式）と読みやすさ（日本語）を両立する

### architecture.md と design.md の関係

`docs/system-design/task-manager-architecture.md` は全体設計のリファレンスとしてそのまま残す。ただし各フェーズの `design.md` を書く際に、architecture.md の該当セクションの内容を引用・具体化して取り込む。実装時の正本は各フェーズの `design.md` とする。

例:

- `specs/001-task-crud/design.md` ← architecture.md §8 エラーハンドリングの該当部分を含む
- `specs/004-frontend-kanban/design.md` ← architecture.md §9 フロントエンド状態管理を含む

architecture.md 自体を分割・編集する必要はない。フェーズの design.md 側で必要な情報を集約することで、Claude Codeに渡すコンテキストが自然に絞られる。

---

## 3. tasks.md の運用ルール

### ステータス表記

- `[ ]` 未着手
- `[~]` 進行中
- `[x]` 完了

### 運用

- タスクの粒度は「1回のClaude Codeセッションで完了できる」サイズにする
- `[x]` は実装＋テスト通過を確認した上でチェックする
- `Notes` セクションに実装中の判断・気づきを日付付きで追記する
- フェーズ全体の完了条件（Acceptance Criteria全チェック）を冒頭に置く

### 構成例

```markdown
# Tasks: タスクCRUD

## Status: In Progress

## 完了条件

- [ ] 全タスクが完了
- [ ] スモークテスト通過
- [ ] requirements.md の Acceptance Criteria 全チェック

---

## 1. DB層

- [x] SQLiteスキーマ作成
- [~] task_repository.py

## 2. Service層

- [ ] task_service.py

---

## Notes

- 2026-03-15: WALモード不採用（個人ツールで不要）
```

---

## 4. ADR（Architecture Decision Records）

`docs/decisions/` に判断記録を残す。
architecture.md に書くほどではないが、後で「なぜこうしたか」を思い出したい判断が対象。

**書くタイミング**: 迷った末に決めたときだけ。自明な選択は書かない。

### フォーマット

```markdown
# ADR-XXX: [タイトル]

## Status: Accepted / Superseded / Deprecated

## Date: YYYY-MM-DD

## Context

[背景・課題]

## Decision

[決定内容]

## Consequences

[結果・トレードオフ]
```

---

## 5. git ブランチ戦略

```
main
├── phase/000-project-setup
├── phase/001-task-crud
├── phase/002-session-dispatch
└── ...
```

- フェーズ単位でブランチを切り、完了時に main へマージ
- フェーズ内のコミットはタスク単位で細かく
- 1人開発なのでPRは不要、直接マージ

---

## 6. チーム運用（TeamCreate ワークフロー）

各フェーズは TeamCreate でチームを構築し、メンバーを Agent ツールで起動して進める。
boss セッション（ユーザーが操作する親セッション）はチームの構築・タスク管理・調整・判断に専念し、直接コードを書かない。

### 6.1 チームのライフサイクル

```
TeamCreate → TaskCreate(複数) → Agent(メンバー起動) → 作業
  → SendMessage(メンバー間連携) → TaskUpdate(完了)
  → SendMessage(shutdown_request) → TeamDelete
```

- メンバーが idle になるのは正常。SendMessage で起こせる
- メンバー間の情報共有は SendMessage で行う（テキスト出力は他メンバーに見えない）
- 全作業完了後は必ず shutdown_request → TeamDelete で後片付け

### 6.2 メンバー起動時の Skill 注入

メンバーを Agent ツールで起動する際、prompt の先頭に `/project:<skill名>` を記述してスキルの専門知識を注入する。

```
Agent(
  name="backend-coder",
  team_name="phase-2-impl",
  mode="auto",
  prompt="""
    /project:backend-coder

    ## コンテキスト
    - フェーズ: specs/002-session-dispatch/
    - design.md を読んでから作業開始

    ## タスク
    sessions/repository.py を実装してください。
  """
)
```

利用可能なスキル:

| スキル | 役割 |
|--------|------|
| `/project:backend-coder` | Python / FastAPI / DB 実装 + テスト |
| `/project:frontend-coder` | Vite + React / Tailwind 実装 |
| `/project:spec-writer` | 設計書作成（requirements/design/tasks） |
| `/project:reviewer` | コードレビュー（セキュリティ・品質・整合性） |

- 同じ役割を複数起動する場合はサフィックスを付ける（例: `backend-coder-1`, `backend-coder-2`）

### 6.3 実装タスクのフロー

```
1. specs/XXX/ の design.md と tasks.md を読む
2. TeamCreate でチームを作成する（命名: phase-{番号}-impl）
3. TaskCreate でタスクリストを作成する（依存関係も設定）
4. メンバーを Agent ツールで起動する（skill を prompt で渡す）
   - 独立タスクのメンバーは run_in_background で並行起動
   - 依存タスクはメンバー間で SendMessage 連携、または直列起動
5. 全実装タスク完了後、reviewer メンバーを起動してコードレビュー
6. レビュー指摘があれば修正メンバーを再起動
7. 全メンバーに shutdown_request を送信 → TeamDelete
8. tasks.md のチェックボックスを更新
9. requirements.md の Acceptance Criteria を全項目確認
```

#### 起動例（実装タスク）

```python
# 1. チーム作成
TeamCreate(team_name="phase-2-impl", description="Phase 2 セッション管理実装")

# 2. タスク作成
TaskCreate(subject="sessions/repository.py 実装", description="...")
TaskCreate(subject="sessions/tmux_gateway.py 実装", description="...")
TaskCreate(subject="sessions/service.py 実装", description="...")  # ↑2つに依存

# 3. 並行メンバー起動（独立タスク）
Agent(name="backend-coder-1", team_name="phase-2-impl", mode="auto",
      run_in_background=true,
      prompt="/project:backend-coder sessions/repository.py を実装...")

Agent(name="backend-coder-2", team_name="phase-2-impl", mode="auto",
      run_in_background=true,
      prompt="/project:backend-coder sessions/tmux_gateway.py を実装...")

# 4. 依存タスクは完了通知を待ってから起動、または SendMessage で連携

# 5. レビュー（省略禁止）
Agent(name="reviewer", team_name="phase-2-impl", mode="auto",
      prompt="/project:reviewer Phase 2 の全実装をレビュー...")

# 6. 後片付け
SendMessage(to="*", message={type: "shutdown_request", reason: "全作業完了"})
TeamDelete()
```

### 6.4 スペック作成タスクのフロー

```
1. TeamCreate でチームを作成する（命名: phase-{番号}-spec）
2. spec-writer メンバーを起動（/project:spec-writer スキル付き）
3. spec-writer 完了後、reviewer メンバーを起動（/project:reviewer スキル付き）
4. reviewer から指摘があれば spec-writer で修正 → reviewer で再レビュー
5. 全メンバーに shutdown_request → TeamDelete
6. ユーザーに最終確認を求める
```

#### 起動例（スペック作成）

```python
TeamCreate(team_name="phase-3-spec", description="Phase 3 スペック作成")

Agent(name="spec-writer", team_name="phase-3-spec", mode="auto",
      prompt="/project:spec-writer Phase 3 Hooks連携のスペックを作成...")
# → 完了後
Agent(name="reviewer", team_name="phase-3-spec", mode="auto",
      prompt="/project:reviewer Phase 3 のスペックをレビュー...")
# → 後片付け
SendMessage(to="*", message={type: "shutdown_request", reason: "全作業完了"})
TeamDelete()
```

### 6.5 並行判定の基準

**並行実行できる場合:**
- backend と frontend が別ファイルを編集する場合
- 複数の独立した backend タスク（異なるモジュール）

**直列実行すべき場合:**
- frontend が backend の API レスポンス形式に依存する場合（backend → frontend の順）
- 実装 → その実装のレビュー（coder → reviewer の順）
- 同じファイルを複数メンバーが編集する場合

### 6.6 運用原則

- **簡易な修正は boss が直接行ってよい** — 規模が大きい作業はチームを構築して進める。迷う場合はユーザーに確認する
- **並行実行を積極的に活用** — 独立したタスクは別メンバーで同時に進める
- **メンバー間連携は SendMessage** — boss 経由でなくメンバー同士が直接やり取りできる
- **判断が必要な場面ではユーザーに確認** — 設計判断や方針変更は boss セッションで決定する

---

## 7. コーディング規約の管理

- フォーマット・リントのルールは `pyproject.toml`（ruff設定）と `biome.json` をそのまま正本とする。ドキュメントで二重管理しない
- CLAUDE.md にはツール名（ruff / Biome / pytest）を記載しておき、Claude Codeが適切に従えるようにする
- 実装が進む中でツールが強制できないルール（命名規則、import順、エラーハンドリングの流儀など）が出てきた場合は CLAUDE.md に追記する
- 量が増えた場合は `docs/coding-conventions.md` に切り出す

---

## 8. ドキュメント全体マップ

```
docs/
├── system-design/
│   └── task-manager-architecture.md   # 全体アーキテクチャ（確定済み）
├── ui/
│   ├── task-manager-ui-design.md      # UI/UX設計（確定済み）
│   └── task-manager-mock.jsx          # UIモック（方向性確認用）
├── decisions/                         # ADR（随時追加）
└── development-process.md            # 本ドキュメント

specs/
├── _template/                         # スペックテンプレート
└── XXX-feature-name/                  # フェーズごとのスペック

CLAUDE.md                             # Claude Code向けプロジェクト概要
```
