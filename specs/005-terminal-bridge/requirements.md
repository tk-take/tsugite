# Requirements: Terminal Bridge（xterm.js + WebSocket）

## Overview

ブラウザ上でClaude Codeのターミナルセッションを直接操作できるようにする。Phase 4で配置した TerminalPlaceholder を xterm.js に置き換え、WebSocket経由でバックエンドのtmuxセッションと双方向通信を行うことで、ブラウザだけでセッションの閲覧・入力が完結する。

## Related

- 全体設計: `docs/system-design/task-manager-architecture.md` §2.4（xterm.jsターミナル埋め込み — 通信方式・アクセス方式）, §9.2（データソース分類 — ターミナル出力）, §9.4（useTerminal hook）
- UI設計: `docs/ui/task-manager-ui-design.md` §4（タスクビュー右パネル — ターミナル）
- 依存Spec: `specs/004-frontend-kanban/`（フロントエンドUI基盤・TerminalPlaceholder — 実装済み）
- 依存Spec: `specs/003-hooks-integration/`（EventBus + WebSocket `/ws/events` — 実装済み）
- 後続Spec: `specs/006-slack-integration/`（Slack連携・チャットUI — Phase 6）

## User Stories

- ユーザーとして、ブラウザのタスクビューでClaude Codeのターミナル出力をリアルタイムに確認したい
- ユーザーとして、ブラウザのターミナルからClaude Codeに直接入力（返答・承認操作）を行いたい。`tmux attach` をCLIで実行する手間を省きたい
- ユーザーとして、ブラウザのターミナルサイズを変更したとき、tmuxセッション側も追従してレイアウトが崩れないようにしたい
- ユーザーとして、ネットワーク切断やページリロード後にターミナルに再接続したとき、直近の出力が復元されて文脈を失わないようにしたい
- ユーザーとして、セッションが存在しないタスクではターミナルの代わりに適切なプレースホルダーが表示されてほしい

## Functional Requirements

### バックエンド: WebSocket `/ws/terminal/{session_id}` エンドポイント

The system SHALL WebSocket `/ws/terminal/{session_id}` エンドポイントを提供する。

WHEN クライアントが `/ws/terminal/{session_id}` に接続した場合、the system SHALL:
1. `session_id` に対応するセッションをDBから取得する
2. セッションの `tmux_name` を使い、`tmux pipe-pane` で出力の読み取りを開始する
3. tmuxからの出力をリアルタイムにWebSocket経由でクライアントにバイナリフレームとして送信する

WHEN クライアントからWebSocketでデータを受信した場合、the system SHALL 受信データの種別に応じて処理を分岐する:
- 入力データ: `tmux send-keys` でtmuxセッションにキー入力を中継する
- リサイズイベント: `tmux resize-window` でtmuxウィンドウサイズを変更する

The system SHALL WebSocketメッセージのプロトコルとして、以下のJSON形式を使用する:
- クライアント→サーバー（入力）: `{"type": "input", "data": "<入力文字列>"}`
- クライアント→サーバー（リサイズ）: `{"type": "resize", "cols": <number>, "rows": <number>}`
- サーバー→クライアント（出力）: バイナリフレーム（ターミナル出力のrawバイト列）

### バックエンド: tmux連携

The system SHALL `tmux pipe-pane` を使用してtmuxセッションの出力をキャプチャする。出力の読み取りにはUnixパイプまたはUnixドメインソケットを使用する。

The system SHALL `tmux send-keys` を使用してクライアントからの入力をtmuxセッションに中継する。キー入力はリテラル文字列として送信する（エスケープ処理を適切に行う）。

The system SHALL `tmux resize-window` を使用してクライアントからのリサイズ要求を処理する。

WHEN FastAPIが再起動した場合、tmuxセッション自体は生存している。WebSocket再接続時に `get_or_create` により `pipe-pane` が再開始されるため、サーバー側での能動的な再接続処理は不要。

### バックエンド: 接続管理

WHEN WebSocket接続が確立された場合、the system SHALL 該当セッションの `pipe-pane` を開始する。

WHEN WebSocket接続が切断された場合、the system SHALL `pipe-pane` を停止し、関連するリソース（パイプ/ソケット、asyncioタスク）をクリーンアップする。

WHEN 同一セッションに複数のWebSocketクライアントが接続した場合、the system SHALL すべてのクライアントに出力を配信する（ブラウザとCLIからの同時アクセスをサポート）。リサイズ要求は last-writer-wins（最後に送信されたリサイズが適用される）とする。

IF `session_id` に該当するセッションがDBに存在しない場合、the system SHALL WebSocket接続をクローズし、エラーメッセージを返す。

IF セッションの `tmux_name` に対応するtmuxセッションが存在しない場合（tmuxセッション消失）、the system SHALL WebSocket接続をクローズし、エラーメッセージを返す。セッションの `status` を `finished` に修復する。

### バックエンド: スクロールバック復元

WHEN 新しいWebSocket接続が確立された場合、the system SHALL `tmux capture-pane` で現在のスクロールバックバッファ（最大1000行）を取得し、初回データとしてクライアントに送信する。これによりページリロードや再接続時に直近の出力が復元される。

### フロントエンド: xterm.jsターミナル

The system SHALL Phase 4 の `TerminalPlaceholder` コンポーネントを xterm.js ベースの `TerminalPane` コンポーネントに置き換える。

The system SHALL `@xterm/xterm` パッケージと `@xterm/addon-fit`（自動リサイズ）、`@xterm/addon-web-links`（URLクリック）を使用する。

The system SHALL ターミナル背景色を `#1C1917`（bgTerminal トークン）に設定する。Phase 4 のアイボリー背景から黒背景に切り替える。

The system SHALL macOS風タイトルバー（装飾ウィンドウボタン + tmuxセッション名 + セッション状態表示）を維持する。

### フロントエンド: WebSocket接続管理

The system SHALL `useTerminal(sessionId)` カスタムhookを提供する。このhookは以下を管理する:
- xterm.js Terminal インスタンスの生成とDOMへのアタッチ
- WebSocket `/ws/terminal/{session_id}` への接続
- WebSocket受信データの xterm.js への書き込み
- xterm.js の `onData` イベントからWebSocketへの入力送信
- コンポーネントアンマウント時のクリーンアップ（WebSocket切断、Terminalインスタンスのdispose）

WHEN `sessionId` が変更された場合（タスク切り替え時）、the system SHALL 現在のWebSocket接続を切断し、新しいセッションに再接続する。

WHEN WebSocket接続が切断された場合、the system SHALL 自動再接続を試みる。再接続時には `tmux capture-pane` による出力復元が行われる。

IF WebSocket再接続が最大リトライ回数を超過した場合、the system SHALL ターミナル領域にエラーメッセージを表示する。

### フロントエンド: リサイズ対応

WHEN xterm.js のターミナルサイズが変更された場合（ブラウザウィンドウリサイズ、パネルリサイズ）、the system SHALL:
1. `@xterm/addon-fit` で新しい cols/rows を算出する
2. WebSocket経由でリサイズイベントをバックエンドに送信する
3. バックエンドが `tmux resize-window` を実行してtmuxセッションのサイズを同期する

The system SHALL リサイズイベントをデバウンスする（例: 100ms）。急速な連続リサイズでバックエンドに過剰な `tmux resize-window` コマンドが送信されることを防ぐ。

### フロントエンド: セッション状態による表示切り替え

WHEN タスクにアクティブなセッション（running / suspended / stopped）が存在する場合、the system SHALL 右パネルに xterm.js ターミナルを表示する。

WHEN タスクにアクティブなセッションが存在しない場合（セッション未作成 or 全セッションが finished）、the system SHALL 右パネルにプレースホルダーを表示する（「セッションなし」メッセージ + CLIアクセス方法）。

WHEN セッションの status が `finished` に変わった場合、the system SHALL ターミナル接続を切断し、プレースホルダー表示に切り替える。

## Acceptance Criteria

- [ ] `@xterm/xterm`、`@xterm/addon-fit`、`@xterm/addon-web-links` がインストールされている
- [ ] タスクビュー右パネルに xterm.js ターミナルが表示される（黒背景 #1C1917）
- [ ] macOS風タイトルバー（装飾ウィンドウボタン + tmuxセッション名）が表示される
- [ ] WebSocket `/ws/terminal/{session_id}` でtmux出力がリアルタイムにブラウザに表示される
- [ ] ブラウザのターミナルからキー入力がtmuxセッションに中継される
- [ ] ブラウザウィンドウリサイズ時にtmuxセッションのサイズが追従する
- [ ] リサイズイベントがデバウンスされている
- [ ] ページリロード・再接続時にスクロールバックバッファが復元される
- [ ] WebSocket切断時に自動再接続が動作する
- [ ] 再接続の最大リトライ超過時にエラーメッセージが表示される
- [ ] タスク切り替え時に前のWebSocket接続が切断され、新しいセッションに接続される
- [ ] セッションが存在しないタスクではプレースホルダーが表示される
- [ ] セッションが `finished` になるとターミナルが切断されプレースホルダーに切り替わる
- [ ] tmuxセッション消失時にWebSocket接続がクローズされ、セッションstatusが修復される
- [ ] 同一セッションへの複数クライアント接続がサポートされている
- [ ] 存在しない `session_id` での接続時にエラーが返される
- [ ] `useTerminal` hookのクリーンアップでリソースリークが発生しない
- [ ] Biome lint/format がクリーン
- [ ] TypeScript型エラーがない
- [ ] ruff check / ruff format --check がクリーン
- [ ] pytest が全テスト通過する

## Out of Scope

- Slack連携・チャットUI → Phase 6 `specs/006-slack-integration/`
- サイドバーの「チャット」タブ → Phase 6
- ターミナル内の出力パース・ハイライト（Claude Code独自のUI要素の特別な表示）→ 将来検討
- ターミナル録画・再生（finished セッションの出力閲覧）→ 将来検討
- ターミナルのスプリット表示（複数ターミナル並列表示）→ 将来検討
- DBスキーマの追加（既存の sessions テーブルの tmux_name を使用）
