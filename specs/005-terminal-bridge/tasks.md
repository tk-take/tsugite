# Tasks: Terminal Bridge（xterm.js + WebSocket）

## Status Legend

- [ ] 未着手
- [~] 進行中
- [x] 完了

---

## 完了条件

- [x] 全タスクが完了
- [x] requirements.md の Acceptance Criteria 全チェック
- [x] `npm run dev` + `uv run uvicorn app.main:app --reload` でターミナル機能が動作する
- [x] Biome lint/format がクリーン
- [x] TypeScript 型エラーがない
- [x] ruff check / ruff format --check がクリーン
- [x] pytest が全テスト通過する

---

## 1. バックエンド: tmux_gateway 拡張

- [x] Task 1: tmux_gateway.py に pipe-pane / capture-pane / resize-window 関数を追加
  - 詳細: `pipe_pane(name, command)`、`pipe_pane_stop(name)`、`capture_pane(name) -> bytes`、`resize_window(name, cols, rows)` の4関数を既存の `tmux_gateway.py` に追加する。`_run_tmux` ヘルパーを利用する
  - 完了条件: 追加した関数が既存の `_run_tmux` を使って tmux コマンドを実行できる、ruff check/format クリーン

## 2. バックエンド: TerminalRelay + Manager

- [x] Task 2: TerminalRelay クラスと TerminalRelayManager の実装
  - 詳細: `app/terminal/relay.py` に実装。TerminalRelay は tmux_name を受け取り、FIFO 作成 → pipe-pane 開始 → asyncio タスクで出力読み取り → 全クライアントに配信。send_input は `send-keys -l`、resize は `resize-window`。capture_scrollback は `capture-pane -p -e -S -`。TerminalRelayManager は tmux_name → TerminalRelay のマッピングを管理し、get_or_create / remove / cleanup_all を提供する
  - 完了条件: TerminalRelay が pipe-pane で出力を読み取り、クライアントの追加/削除/配信が動作する。TerminalRelayManager のライフサイクル管理が動作する

## 3. バックエンド: WebSocket エンドポイント

- [x] Task 3: WS /ws/terminal/{session_id} エンドポイントの実装
  - 詳細: `app/terminal/ws_handler.py` に実装。session_id → DB 検索 → tmux 生存確認 → accept → relay 取得 → scrollback 送信 → クライアント登録 → メッセージループ（input/resize の分岐）→ 切断時クリーンアップ。エラー時のカスタムクローズコード（4404/4410/4500）を使用。`app/main.py` にルーター登録と lifespan での TerminalRelayManager 初期化/クリーンアップを追加する
  - 完了条件: WebSocket 接続が確立され、JSON メッセージ（input/resize）を受信処理できる。エラー時に適切なクローズコードで切断される

## 4. フロントエンド: xterm.js パッケージ導入 + useTerminal hook

- [x] Task 4: npm パッケージ追加と useTerminal hook の実装
  - 詳細: `npm install @xterm/xterm @xterm/addon-fit @xterm/addon-web-links`。`src/hooks/useTerminal.ts` に実装。Terminal インスタンス生成（テーマ: bgTerminal #1C1917）→ DOM アタッチ → FitAddon + WebLinksAddon → WebSocket 接続（/ws/terminal/{sessionId}）→ onmessage で terminal.write() → onData で input メッセージ送信 → ResizeObserver + FitAddon.fit() でリサイズ検知 → デバウンス 100ms → resize メッセージ送信。自動再接続（指数バックオフ、最大10回）。sessionId 変更時のクリーンアップ（ws.close + terminal.dispose）
  - 完了条件: useTerminal が xterm.js インスタンスを管理し、WebSocket 経由でデータ送受信できる。リサイズが正しくデバウンスされる。クリーンアップでリソースリークが発生しない

## 5. フロントエンド: TerminalPane コンポーネント

- [x] Task 5: TerminalPane コンポーネント実装と TaskView 統合
  - 詳細: `src/components/task-view/TerminalPane.tsx` を新規作成。macOS 風タイトルバー（装飾ウィンドウボタン + tmux_name + セッション状態）を維持。アクティブセッション（running/suspended/stopped）がある場合は useTerminal で xterm.js を表示、ない場合は既存の TerminalPlaceholder にフォールバック。背景色を bg-bg-terminal（#1C1917）に設定。TaskView.tsx を変更して TerminalPlaceholder の代わりに TerminalPane を使用する
  - 完了条件: タスクビュー右パネルに xterm.js ターミナルまたはプレースホルダーが表示される。セッション状態に応じた切り替えが動作する

## 6. テスト・品質

- [x] Task 6: バックエンドテスト + lint/format + 型チェック
  - 詳細: `tests/unit/terminal/test_relay.py`（TerminalRelay のクライアント管理、send_input、resize）、`tests/unit/terminal/test_relay_manager.py`（get_or_create、remove、cleanup_all）、`tests/integration/test_terminal_ws.py`（存在しない session_id → 4404、tmux 消失 → 4410）。tmux 操作は AsyncMock。`ruff check app/ tests/`、`ruff format --check app/ tests/`、`npx biome check src/`、`tsc --noEmit` が全てクリーン
  - 完了条件: pytest 全テスト通過、ruff/biome/tsc クリーン、スモークテスト項目が手動で確認可能

---

## 依存関係

```
Task 1 (tmux_gateway 拡張)
  └→ Task 2 (TerminalRelay + Manager)
       └→ Task 3 (WebSocket エンドポイント)
            └→ Task 6 (テスト・品質)

Task 4 (xterm.js + useTerminal)
  └→ Task 5 (TerminalPane + TaskView 統合)
       └→ Task 6 (テスト・品質)
```

- Task 1 → Task 2: TerminalRelay は tmux_gateway の新関数に依存
- Task 2 → Task 3: WebSocket ハンドラは TerminalRelay/Manager に依存
- Task 4 → Task 5: TerminalPane は useTerminal hook に依存
- Task 3, 5 → Task 6: テストは全実装完了後
- Task 1-3（バックエンド）と Task 4-5（フロントエンド）は並列実行可能

---

## Notes

[実装中に発生した判断・メモを随時追記]

- Phase 5 実装完了後に `docs/system-design/task-manager-architecture.md` §5.4 のディレクトリ構成を更新すること（`app/terminal/` の追加反映）
