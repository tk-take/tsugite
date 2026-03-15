# taskbase

個人タスク管理用のMarkdownベースデータストア。Claude Codeセッションからタスクの参照・更新を行う。

## フォルダ構成

```
taskbase/
├── CLAUDE.md               # 本ファイル
├── .gitignore              # タスクデータをignore
├── templates/              # 汎用テンプレート（将来用）
├── tasks/
│   ├── _template.md        # タスクファイルの雛形
│   └── archive/            # 完了・破棄タスクの格納先
├── daily/                  # 日次メモ・日報
└── projects/               # プロジェクト単位のメモ
```

## タスクファイルフォーマット

各タスクは `tasks/task-XXX.md` として保存する。形式は YAML frontmatter + Markdown body。

### Frontmatter フィールド

| フィールド | 型 | 説明 |
|---|---|---|
| `id` | string | タスクID（`task-XXX`、自動採番） |
| `title` | string | タスクタイトル |
| `priority` | enum | `high` / `medium` / `low` |
| `project` | string | 所属プロジェクト名 |
| `type` | enum | `feature` / `bugfix` / `research` / `chore` など |
| `tags` | string[] | 分類タグ |
| `created` | date | 作成日（YYYY-MM-DD） |
| `updated` | date | 更新日（YYYY-MM-DD） |
| `due` | date? | 期限（任意） |
| `completed` | date? | 完了日（任意） |
| `working_dir` | string? | Claude Code起動時のcwd（任意） |

### Body セクション

| セクション | 役割 |
|---|---|
| `## 概要` | タスクの簡潔な説明 |
| `## 目的` | なぜこのタスクが必要か（背景・動機） |
| `## 作業内容` | 具体的にやることのチェックリスト |
| `## 成果物` | 完了時に何ができているか |
| `## 備考` | 補足情報・制約・参考リンク |
| `## 作業進捗` | セッションごとの実施ログ |
