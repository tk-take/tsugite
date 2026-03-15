# Requirements: Markdown File Viewer

## Overview

taskbaseに置かれたタスクファイル（MDファイル）をフロントエンド画面でObsidian風にきれいに表示するビューワー機能。現在の簡易正規表現パーサー（TaskContent.tsx）を `react-markdown` + remark/rehype プラグインに置き換え、リッチなMarkdownレンダリングを実現する。また、タスクファイル内のリンクから関連MDファイルを開けるようにする。

## Related

- 全体設計: `docs/system-design/task-manager-architecture.md`
- UI設計: `docs/ui/task-manager-ui-design.md`
- 依存Spec: `specs/004-frontend-kanban/`（フロントエンドUI基盤 — 実装済み）
- 既存MDパーサー: `frontend/src/components/task-view/TaskContent.tsx`
- タスクテンプレート: `taskbase/tasks/_template.md`
- バックエンドAPI: `backend/app/tasks/`（router.py, service.py, md_store.py）

## User Stories

- ユーザーとして、タスクファイルのMarkdownが見出し・リスト・チェックリスト・コードブロック・テーブル・引用・水平線などを含めてきれいにレンダリングされた状態で閲覧したい
- ユーザーとして、タスクファイル内の「関連ドキュメント」セクションに記載されたリンクをクリックして、関連するMDファイル（projects/やdaily/配下）をビューワーで閲覧したい
- ユーザーとして、MDファイルビューワーを閉じて元のタスク画面に戻りたい

## Functional Requirements

### Markdownリッチレンダリング

The system SHALL 既存の TaskContent コンポーネント（正規表現ベースパーサー）を `react-markdown` + remark/rehype プラグインベースのレンダリングに置き換える。

The system SHALL 以下のMarkdown要素をレンダリングする:
- 見出し（h1〜h6）
- 順序なしリスト・順序付きリスト
- チェックリスト（`- [ ]` / `- [x]`）
- コードブロック（``` 付き、言語指定対応）
- インラインコード
- テーブル
- リンク（`[label](url)` 形式）
- 引用（blockquote）
- 水平線（`---`）
- 強調（`**bold**`、`*italic*`）
- 画像（`![alt](url)`）— ローカルファイルパスは表示対象外

The system SHALL 既存のカラートークン（`index.css` のCSS変数）に合わせたスタイリングを適用する。

### タスクテンプレートへのリンクセクション追加

The system SHALL `taskbase/tasks/_template.md` に `## 関連ドキュメント` セクションを追加する。

The system SHALL 関連ドキュメントのリンクを標準Markdown形式 `[label](../projects/some-doc.md)` で記載できるようにする。

### MDファイルビューワー

WHEN タスクファイル内のMDファイルへのリンク（`.md` で終わるパス）がクリックされた場合、the system SHALL そのMDファイルの内容をビューワーで表示する。

The system SHALL ビューワーを左パネル（TaskInfoPanel）の上にオーバーレイ / スライドオーバーで表示する。右側のターミナル画面は見えたままとする。

The system SHALL ビューワーに閉じるボタンを表示し、クリックで元のTaskInfoPanelに戻れるようにする。

The system SHALL ビューワーで開いたMDファイル内のリンクからさらに別のMDファイルを開けるようにする。

### ファイル取得API

The system SHALL バックエンドに `GET /files` エンドポイントを提供する。クエリパラメータ `path` でtaskbase内のファイルパスを指定する。

**Response 200**:
```json
{
  "path": "projects/some-doc.md",
  "content": "# ドキュメント内容\n..."
}
```

IF リクエストされたパスがtaskbaseディレクトリ外を参照する場合（パストラバーサル）、the system SHALL 403エラーを返す。

IF リクエストされたファイルが存在しない場合、the system SHALL 404エラーを返す。

### ナビゲーション

The system SHALL シンプルなファイル表示→閉じる操作のみ提供する。戻る/進むナビゲーションは不要。

### セキュリティ

The system SHALL バックエンドでtaskbaseディレクトリ外へのファイルアクセスを制限する（パストラバーサル防止）。

IF パスに `..` を含むなどしてtaskbaseルート外を参照しようとした場合、the system SHALL アクセスを拒否する。

## Acceptance Criteria

- [ ] タスクファイルのMarkdownが `react-markdown` でリッチにレンダリングされる（見出し・リスト・チェックリスト・コードブロック・テーブル・引用・水平線）
- [ ] 既存のカラートークンに合ったスタイリングが適用されている
- [ ] `taskbase/tasks/_template.md` に `## 関連ドキュメント` セクションが追加されている
- [ ] タスクファイル内のMDリンクをクリックするとビューワーでそのファイルが表示される
- [ ] ビューワーは左パネルにオーバーレイ表示され、右側のターミナルは見えたまま
- [ ] ビューワーの閉じるボタンで元のTaskInfoPanelに戻れる
- [ ] ビューワーで開いたMDファイル内のリンクからさらに別MDファイルを開ける
- [ ] `GET /files?path=...` エンドポイントがtaskbase内のMDファイル内容を返す
- [ ] taskbaseディレクトリ外へのアクセスが403で拒否される
- [ ] 存在しないファイルへのアクセスが404で返される
- [ ] Biome lint/formatがクリーン
- [ ] TypeScript型エラーがない
- [ ] ruff lint/formatがクリーン
- [ ] pytest テストが通る

## Out of Scope

- 戻る/進むナビゲーション → 将来検討
- Obsidian式 `[[...]]` リンク形式 → 不要（標準Markdown形式のみ）
- MDファイルの編集機能 → 将来検討
- 画像ファイルの表示 → 将来検討
- シンタックスハイライト（コードブロックの言語別色付け） → 将来検討
- ダークモード対応 → 将来検討
