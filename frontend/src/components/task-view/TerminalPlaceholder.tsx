/** セッションが存在しない場合のターミナル領域のプレースホルダー */
export function TerminalPlaceholder() {
  return (
    <div className="flex-1 flex items-center justify-center bg-bg-warm text-text2">
      <p className="text-sm">セッションなし</p>
    </div>
  );
}
