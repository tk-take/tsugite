/**
 * Markdownコンテンツのレンダリングコンポーネント。
 * react-markdown + remark-gfm を使用し、GFM（テーブル・チェックリスト・取り消し線等）に対応する。
 * .mdリンクはonLinkClickで処理し、MdViewerでのファイル遷移を実現する。
 */
import { useMemo } from "react";
import type { Components } from "react-markdown";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { resolveRelativePath } from "../../lib/resolve-path";

interface TaskContentProps {
  body: string;
  onLinkClick?: (path: string) => void;
  /** 基準MDファイルのtaskbase相対パス（リンク解決用） */
  baseMdPath?: string;
}

export function TaskContent({
  body,
  onLinkClick,
  baseMdPath,
}: TaskContentProps) {
  const components: Components = useMemo(
    () => ({
      // 見出し
      h1: ({ children }) => (
        <h1 className="text-2xl font-bold text-text mt-4 mb-2">{children}</h1>
      ),
      h2: ({ children }) => (
        <h2 className="text-xl font-bold text-text mt-3 mb-2">{children}</h2>
      ),
      h3: ({ children }) => (
        <h3 className="text-lg font-semibold text-text mt-2 mb-1">
          {children}
        </h3>
      ),
      h4: ({ children }) => (
        <h4 className="text-base font-semibold text-text mt-2 mb-1">
          {children}
        </h4>
      ),
      h5: ({ children }) => (
        <h5 className="text-sm font-semibold text-text mt-2 mb-1">
          {children}
        </h5>
      ),
      h6: ({ children }) => (
        <h6 className="text-sm font-medium text-text2 mt-2 mb-1">{children}</h6>
      ),

      // 段落
      p: ({ children }) => <p className="my-2 text-text">{children}</p>,

      // リスト
      ul: ({ children }) => (
        <ul className="list-disc list-inside my-2 space-y-0.5 text-text">
          {children}
        </ul>
      ),
      ol: ({ children }) => (
        <ol className="list-decimal list-inside my-2 space-y-0.5 text-text">
          {children}
        </ol>
      ),
      li: ({ children, ...props }) => {
        // チェックリストの場合（className に "task-list-item" が含まれる）
        const className = (props as Record<string, unknown>).className as
          | string
          | undefined;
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
        <pre className="bg-bg-warm rounded p-3 overflow-x-auto my-2">
          {children}
        </pre>
      ),
      code: ({ children, className }) => {
        // コードブロック内のcode（classNameあり）vs インラインコード
        const isBlock = className?.startsWith("language-");
        if (isBlock) {
          return (
            <code className="text-sm font-mono text-text">{children}</code>
          );
        }
        return (
          <code className="bg-bg-warm text-sm px-1 py-0.5 rounded font-mono">
            {children}
          </code>
        );
      },

      // テーブル
      table: ({ children }) => (
        <div className="overflow-x-auto my-2">
          <table className="min-w-full border-collapse border border-border text-sm">
            {children}
          </table>
        </div>
      ),
      thead: ({ children }) => <thead className="bg-bg-warm">{children}</thead>,
      th: ({ children }) => (
        <th className="border border-border px-3 py-1.5 text-left font-medium text-text">
          {children}
        </th>
      ),
      td: ({ children }) => (
        <td className="border border-border px-3 py-1.5 text-text">
          {children}
        </td>
      ),

      // 引用
      blockquote: ({ children }) => (
        <blockquote className="border-l-4 border-border pl-4 my-2 text-text2 italic">
          {children}
        </blockquote>
      ),

      // 水平線
      hr: () => <hr className="my-4 border-border" />,

      // リンク
      a: ({ href, children }) => {
        // MDファイルへのリンク → onLinkClick で処理
        if (href?.endsWith(".md") && onLinkClick && baseMdPath) {
          return (
            <button
              type="button"
              onClick={(e) => {
                e.preventDefault();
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
          <a
            href={href}
            className="text-accent underline hover:opacity-80"
            target="_blank"
            rel="noopener noreferrer"
          >
            {children}
          </a>
        );
      },

      // 強調
      strong: ({ children }) => (
        <strong className="font-bold">{children}</strong>
      ),
      em: ({ children }) => <em className="italic">{children}</em>,
      del: ({ children }) => (
        <del className="line-through text-text-m">{children}</del>
      ),

      // 画像（ローカルツールなので最小限対応）
      img: ({ src, alt }) => (
        <span className="text-text-m text-sm">[画像: {alt || src}]</span>
      ),
    }),
    [onLinkClick, baseMdPath],
  );

  if (!body.trim()) {
    return (
      <div className="text-text-m text-sm py-4">タスク内容がありません</div>
    );
  }

  return (
    <div className="py-2">
      <ReactMarkdown remarkPlugins={[remarkGfm]} components={components}>
        {body}
      </ReactMarkdown>
    </div>
  );
}
