import { type ReactNode, useMemo } from "react";

function parseMarkdown(text: string): ReactNode[] {
  const lines = text.split("\n");
  const elements: ReactNode[] = [];
  let i = 0;
  let key = 0;

  while (i < lines.length) {
    const line = lines[i];

    // Empty line — skip
    if (line.trim() === "") {
      i++;
      continue;
    }

    // Code block
    if (line.startsWith("```")) {
      const codeLines: string[] = [];
      i++;
      while (i < lines.length && !lines[i].startsWith("```")) {
        codeLines.push(lines[i]);
        i++;
      }
      i++; // skip closing ```
      elements.push(
        <pre
          key={key++}
          className="bg-bg-warm rounded p-3 overflow-x-auto my-2"
        >
          <code className="text-sm font-mono text-text">
            {codeLines.join("\n")}
          </code>
        </pre>,
      );
      continue;
    }

    // Headings
    const headingMatch = line.match(/^(#{1,3})\s+(.+)$/);
    if (headingMatch) {
      const level = headingMatch[1].length;
      const content = formatInline(headingMatch[2]);
      if (level === 1) {
        elements.push(
          <h1 key={key++} className="text-2xl font-bold text-text mt-4 mb-2">
            {content}
          </h1>,
        );
      } else if (level === 2) {
        elements.push(
          <h2 key={key++} className="text-xl font-bold text-text mt-3 mb-2">
            {content}
          </h2>,
        );
      } else {
        elements.push(
          <h3 key={key++} className="text-lg font-semibold text-text mt-2 mb-1">
            {content}
          </h3>,
        );
      }
      i++;
      continue;
    }

    // List items
    if (/^[-*]\s+/.test(line)) {
      const items: ReactNode[] = [];
      while (i < lines.length && /^[-*]\s+/.test(lines[i])) {
        const itemText = lines[i].replace(/^[-*]\s+/, "");
        items.push(<li key={key++}>{formatInline(itemText)}</li>);
        i++;
      }
      elements.push(
        <ul
          key={key++}
          className="list-disc list-inside my-2 space-y-0.5 text-text"
        >
          {items}
        </ul>,
      );
      continue;
    }

    // Paragraph — collect consecutive non-special lines
    const paraLines: string[] = [];
    while (
      i < lines.length &&
      lines[i].trim() !== "" &&
      !lines[i].startsWith("```") &&
      !lines[i].match(/^#{1,3}\s+/) &&
      !/^[-*]\s+/.test(lines[i])
    ) {
      paraLines.push(lines[i]);
      i++;
    }
    if (paraLines.length > 0) {
      elements.push(
        <p key={key++} className="my-2 text-text">
          {formatInline(paraLines.join(" "))}
        </p>,
      );
    }
  }

  return elements;
}

function formatInline(text: string): ReactNode[] {
  const parts: ReactNode[] = [];
  const regex = /(\*\*(.+?)\*\*|`([^`]+)`)/g;
  let lastIndex = 0;
  let key = 0;
  let match: RegExpExecArray | null = regex.exec(text);

  while (match !== null) {
    if (match.index > lastIndex) {
      parts.push(text.slice(lastIndex, match.index));
    }
    if (match[2]) {
      parts.push(<strong key={key++}>{match[2]}</strong>);
    } else if (match[3]) {
      parts.push(
        <code
          key={key++}
          className="bg-bg-warm text-sm px-1 py-0.5 rounded font-mono"
        >
          {match[3]}
        </code>,
      );
    }
    lastIndex = regex.lastIndex;
    match = regex.exec(text);
  }

  if (lastIndex < text.length) {
    parts.push(text.slice(lastIndex));
  }

  return parts;
}

export function TaskContent({ body }: { body: string }) {
  const elements = useMemo(() => parseMarkdown(body), [body]);

  if (!body.trim()) {
    return (
      <div className="text-text-m text-sm py-4">タスク内容がありません</div>
    );
  }

  return <div className="py-2">{elements}</div>;
}
