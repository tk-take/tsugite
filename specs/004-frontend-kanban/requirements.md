# Requirements: フロントエンドUI基盤

## Overview

ブラウザベースのタスク管理UIを構築し、タスクの一覧表示・詳細閲覧・新規作成・リアルタイム状態更新を実現する。CLI操作に依存せず、ブラウザだけでタスク管理の主要操作を完結できるようにする。

## Related

- 全体設計: `docs/system-design/task-manager-architecture.md` §5.4（フロントエンド構成）, §9（フロントエンド状態管理）
- UI設計: `docs/ui/task-manager-ui-design.md`（画面構成・コンポーネント設計・カラートークン）
- 依存Spec: `specs/003-hooks-integration/`（EventBus + WebSocket `/ws/events` — 実装済み）
- 後続Spec: `specs/005-terminal-bridge/`（xterm.jsターミナル埋め込み — Phase 5）, `specs/006-slack-integration/`（Slack連携UI — Phase 6）

## User Stories

- ユーザーとして、ブラウザでタスクの一覧を確認し、各タスクの状態（backlog/todo/in_progress/done）をひと目で把握したい
- ユーザーとして、タスクを選択して詳細情報（タイトル・優先度・タグ・MD本文・セッション履歴）を確認したい
- ユーザーとして、ブラウザからタスクを新規作成し、そのままClaude Codeセッションをdispatchしたい
- ユーザーとして、セッションの状態変化（running/suspended/stopped）がリアルタイムにブラウザに反映されるのを見たい
- ユーザーとして、suspendedセッションを持つタスクがブラウザ上で目立つように表示され、素早く対応したい
- ユーザーとして、進行中タスクの全体像をカードグリッドで俯瞰したい

## Functional Requirements

### プロジェクトセットアップ

The system SHALL Vite + React 19 + Tailwind CSS 4 のSPAとして構築する。

The system SHALL SWR を使用してREST APIからのデータフェッチとキャッシュを管理する。

The system SHALL WebSocket `/ws/events` を購読し、イベント受信時にSWRキャッシュを `mutate()` で無効化してリアルタイム更新を実現する。

### サイドバー

The system SHALL 画面左に固定幅（272px）のサイドバーを表示する。

The system SHALL サイドバーヘッダーにアプリ名「Task Manager」と新規作成ボタン「+」を表示する。WHEN 「+」ボタンがクリックされた場合、the system SHALL 新規作成ビューに遷移する。

The system SHALL サイドバーに「タスク」「一覧」の2つのセグメントコントロール（タブ）を表示する。アクティブタブは白背景＋シャドウで区別する。

WHEN 「タスク」タブが選択されている場合、the system SHALL サイドバーにタスク項目のリストを表示する。タスク項目は以下のセクションに分類する:
- 「要対応」セクション: `in_progress` かつセッションが `suspended` のタスク（件数バッジ付き）
- 「実行中」セクション: `in_progress` かつセッションが `running` のタスク（件数バッジ付き）
- 「その他」セクション: 上記以外の `in_progress`、`todo`、`backlog` のタスク

WHEN サイドバーのタスク項目がクリックされた場合、the system SHALL メインエリアにタスクビューを表示する。選択中のタスク項目は左ボーダー＋白背景＋微シャドウでハイライトする。

WHEN 「一覧」タブが選択されている場合、the system SHALL メインエリアに一覧ビュー（カードグリッド）を表示する。

IF `GET /tasks` または `GET /sessions` の取得に失敗した場合、the system SHALL サイドバーにエラーメッセージを表示する。

IF タスクが0件の場合（全セクション空）、the system SHALL サイドバーに空状態メッセージを表示する（例: 「タスクがありません」）。

### タスクビュー

The system SHALL タスクビューをメインエリアに左右分割で表示する。左パネルにタスク情報、右パネルにターミナルプレースホルダー（Phase 5で実装）を配置する。

The system SHALL 左パネルのヘッダーにタスクID（monospace）、StatusBadge、PriorityDot、タスクタイトル（h2, 太字）、タグ一覧を表示する。

The system SHALL 左パネルに「タスク内容」「セッション履歴」の2つのタブを提供する。
- 「タスク内容」タブ: MDファイルのbody部分をレンダリングする（見出し・リスト・テキストのシンプルな表示）
- 「セッション履歴」タブ: `GET /tasks/{id}/sessions` から取得したセッション一覧を表示する（セッション名 + 日付 + ステータス）

WHEN タスクに `suspended` 状態のセッションが存在する場合、the system SHALL 左パネル下部にオレンジ系背景の「AIからの質問」プロンプトを固定表示する。

The system SHALL 右パネルに「ターミナル（Phase 5で実装）」のプレースホルダーを表示する。macOS風タイトルバー（装飾ウィンドウボタン + tmuxセッション名）を含む。

WHEN タスクにアクティブなセッション（running/suspended/stopped）が存在する場合、the system SHALL 右パネルのタイトルバーに「セッション終了」ボタンを表示する。クリック時に `POST /sessions/{session_id}/finish` を呼び出す。

IF `GET /tasks/{id}` の取得に失敗した場合（404等）、the system SHALL タスクビューにエラーメッセージを表示する。

IF タスクの `body` が空の場合、the system SHALL 「タスク内容」タブに空状態メッセージを表示する。

IF セッション履歴が0件の場合、the system SHALL 「セッション履歴」タブに空状態メッセージを表示する。

IF Dispatch または Finish API呼び出しが失敗した場合、the system SHALL トーストでエラーを表示する。

### タスク情報の操作

WHEN タスクのステータスを変更する場合、the system SHALL `PATCH /tasks/{id}` を呼び出してDBを更新する。

WHEN タスクビューでDispatchボタンがクリックされた場合、the system SHALL `POST /tasks/{id}/dispatch` を呼び出して新規セッションを作成する。

### 一覧ビュー

The system SHALL `in_progress` のタスクをカード形式でグリッド表示する（`repeat(auto-fill, minmax(400px, 1fr))`）。

IF `in_progress` タスクが0件の場合、the system SHALL 空状態メッセージを表示する。

WHEN カードがクリックされた場合、the system SHALL タスクビューに遷移する。

WHEN タスクに `suspended` セッションが存在する場合、the system SHALL カード上でメッセージプレビューをオレンジ背景で強調表示する。

### 新規作成ビュー

The system SHALL 「AIに指示」（デフォルト）と「手動入力」の2つのモードをタブ切り替えで提供する。

WHEN 「AIに指示」モードで「セッションを起動」がクリックされた場合、the system SHALL:
1. 入力テキスト + オプション（優先度・タグ）を `POST /tasks` に送信する
2. 続けて `POST /tasks/{id}/dispatch` でセッションを起動する
3. タスクビューに自動遷移する

WHEN 「手動入力」モードで「作成のみ」がクリックされた場合、the system SHALL `POST /tasks` でタスクを作成し、サイドバーに反映する。

WHEN 「手動入力」モードで「作成+セッション起動」がクリックされた場合、the system SHALL タスク作成後に `POST /tasks/{id}/dispatch` でセッションを起動し、タスクビューに自動遷移する。

IF タスク作成API（`POST /tasks`）が失敗した場合、the system SHALL トーストでエラーを表示し、フォームの入力内容を保持する。

IF 「AIに指示」モードでテキストが未入力のまま「セッションを起動」がクリックされた場合、the system SHALL バリデーションエラーを表示する。

### リアルタイム更新

The system SHALL アプリ起動時にWebSocket `/ws/events` に接続する。

WHEN WebSocketからイベントを受信した場合、the system SHALL SWRの `mutate()` を呼び出して `/tasks` と `/tasks/{id}/sessions` のキャッシュを無効化する。現在のイベントタイプは `session_status_changed` のみだが、将来 `task_status_changed`, `session_started`, `session_finished` 等が追加されても同様に処理する。

IF WebSocket接続が切断された場合、the system SHALL 自動再接続を試みる。

IF WebSocket再接続が最大リトライ回数（10回）を超過した場合、the system SHALL 接続状態を `disconnected` にし、ユーザーに手動リロードを促すメッセージを表示する。

The system SHALL WebSocket接続状態（connected/reconnecting/disconnected）をReact Contextで管理し、UIに接続状態インジケーターを表示する。

### カラー・スタイリング

The system SHALL UI設計書で定義されたカラートークン（bg=#FAF8F3, bgSidebar=#ECE6DA, accent=#8B6914, waiting=#C4540A, active=#2D7A3A 等）を使用する。

The system SHALL アイボリー基調 + ブラウン系アクセントのビジュアルスタイルを適用する。Phase 4 のターミナルプレースホルダーもアイボリー基調とする（Phase 5 で xterm.js を導入する際に黒背景に切り替える）。

## Acceptance Criteria

- [ ] `npm run dev` でフロントエンドが起動し、ブラウザでアクセスできる
- [ ] サイドバーにタスク一覧が表示される（`GET /tasks` からフェッチ）
- [ ] サイドバーのタスク項目クリックでタスクビューが表示される
- [ ] タスクビュー左パネルにタスク情報（ID・タイトル・ステータス・タグ・MD本文）が表示される
- [ ] タスクビュー左パネルの「セッション履歴」タブでセッション一覧が表示される
- [ ] タスクビュー右パネルにターミナルプレースホルダーが表示される
- [ ] 一覧ビューで`in_progress`タスクがカードグリッドで表示される
- [ ] 新規作成ビューからタスクを作成できる（`POST /tasks`）
- [ ] 新規作成ビューから作成+dispatchできる（`POST /tasks` → `POST /tasks/{id}/dispatch`）
- [ ] WebSocket `/ws/events` でリアルタイム更新が動作する（SWRキャッシュ無効化）
- [ ] WebSocket切断時に自動再接続が動作し、接続状態インジケーターに反映される
- [ ] suspendedセッションを持つタスクがサイドバー「要対応」セクションに表示される
- [ ] カラートークンがUI設計書通りに適用されている
- [ ] サイドバーでAPI取得失敗時にエラーメッセージが表示される
- [ ] タスク0件時にサイドバーに空状態メッセージが表示される
- [ ] タスクビューで`GET /tasks/{id}`失敗時にエラーメッセージが表示される
- [ ] タスクのbodyが空の場合に「タスク内容」タブに空状態メッセージが表示される
- [ ] セッション履歴0件時に「セッション履歴」タブに空状態メッセージが表示される
- [ ] Dispatch/Finish API失敗時にトーストでエラーが表示される
- [ ] 一覧ビューで`in_progress`タスク0件時に空状態メッセージが表示される
- [ ] 新規作成でAPI失敗時にトーストでエラーが表示され、フォーム入力内容が保持される
- [ ] 「AIに指示」モードでテキスト未入力時にバリデーションエラーが表示される
- [ ] WebSocket再接続が最大リトライ回数超過時に`disconnected`状態になり手動リロード促進メッセージが表示される
- [ ] Biome lint/formatがクリーン
- [ ] TypeScript型エラーがない

## Out of Scope

- ターミナル埋め込み（xterm.js）→ Phase 5 `specs/005-terminal-bridge/`
- チャットビュー / Slack連携UI → Phase 6 `specs/006-slack-integration/`
- サイドバーの「チャット」タブ → Phase 6
- サイドバーのSlack接続状態インジケーター → Phase 6
- ドラッグ&ドロップによるタスク並び替え → 将来検討
- ダークモード → 将来検討
