/** タスクに付与されたタグを小さなピルバッジで表示するコンポーネント */
export function Tag({ label }: { label: string }) {
  return (
    <span className="bg-bg-warm text-text2 text-xs px-2 py-0.5 rounded">
      {label}
    </span>
  );
}
