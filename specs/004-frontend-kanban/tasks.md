# Tasks: フロントエンドUI基盤

## Status: Done

## 完了条件

- [x] 全タスクが完了
- [x] requirements.md の Acceptance Criteria 全チェック
- [x] `npm run dev` でフロントエンドが起動し、バックエンドと通信できる
- [x] Biome lint/format がクリーン
- [x] TypeScript 型エラーがない

---

## 1. プロジェクトセットアップ + 基盤

- [x] Task 1: Vite設定 + Tailwind CSSカラートークン + SWR導入
  - 詳細: `npm install swr`、`vite.config.ts` にプロキシ設定追加、`src/index.css` にカラートークン定義、`src/lib/api.ts` 作成（fetch wrapper）、`src/lib/types.ts` 作成（TypeScript型定義）、`src/lib/constants.ts` 作成
  - 完了条件: `npm run dev` で起動、プロキシ経由でバックエンドに通信可能

- [x] Task 2: providers.tsx + WebSocket接続管理 + useTaskEvents hook
  - 詳細: `SWRConfig` + `WebSocketProvider` の作成、`useConnection` hook（接続状態管理 + 再接続ロジック）、`useTaskEvents` hook（WebSocket → SWR mutate）、`App.tsx` にProvider組み込み
  - 完了条件: WebSocket `/ws/events` に接続し、イベント受信時にSWRキャッシュが無効化される

## 2. サイドバー

- [x] Task 3: Sidebar + SidebarHeader + TaskItem コンポーネント
  - 詳細: `useTasks` + `useSessions` hook 作成、サイドバーレイアウト（272px固定）、セグメントコントロール（「タスク」「一覧」）、タスク項目の3セクション分類（要対応/実行中/その他）、TaskItem コンポーネント（タイトル + StatusBadge + セッション名）、選択状態のハイライト、「+」新規作成ボタン、接続状態インジケーター
  - 完了条件: バックエンドからタスクを取得して分類表示、クリックで選択状態が変わる

## 3. タスクビュー

- [x] Task 4: TaskView + TaskInfoPanel + TaskContent
  - 詳細: 左右分割レイアウト、`useTask` hook 作成、TaskInfoPanel（ヘッダー: ID + StatusBadge + PriorityDot + タイトル + タグ）、タブ切り替え（「タスク内容」「セッション履歴」）、TaskContent（MDレンダリング — 正規表現ベース）、UIパーツ（StatusBadge / PriorityDot / Tag）
  - 完了条件: タスク選択でタスク情報が表示される、MD本文がレンダリングされる

- [x] Task 5: SessionHistory + WaitingPrompt + TerminalPlaceholder + Dispatch/Finish操作
  - 詳細: `useTaskSessions` hook 作成、SessionHistory（セッション一覧 + 終了ボタン）、WaitingPrompt（suspended時のオレンジ表示）、TerminalPlaceholder（Phase 5プレースホルダー）、Dispatchボタン（`POST /tasks/{id}/dispatch`）、セッション終了ボタン（`POST /sessions/{id}/finish`）
  - 完了条件: セッション履歴が表示される、Dispatch/Finish操作が動作する、suspendedで通知表示される

## 4. 一覧ビュー

- [x] Task 6: ListView + TaskCard
  - 詳細: `in_progress` タスクのカードグリッド（`auto-fill, minmax(400px, 1fr)`）、TaskCard（PriorityDot + タイトル + ID + StatusBadge + タグ）、suspended時のオレンジ強調、カードクリックでタスクビューに遷移
  - 完了条件: in_progressタスクがグリッド表示される、クリックでタスクビューに遷移する

## 5. 新規作成ビュー

- [x] Task 7: CreateView + QuickCreate + DetailCreate
  - 詳細: `useCreateTask` hook 作成、QuickCreate（テキストエリア + 優先度 + タグ + 「セッションを起動」ボタン）、DetailCreate（タイトル + 優先度 + タグ + MD入力 + 「作成のみ」/「作成+起動」ボタン）、タブ切り替え（「AIに指示」「手動入力」）、作成後のタスクビュー自動遷移
  - 完了条件: 両モードでタスク作成できる、dispatch付き作成でセッションが起動する

## 6. 仕上げ

- [x] Task 8: Biome lint/format + TypeScript型チェック + 全体結合テスト
  - 詳細: `npx biome check --write src/`、`tsc --noEmit` 確認、バックエンド起動状態での全画面手動確認、WebSocketリアルタイム更新の動作確認
  - 完了条件: lint/format/型チェッククリーン、全画面が期待通り動作する

---

## 依存関係

```
Task 1 (セットアップ)
  └→ Task 2 (Provider + WebSocket)
       └→ Task 3 (サイドバー)
            ├→ Task 4 (タスクビュー情報)
            │    └→ Task 5 (セッション + Terminal) ─→ Task 8 (仕上げ)
            ├→ Task 6 (一覧ビュー) ──────────────→ Task 8
            └→ Task 7 (新規作成ビュー) ─────────→ Task 8
```

- Task 1 → Task 2: Provider は SWR + WebSocket 基盤に依存
- Task 2 → Task 3: サイドバーは useTasks hook + WebSocket に依存
- Task 3 → Task 4, 6, 7: 各ビューはサイドバーとの連携に依存
- Task 4 → Task 5: セッション表示はタスクビュー基盤に依存
- Task 5, 6, 7 → Task 8: 仕上げは全コンポーネント完成後

---

## Notes

- 2026-03-15: セッション終了ボタンの表示条件 — ui-design.md（§4 タスクビュー）では running/suspended のみ記載だが、本スペックでは stopped も含める（tmuxセッションがまだ生存している可能性があるため）。requirements.md / design.md ともに running/suspended/stopped で統一。
- 2026-03-15: ターミナルで exit 後にセッションステータスが finished に反映されない問題を修正。useSessions / useTaskSessions に SWR refreshInterval（5秒）を追加し、アクティブセッション存在時のみポーリングで対応。
