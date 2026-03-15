# Design: Markdown File Viewer

## Architecture Decision

### Markdownレンダリング方針

既存の TaskContent.tsx の正規表現ベースパーサーを `react-markdown` + remark/rehype プラグインに置き換える。

**理由**:
- 現在のパーサーは見出し・リスト・段落・コードブロック・インラインコード・強調のみ対応
- チェックリスト・テーブル・引用・水平線・画像など未対応要素が多い
- `react-markdown` は React エレメントとして出力するため `dangerouslySetInnerHTML` 不使用（セキュリティ面も維持）

**採用プラグイン**:
- `react-markdown`: Markdownパース + Reactレンダリング
- `remark-gfm`: GitHub Flavored Markdown（テーブル、チェックリスト、取り消し線）

### ビューワー表示方針

左パネル（TaskInfoPanel、`w-[38%] min-w-[320px] max-w-[480px]`）の上にオーバーレイで表示する。右側のターミナルペインは影響を受けない。

TaskView コンポーネントの左パネル領域内で、TaskInfoPanel と MdViewer を切り替える方式とする（条件レンダリング）。

### リンク解決方針

タスクMDファイル内のリンクは taskbase ルートからの相対パスで記述する。

例: タスクファイル `tasks/task-001.md` に `[設計書](../projects/design.md)` と記載した場合:
1. リンクのhrefは `../projects/design.md`
2. タスクファイルの親ディレクトリ `tasks/` を基準に解決 → `projects/design.md`
3. `GET /files?path=projects/design.md` でファイル取得

リンク解決はフロントエンドで行う。バックエンドのタスクAPIレスポンスに含まれる `md_relative_path`（taskbaseルートからの相対パス）を基準ディレクトリとして使用する。

---

## API Endpoints

### GET /files

taskbase内のファイルを取得する。

**Query Parameters**:
| パラメータ | 型 | 必須 | 説明 |
|-----------|------|------|------|
| `path` | string | Yes | taskbaseルートからの相対パス |

**Response 200**
```json
{
  "path": "projects/design.md",
  "content": "# 設計書\n\n## 概要\n..."
}
```

**Error Cases**
| Status | Code | 条件 |
|--------|------|------|
| 400 | INVALID_PATH | `path` パラメータが未指定 |
| 403 | ACCESS_DENIED | パストラバーサル検出（taskbase外へのアクセス） |
| 404 | FILE_NOT_FOUND | ファイルが存在しない |

**セキュリティ**:
- パスを `resolve()` してtaskbaseディレクトリの配下であることを検証
- `..` を含むパスでも `resolve()` 後にtaskbase配下であれば許可（正規化後の判定）

---

## バックエンド実装

### ディレクトリ構成の変更

```
app/
├── files/
│   ├── router.py         # GET /files エンドポイント
│   ├── service.py         # ファイル読み取り + パス検証
│   └── schemas.py         # FileResponse スキーマ
```

### files/schemas.py

```python
from pydantic import BaseModel

class FileResponse(BaseModel):
    path: str
    content: str
```

### files/service.py

```python
from pathlib import Path
from fastapi import HTTPException

class FileService:
    def __init__(self, taskbase_dir: Path) -> None:
        self.taskbase_dir = taskbase_dir.resolve()

    def read_file(self, path: str) -> dict[str, str]:
        if not path:
            raise HTTPException(status_code=400, detail="path parameter is required")

        resolved = (self.taskbase_dir / path).resolve()

        # パストラバーサル防止（is_relative_to で正確に判定、startswith のプレフィックス誤判定を回避）
        if not resolved.is_relative_to(self.taskbase_dir):
            raise HTTPException(status_code=403, detail="Access denied")

        if not resolved.exists() or not resolved.is_file():
            raise HTTPException(status_code=404, detail="File not found")

        content = resolved.read_text(encoding="utf-8")
        return {"path": path, "content": content}
```

### files/router.py

```python
from fastapi import APIRouter, Depends, Query
from app.files.service import FileService
from app.files.schemas import FileResponse

router = APIRouter(prefix="/files", tags=["files"])

@router.get("/", response_model=FileResponse)
async def get_file(
    path: str = Query(..., description="taskbase内の相対パス"),
    service: FileService = Depends(get_file_service),
) -> FileResponse:
    result = service.read_file(path)
    return FileResponse(**result)
```

### 依存性注入

`app/dependencies.py` に `get_file_service` を追加:

```python
from app.files.service import FileService

def get_file_service() -> FileService:
    return FileService(taskbase_dir=TASKBASE_DIR)
```

### config.py の変更

`TASKBASE_DIR`（taskbaseルートディレクトリ）を独立した環境変数として追加:

```python
TASKS_DIR = Path(os.environ.get("TSUGITE_TASKS_DIR", "~/tasks")).expanduser()
TASKBASE_DIR = Path(os.environ.get("TSUGITE_TASKBASE_DIR", "~/taskbase")).expanduser()
```

**設計判断**: `TASKS_DIR.parent` で算出する方式は採用しない。`TSUGITE_TASKS_DIR` のデフォルト `~/tasks` の場合、親がホームディレクトリ全体になりセキュリティリスクとなるため。`TSUGITE_TASKBASE_DIR` 環境変数で明示的に指定する。

### main.py の変更

`app/files/router.py` をルーター登録に追加:

```python
from app.files.router import router as files_router
app.include_router(files_router)
```

### Vite プロキシ追加

`vite.config.ts` に `/files` プロキシを追加:

```typescript
"/files": {
  target: "http://localhost:8000",
},
```

---

## フロントエンド実装

### ディレクトリ構成の変更

```
frontend/src/
├── components/
│   ├── task-view/
│   │   ├── TaskView.tsx        # 変更: MdViewer 表示ロジック追加
│   │   ├── TaskInfoPanel.tsx   # 変更: リンククリックハンドラ追加
│   │   ├── TaskContent.tsx     # 変更: react-markdown ベースに書き換え
│   │   └── MdViewer.tsx        # 新規: MDファイルビューワー
│   └── ...
├── hooks/
│   └── useFile.ts              # 新規: GET /files フェッチ
├── lib/
│   ├── types.ts                # 変更: FileResponse 型追加
│   └── resolve-path.ts         # 新規: リンクパス解決ユーティリティ
└── ...
```

### 追加 npm パッケージ

```bash
npm install react-markdown remark-gfm
```

### lib/types.ts への追加

```typescript
export interface FileResponse {
  path: string;
  content: string;
}
```

### lib/resolve-path.ts

タスクファイルのパスを基準に、リンクの相対パスをtaskbaseルートからの絶対パスに解決する。

```typescript
/**
 * タスクMDファイルからの相対リンクを taskbase ルートからの相対パスに解決する。
 *
 * @param linkHref - リンクの href（例: "../projects/design.md"）
 * @param baseMdPath - 基準となるMDファイルのtaskbase相対パス（例: "tasks/task-001.md"）
 * @returns taskbaseルートからの相対パス（例: "projects/design.md"）、または null（解決不能）
 */
export function resolveRelativePath(linkHref: string, baseMdPath: string): string | null {
  // 外部URL（http:// 等）はリンク解決しない
  if (/^https?:\/\//.test(linkHref)) return null;

  // 基準ファイルの親ディレクトリを取得
  const baseDir = baseMdPath.substring(0, baseMdPath.lastIndexOf("/") + 1);

  // パスを結合して正規化
  const combined = baseDir + linkHref;
  const parts = combined.split("/");
  const resolved: string[] = [];

  for (const part of parts) {
    if (part === "" || part === ".") continue;
    if (part === "..") {
      if (resolved.length === 0) return null; // taskbase外への参照
      resolved.pop();
    } else {
      resolved.push(part);
    }
  }

  return resolved.join("/");
}
```

### hooks/useFile.ts

```typescript
import useSWR from "swr";
import type { FileResponse } from "../lib/types";

export function useFile(path: string | null) {
  return useSWR<FileResponse>(
    path ? `/files?path=${encodeURIComponent(path)}` : null,
  );
}
```

### TaskContent.tsx — react-markdown への書き換え

既存の正規表現パーサーを完全に置き換える。

```tsx
import { useMemo } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import type { Components } from "react-markdown";

interface TaskContentProps {
  body: string;
  onLinkClick?: (path: string) => void;
  /** 基準MDファイルのtaskbase相対パス（リンク解決用） */
  baseMdPath?: string;
}

export function TaskContent({ body, onLinkClick, baseMdPath }: TaskContentProps) {
  if (!body.trim()) {
    return (
      <div className="text-text-m text-sm py-4">タスク内容がありません</div>
    );
  }

  const components: Components = useMemo(() => ({
    // 見出し
    h1: ({ children }) => <h1 className="text-2xl font-bold text-text mt-4 mb-2">{children}</h1>,
    h2: ({ children }) => <h2 className="text-xl font-bold text-text mt-3 mb-2">{children}</h2>,
    h3: ({ children }) => <h3 className="text-lg font-semibold text-text mt-2 mb-1">{children}</h3>,
    h4: ({ children }) => <h4 className="text-base font-semibold text-text mt-2 mb-1">{children}</h4>,
    h5: ({ children }) => <h5 className="text-sm font-semibold text-text mt-2 mb-1">{children}</h5>,
    h6: ({ children }) => <h6 className="text-sm font-medium text-text2 mt-2 mb-1">{children}</h6>,

    // 段落
    p: ({ children }) => <p className="my-2 text-text">{children}</p>,

    // リスト
    ul: ({ children }) => <ul className="list-disc list-inside my-2 space-y-0.5 text-text">{children}</ul>,
    ol: ({ children }) => <ol className="list-decimal list-inside my-2 space-y-0.5 text-text">{children}</ol>,
    li: ({ children, ...props }) => {
      // チェックリストの場合（className に "task-list-item" が含まれる）
      const className = (props as Record<string, unknown>).className as string | undefined;
      if (className?.includes("task-list-item")) {
        return <li className="list-none">{children}</li>;
      }
      return <li>{children}</li>;
    },

    // チェックボックス（remark-gfm）
    input: ({ checked, type }) => {
      if (type === "checkbox") {
        return (
          <input
            type="checkbox"
            checked={checked}
            readOnly
            className="mr-1.5 accent-accent"
          />
        );
      }
      return <input type={type} />;
    },

    // コードブロック
    pre: ({ children }) => (
      <pre className="bg-bg-warm rounded p-3 overflow-x-auto my-2">{children}</pre>
    ),
    code: ({ children, className }) => {
      // コードブロック内のcode（classNameあり）vs インラインコード
      const isBlock = className?.startsWith("language-");
      if (isBlock) {
        return <code className="text-sm font-mono text-text">{children}</code>;
      }
      return (
        <code className="bg-bg-warm text-sm px-1 py-0.5 rounded font-mono">{children}</code>
      );
    },

    // テーブル
    table: ({ children }) => (
      <div className="overflow-x-auto my-2">
        <table className="min-w-full border-collapse border border-border text-sm">{children}</table>
      </div>
    ),
    thead: ({ children }) => <thead className="bg-bg-warm">{children}</thead>,
    th: ({ children }) => <th className="border border-border px-3 py-1.5 text-left font-medium text-text">{children}</th>,
    td: ({ children }) => <td className="border border-border px-3 py-1.5 text-text">{children}</td>,

    // 引用
    blockquote: ({ children }) => (
      <blockquote className="border-l-4 border-border pl-4 my-2 text-text2 italic">{children}</blockquote>
    ),

    // 水平線
    hr: () => <hr className="my-4 border-border" />,

    // リンク
    a: ({ href, children }) => {
      // MDファイルへのリンク → onLinkClick で処理
      if (href && href.endsWith(".md") && onLinkClick && baseMdPath) {
        return (
          <button
            type="button"
            onClick={(e) => {
              e.preventDefault();
              // resolveRelativePath はコンポーネント外から import
              const resolvedPath = resolveRelativePath(href, baseMdPath);
              if (resolvedPath) onLinkClick(resolvedPath);
            }}
            className="text-accent underline hover:opacity-80 cursor-pointer"
          >
            {children}
          </button>
        );
      }
      // 外部リンク
      return (
        <a href={href} className="text-accent underline hover:opacity-80" target="_blank" rel="noopener noreferrer">
          {children}
        </a>
      );
    },

    // 強調
    strong: ({ children }) => <strong className="font-bold">{children}</strong>,
    em: ({ children }) => <em className="italic">{children}</em>,
    del: ({ children }) => <del className="line-through text-text-m">{children}</del>,

    // 画像（ローカルツールなので最小限対応）
    img: ({ src, alt }) => (
      <span className="text-text-m text-sm">[画像: {alt || src}]</span>
    ),
  }), [onLinkClick, baseMdPath]);

  return (
    <div className="py-2">
      <ReactMarkdown remarkPlugins={[remarkGfm]} components={components}>
        {body}
      </ReactMarkdown>
    </div>
  );
}
```

`resolveRelativePath` は `lib/resolve-path.ts` から import する。

### MdViewer.tsx — MDファイルビューワー

```tsx
import { useFile } from "../../hooks/useFile";
import { TaskContent } from "./TaskContent";

interface MdViewerProps {
  /** taskbaseルートからの相対パス */
  filePath: string;
  onClose: () => void;
  onLinkClick: (path: string) => void;
}

export function MdViewer({ filePath, onClose, onLinkClick }: MdViewerProps) {
  const { data, error, isLoading } = useFile(filePath);

  return (
    <div className="h-full flex flex-col overflow-hidden bg-bg-card">
      {/* ヘッダー */}
      <div className="flex items-center justify-between p-4 border-b border-border">
        <div className="flex items-center gap-2 min-w-0">
          <span className="font-mono text-sm text-text2 truncate">{filePath}</span>
        </div>
        <button
          type="button"
          onClick={onClose}
          className="text-text2 hover:text-text text-lg px-2"
          title="閉じる"
        >
          ×
        </button>
      </div>

      {/* コンテンツ */}
      <div className="flex-1 overflow-y-auto p-4">
        {isLoading && (
          <div className="text-text2 text-sm">読み込み中...</div>
        )}
        {error && (
          <div className="text-waiting text-sm">
            {error.status === 403
              ? "アクセスが許可されていないファイルです"
              : error.status === 404
                ? "ファイルが見つかりません"
                : "ファイルを読み込めませんでした"}
          </div>
        )}
        {data && (
          <TaskContent
            body={data.content}
            onLinkClick={onLinkClick}
            baseMdPath={filePath}
          />
        )}
      </div>
    </div>
  );
}
```

### TaskView.tsx の変更

左パネルの表示を TaskInfoPanel と MdViewer で切り替える。

```tsx
import { useState } from "react";
import { useTaskSessions } from "../../hooks/useTaskSessions";
import type { SessionResponse } from "../../lib/types";
import { TaskInfoPanel } from "./TaskInfoPanel";
import { MdViewer } from "./MdViewer";
import { TerminalPane } from "./TerminalPane";

const ACTIVE_STATUSES = new Set(["running", "suspended", "stopped"]);

function selectSession(
  sessions: SessionResponse[] | undefined,
): SessionResponse | undefined {
  if (!sessions?.length) return undefined;
  const sorted = sessions
    .slice()
    .sort((a, b) => (a.started_at > b.started_at ? -1 : 1));
  return sorted.find((s) => ACTIVE_STATUSES.has(s.status)) ?? sorted[0];
}

export function TaskView({ taskId }: { taskId: string }) {
  const { data: sessions } = useTaskSessions(taskId);
  const selectedSession = selectSession(sessions);

  // MDビューワーの状態
  const [viewingFile, setViewingFile] = useState<string | null>(null);

  function handleMdLinkClick(path: string) {
    setViewingFile(path);
  }

  function handleCloseViewer() {
    setViewingFile(null);
  }

  return (
    <div className="flex h-full">
      {/* Left: TaskInfoPanel or MdViewer */}
      <div className="w-[38%] min-w-[320px] max-w-[480px] border-r border-border bg-bg-card">
        {viewingFile ? (
          <MdViewer
            filePath={viewingFile}
            onClose={handleCloseViewer}
            onLinkClick={handleMdLinkClick}
          />
        ) : (
          <TaskInfoPanel taskId={taskId} onMdLinkClick={handleMdLinkClick} />
        )}
      </div>

      {/* Right: TerminalPane */}
      <div className="flex-1">
        <TerminalPane session={selectedSession ?? null} />
      </div>
    </div>
  );
}
```

### バックエンドAPIの拡張: `md_relative_path` フィールド追加

フロントエンドで `md_path`（絶対パス）からtaskbase相対パスを文字列操作で算出するのは脆弱なため、バックエンドのタスクAPIレスポンスに `md_relative_path` フィールドを追加する。

**TaskSummary / TaskDetail のレスポンスに追加**:
```json
{
  "id": "task-001",
  "md_path": "~/taskbase/tasks/task-001.md",
  "md_relative_path": "tasks/task-001.md",
  ...
}
```

**バックエンド算出ロジック**（service.py）:
```python
# md_path の絶対パスから TASKBASE_DIR を基準にした相対パスを算出
md_abs = Path(md_path).expanduser().resolve()
try:
    md_relative_path = str(md_abs.relative_to(TASKBASE_DIR.resolve()))
except ValueError:
    md_relative_path = None  # taskbase外のファイル（レガシーデータ等）
```

**schemas.py の変更**:
```python
class TaskSummary(BaseModel):
    # ... 既存フィールド ...
    md_relative_path: str | None = None  # taskbaseルートからの相対パス
```

**フロントエンド types.ts の変更**:
```typescript
export interface TaskSummary {
  // ... 既存フィールド ...
  md_relative_path: string | null;
}
```

### TaskInfoPanel.tsx の変更

`onMdLinkClick` プロパティを追加し、TaskContent に伝播する。`baseMdPath` はバックエンドから受け取った `md_relative_path` をそのまま使用する。

```tsx
// Props に追加
interface TaskInfoPanelProps {
  taskId: string;
  onMdLinkClick?: (path: string) => void;
}

export function TaskInfoPanel({ taskId, onMdLinkClick }: TaskInfoPanelProps) {
  // ... 既存コード ...

  return (
    // ... 既存JSX ...
    // TaskContent の呼び出しを変更:
    <TaskContent
      body={task.body}
      onLinkClick={onMdLinkClick}
      baseMdPath={task.md_relative_path ?? undefined}
    />
  );
}
```

### taskbase/tasks/_template.md の変更

`## 関連ドキュメント` セクションを追加:

```markdown
## 備考

補足情報・制約・参考リンクなど。

## 関連ドキュメント

- [関連ドキュメント名](../projects/doc-name.md)

## 作業進捗
```

`## 備考` の後、`## 作業進捗` の前に配置する。

---

## Sequence Diagram

### MDリンクからファイル表示

```
User                 TaskContent          TaskView            MdViewer          Backend
 │                      │                   │                   │                 │
 │ click MD link        │                   │                   │                 │
 │─────────────────────>│                   │                   │                 │
 │                      │ onLinkClick(path) │                   │                 │
 │                      │──────────────────>│                   │                 │
 │                      │                   │ setViewingFile    │                 │
 │                      │                   │──────────────────>│                 │
 │                      │                   │                   │ GET /files?path │
 │                      │                   │                   │────────────────>│
 │                      │                   │                   │   FileResponse  │
 │                      │                   │                   │<────────────────│
 │                      │                   │                   │ render markdown │
 │                      │                   │                   │                 │
 │ click close          │                   │                   │                 │
 │─────────────────────────────────────────────────────────────>│                 │
 │                      │                   │ setViewingFile(null)               │
 │                      │                   │<──────────────────│                 │
 │                      │                   │ render TaskInfoPanel               │
```

---

## Error Handling

### バックエンドエラー

- `400 INVALID_PATH`: `path` パラメータ未指定 → フロントエンドでは発生しない（リンクから遷移するため）
- `403 ACCESS_DENIED`: パストラバーサル検出 → MdViewer で「アクセスが許可されていないファイルです」表示
- `404 FILE_NOT_FOUND`: ファイル不在 → MdViewer で「ファイルが見つかりません」表示

### フロントエンドエラー

- リンク解決失敗（`resolveRelativePath` が `null` を返す）→ リンククリックを無視
- SWR フェッチエラー → MdViewer でエラーメッセージ表示

---

## Security Considerations

- **パストラバーサル防止**: `Path.resolve()` で正規化した後、`Path.is_relative_to()` でtaskbaseディレクトリ配下であることを検証（`str.startswith()` はプレフィックス一致で誤判定するため不採用）
- **ファイル読み取り範囲**: taskbaseディレクトリ内のファイルのみアクセス可能
- **Markdownレンダリング**: `react-markdown` はReactエレメントとして出力するため `dangerouslySetInnerHTML` 不使用
- ローカルツールのため認証は不要
