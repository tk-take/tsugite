# Requirements: インタラクティブタスク作成

## Overview

現在のタスク作成UIはテキストエリアに自然言語を書いて送信するだけで、AIとの対話なしに一方的にタスクを作成している。
xterm端末を埋め込み、タスク作成専用のClaude Codeセッションを起動してAIと対話しながらタスクを作成することで、要件の曖昧さを解消し、質の高いタスク定義を実現する。

## Related

- 依存Spec: specs/001-task-crud/（タスクCRUD）
- 依存Spec: specs/002-session-dispatch/（セッション管理・tmux連携）
- 依存Spec: specs/005-terminal-bridge/（xterm.js + WebSocket）
- 将来拡張: specs/006-slack-integration/（Slackメッセージからのタスク作成）

## User Stories

- As a ユーザー, I want to AIと対話しながらタスクを作成する so that 要件の曖昧さを解消し、構造化されたタスク定義を得られる
- As a ユーザー, I want to タスク作成時にUI上で優先度とプロジェクトを選択する so that メタデータをターミナル操作なしに設定できる
- As a ユーザー, I want to タスクテンプレートがClaude Codeに自動で読み込まれる so that 毎回テンプレートの説明をしなくてよい
- As a ユーザー, I want to プロジェクトをリストから選択（または「なし」を選択）する so that タスクをプロジェクト単位で分類できる

## Functional Requirements (EARS Format)

### タスク作成セッション起動

#### Event-driven

WHEN ユーザーがタスク作成画面を開いた, the system SHALL タスク作成専用のClaude Codeセッション（tmux）を起動し、xterm端末に表示する。

WHEN タスク作成セッションを起動する, the system SHALL タスク作成用スキル（`task-creator`）をClaude Codeに付与する。

WHEN タスク作成セッションを起動する, the system SHALL タスクテンプレートをClaude Codeが読み込める場所に配置し、スキル内でテンプレートのパスを指示する。

### プロジェクト・優先度選択

#### Ubiquitous

The system SHALL タスク作成画面に優先度選択UI（high / medium / low）を表示する。

The system SHALL タスク作成画面にプロジェクト選択UI（リスト + 「なし」オプション）を表示する。

#### Event-driven

WHEN ユーザーが優先度またはプロジェクトを変更した, the system SHALL 選択値をClaude Codeセッションのコンテキストに反映する（環境変数またはメッセージ送信）。

### タスク作成完了

#### Event-driven

WHEN Claude Codeがタスク作成API（POST /tasks）を呼び出した, the system SHALL UIに選択済みの優先度・プロジェクトをマージしてタスクを作成する。

WHEN タスクが正常に作成された, the system SHALL ユーザーに「作成のみ」または「作成+セッション起動」を選択するUIを表示する。

WHEN ユーザーが「作成のみ」を選択した, the system SHALL タスク作成セッションを終了し、作成されたタスクの詳細画面に遷移する。

WHEN ユーザーが「作成+セッション起動」を選択した, the system SHALL タスク作成セッションを終了し、作成されたタスクに対してdispatch（通常のClaude Codeセッション）を起動し、タスク詳細画面に遷移する。

### プロジェクト管理

#### Ubiquitous

The system SHALL プロジェクト一覧を `taskbase/projects/_projects.md` から読み取り、API（GET /projects）で返す。

The system SHALL タスクにプロジェクトフィールド（nullable）を持たせる。

The system SHALL プロジェクトフォルダ（`taskbase/projects/{project_id}/`）をプロジェクトごとに作成する。

### スキル・テンプレート

#### Ubiquitous

The system SHALL タスク作成用スキル（`.claude/skills/task-creator.md`）を用意し、タスク作成セッションに自動付与する。

The system SHALL 既存のタスクテンプレート（`taskbase/tasks/_template.md`）をClaude Codeが参照できるようスキル内で指示する。

### 拡張性

#### Optional

WHERE Slack連携が有効, the system SHALL Slackメッセージの内容を初期プロンプトとしてタスク作成セッションに送信できる。

## Acceptance Criteria

- [ ] タスク作成画面でxterm端末が表示され、Claude Codeと対話できる
- [ ] タスク作成用スキル（task-creator）がセッションに自動付与される
- [ ] タスクテンプレートがClaude Codeから参照可能
- [ ] UI上で優先度（high/medium/low）を選択できる
- [ ] UI上でプロジェクトをリストから選択でき、「なし」も選択できる
- [ ] Claude Codeが対話を通じてタスクを作成すると、選択済みメタデータがマージされる
- [ ] タスク作成完了後、「作成のみ」と「作成+セッション起動」を選択できる
- [ ] 「作成のみ」選択時、セッション終了しタスク詳細画面に遷移する
- [ ] 「作成+セッション起動」選択時、タスクのdispatchが実行されタスク詳細画面に遷移する
- [ ] GET /projects が `_projects.md` からプロジェクト一覧を返す
- [ ] タスクにproject_idフィールドが追加されている
- [ ] 既存のタスク作成（QuickCreate / DetailCreate）は引き続き動作する

## Out of Scope

- Slackメッセージからの直接タスク作成（006-slack-integrationで対応、ただし本specでAPIの拡張性は確保する）
- タスクテンプレートのUI上での編集（ファイル編集で対応）
- プロジェクトの階層構造（フラットなリストのみ）
