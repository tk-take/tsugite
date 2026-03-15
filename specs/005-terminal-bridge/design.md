# Design: Terminal Bridge（xterm.js + WebSocket）

## Architecture Decision

### tmux pipe-pane + send-keys 方式の採用理由

tmux をインフラ層（pty 永続化）として利用し、FastAPI が tmux コマンド経由で入出力を中継する方式を採用する（architecture.md §2.4 準拠）。

**比較した選択肢:**

| 方式 | メリット | デメリット |
|------|---------|-----------|
| **A. tmux pipe-pane + send-keys（採用）** | tmux がpty永続化を担保、FastAPI再起動に耐える、CLI(`tmux attach`)との同時接続可能 | tmuxコマンド呼び出しのオーバーヘッド |
| B. ptyprocess で直接pty生成 | 低レイテンシ | FastAPI再起動でセッション消失、既存のtmux運用と整合しない |
| C. tmux control mode (`-C`) | 構造化された出力 | パース複雑、pipe-paneで十分 |

**採用理由:**
- 既に dispatch で tmux セッションを作成しており、そのライフサイクルに乗る設計が自然
- FastAPI 再起動時も tmux セッション（と Claude Code）は生存し、`list-sessions` で再発見可能
- ブラウザ（xterm.js → WebSocket）と CLI（`tmux attach`）の同時アクセスが自然にサポートされる

### サーバー→クライアントの出力形式

サーバーからクライアントへのターミナル出力はバイナリフレーム（raw バイト列）で送信する。JSON ラッピングしない理由:
- ターミナル出力にはANSIエスケープシーケンスが含まれ、xterm.js はバイナリをそのまま処理可能
- JSON エンコード/デコードのオーバーヘッドを回避
- xterm.js の `write()` は `string | Uint8Array` を直接受け付ける

### クライアント→サーバーの入力形式

クライアントからサーバーへの入力はJSON テキストフレームで送信する。理由:
- 入力データ（キー入力）とリサイズイベントを同一 WebSocket で区別する必要がある
- `type` フィールドで分岐し、拡張性を確保する

---

## API Endpoints

### WS /ws/terminal/{session_id}

ターミナルの入出力を双方向に中継する WebSocket エンドポイント。`/ws/events`（Phase 3 実装済み）とは別の接続。

**接続フロー:**
1. クライアントが `WS /ws/terminal/{session_id}` に接続
2. サーバーが `session_id` を検証（DB 存在確認 → tmux セッション生存確認）
3. `tmux capture-pane` でスクロールバックを取得し、初回バイナリフレームとして送信
4. `tmux pipe-pane` を開始し、以降の出力をリアルタイム配信
5. クライアントからのメッセージを受信し、`type` に応じて処理

**クライアント→サーバー（JSON テキストフレーム）:**

入力:
```json
{"type": "input", "data": "ls -la\r"}
```

リサイズ:
```json
{"type": "resize", "cols": 120, "rows": 40}
```

**サーバー→クライアント（バイナリフレーム）:**

ターミナル出力の raw バイト列。xterm.js が直接 `write()` で処理する。

**エラーケース:**

| 状況 | 動作 |
|------|------|
| `session_id` が DB に存在しない | WebSocket close（code 4404, reason "session not found"） |
| tmux セッションが消失 | WebSocket close（code 4410, reason "tmux session lost"）、`sessions.status` → `finished` に修復 |
| pipe-pane 開始失敗 | WebSocket close（code 4500, reason "pipe-pane failed"） |

**カスタムクローズコード:**

| コード | 意味 |
|--------|------|
| 4404 | セッション未発見（DB） |
| 4410 | tmux セッション消失 |
| 4500 | サーバー内部エラー |

---

## Data Model

新規テーブルの追加なし。既存の `sessions` テーブルの `tmux_name` カラムを使用して tmux セッションを特定する。

```sql
-- 既存テーブル（変更なし）
sessions
  id          TEXT PK        -- UUID
  task_id     TEXT FK        -- tasks.id
  tmux_name   TEXT           -- "task-001-3"（tmux pipe-pane / send-keys のターゲット）
  started_at  DATETIME
  ended_at    DATETIME
  status      TEXT           -- running / suspended / stopped / finished
```

---

## Sequence Diagram

### 接続確立 → 出力ストリーム → 入力中継 → リサイズ → 切断

```
Browser (xterm.js)          FastAPI (TerminalRelay)           tmux
      │                            │                           │
      │── WS connect ─────────────>│                           │
      │<── WS accept ──────────────│                           │
      │                            │── SELECT session ────────>│ DB
      │                            │<─ session(tmux_name) ─────│
      │                            │                           │
      │                            │── has-session ───────────>│
      │                            │<─ true ───────────────────│
      │                            │                           │
      │                            │── capture-pane -p ───────>│
      │                            │<─ scrollback buffer ──────│
      │<── binary (scrollback) ────│                           │
      │                            │                           │
      │                            │── pipe-pane "cat > pipe" >│
      │                            │   (start output capture)  │
      │                            │                           │
      │                            │<── output bytes ──────────│ (via pipe)
      │<── binary (output) ────────│                           │
      │<── binary (output) ────────│                           │
      │                            │                           │
      │── {"type":"input",  ──────>│                           │
      │    "data":"ls\r"}          │── send-keys -l "ls" ─────>│
      │                            │── send-keys Enter ────────>│
      │                            │                           │
      │<── binary (ls output) ─────│<── output bytes ──────────│
      │                            │                           │
      │── {"type":"resize", ──────>│                           │
      │    "cols":120,"rows":40}   │── resize-window -x 120   >│
      │                            │   -y 40                   │
      │                            │                           │
      │── WS close ───────────────>│                           │
      │                            │── pipe-pane "" ──────────>│ (stop capture)
      │                            │   cleanup resources       │
```

### tmux セッション消失時

```
Browser (xterm.js)          FastAPI (TerminalRelay)           tmux
      │                            │                           │
      │                            │── pipe read → EOF ────────│ (tmux killed)
      │                            │                           │
      │                            │── has-session ───────────>│
      │                            │<─ false ──────────────────│
      │                            │                           │
      │                            │── UPDATE sessions         │ DB
      │                            │   status='finished'       │
      │                            │   ended_at=now()          │
      │                            │                           │
      │                            │── EventBus.publish        │
      │                            │   (session_status_changed)│
      │                            │                           │
      │<── WS close (4410) ────────│                           │
```

---

## バックエンド実装設計

### ディレクトリ構成

```
backend/app/terminal/
├── __init__.py
├── ws_handler.py          # WebSocket エンドポイント（Router 層）
└── relay.py               # TerminalRelay クラス（tmux ↔ WebSocket の中継）
```

### TerminalRelay クラス（relay.py）

セッション単位で tmux と WebSocket クライアント群の間を中継するクラス。

```python
class TerminalRelay:
    """tmux セッションと WebSocket クライアントの間を中継する。

    同一 tmux セッションに複数クライアントが接続した場合、
    出力は全クライアントに配信される。
    """

    def __init__(self, tmux_name: str) -> None:
        self.tmux_name = tmux_name
        self._clients: set[WebSocket] = set()
        self._pipe_read_task: asyncio.Task | None = None
        self._pipe_path: Path | None = None

    async def start(self) -> None:
        """pipe-pane を開始し、出力読み取りの asyncio タスクを起動する。"""
        ...

    async def stop(self) -> None:
        """pipe-pane を停止し、リソースをクリーンアップする。"""
        ...

    def add_client(self, ws: WebSocket) -> None:
        """WebSocket クライアントを追加する。"""
        ...

    def remove_client(self, ws: WebSocket) -> None:
        """WebSocket クライアントを削除する。最後のクライアントが去ったら stop()。"""
        ...

    async def send_input(self, data: str) -> None:
        """tmux send-keys でキー入力を中継する。"""
        ...

    async def resize(self, cols: int, rows: int) -> None:
        """tmux resize-window でウィンドウサイズを変更する。

        複数クライアント接続時は last-writer-wins（最後のリサイズが適用される）。
        """
        ...

    async def capture_scrollback(self) -> bytes:
        """tmux capture-pane でスクロールバックバッファを取得する。"""
        ...
```

**pipe-pane の出力キャプチャ方式:**

```python
async def start(self) -> None:
    # 1. 一時的な FIFO（名前付きパイプ）を作成
    self._pipe_path = Path(tempfile.mkdtemp()) / f"tmux-{self.tmux_name}.pipe"
    os.mkfifo(self._pipe_path)

    # 2. FIFO の読み取りを asyncio タスクとして先に起動する
    #    ※ pipe-pane より先に FIFO を open しておくことで、
    #      pipe-pane が書き込みを開始した時点で reader が待機済みとなり、
    #      race condition（writer が先に open → reader 不在で SIGPIPE）を回避する
    self._pipe_read_task = asyncio.create_task(self._read_pipe())

    # 3. tmux pipe-pane で出力を FIFO にリダイレクト
    await _run_tmux("pipe-pane", "-t", self.tmux_name, f"cat > {self._pipe_path}")

async def _read_pipe(self) -> None:
    """FIFO からの出力を読み取り、全クライアントに配信する。"""
    loop = asyncio.get_event_loop()
    fd = os.open(self._pipe_path, os.O_RDONLY | os.O_NONBLOCK)
    try:
        reader = asyncio.StreamReader()
        transport, _ = await loop.connect_read_pipe(
            lambda: asyncio.StreamReaderProtocol(reader), os.fdopen(fd, "rb", 0)
        )
        while True:
            data = await reader.read(4096)
            if not data:
                break  # EOF — tmux session may have ended
            for ws in list(self._clients):
                try:
                    await ws.send_bytes(data)
                except Exception:
                    self._clients.discard(ws)
    finally:
        transport.close()
```

**send-keys のエスケープ処理:**

`tmux send-keys` にはリテラルモード（`-l`）を使い、特殊キー解釈を避ける。ただし Enter (`\r`) などの制御文字は個別に処理する。

```python
async def send_input(self, data: str) -> None:
    """tmux send-keys -l でリテラル文字列を送信する。

    -l（リテラルモード）では \r（Enter）が送信できないため、
    \r を区切りとして分割し、リテラル部分は -l で、\r は Enter キーとして個別送信する。
    例: "hello\rworld\r" → send-keys -l "hello" → send-keys Enter → send-keys -l "world" → send-keys Enter
    """
    parts = data.split("\r")
    for i, part in enumerate(parts):
        if part:
            await _run_tmux("send-keys", "-t", self.tmux_name, "-l", part)
        # 最後の要素以外の後に Enter を送信（split の結果、\r の位置に空文字が入る）
        if i < len(parts) - 1:
            await _run_tmux("send-keys", "-t", self.tmux_name, "Enter")
```

**capture-pane によるスクロールバック復元:**

```python
async def capture_scrollback(self) -> bytes:
    """tmux capture-pane で可視領域 + スクロールバックを取得する。

    -S -1000 で最大1000行に制限する。tmux のスクロールバックバッファ全体を
    送信するとペイロードが巨大になるため。xterm.js 側の scrollback: 5000 は
    接続後のストリーミング出力を保持する設定であり、初回復元とは独立。
    """
    proc = await _run_tmux(
        "capture-pane", "-t", self.tmux_name,
        "-p",          # stdout に出力
        "-e",          # ANSIエスケープシーケンスを含める
        "-S", "-1000", # スクロールバック最大1000行
    )
    stdout = await proc.stdout.read() if proc.stdout else b""
    return stdout
```

### TerminalRelayManager

アプリケーションレベルのシングルトン。tmux_name → TerminalRelay のマッピングを管理する。

```python
class TerminalRelayManager:
    """TerminalRelay インスタンスのライフサイクルを管理する。"""

    def __init__(self) -> None:
        self._relays: dict[str, TerminalRelay] = {}

    async def get_or_create(self, tmux_name: str) -> TerminalRelay:
        """既存の relay を返すか、新規作成して start() する。"""
        if tmux_name not in self._relays:
            relay = TerminalRelay(tmux_name)
            await relay.start()
            self._relays[tmux_name] = relay
        return self._relays[tmux_name]

    async def remove(self, tmux_name: str) -> None:
        """relay を停止して削除する。"""
        relay = self._relays.pop(tmux_name, None)
        if relay:
            await relay.stop()

    async def cleanup_all(self) -> None:
        """全 relay を停止する（アプリ終了時）。"""
        for relay in self._relays.values():
            await relay.stop()
        self._relays.clear()
```

`TerminalRelayManager` は `app/main.py` の lifespan で初期化し、`app.state` に格納する。

**FastAPI 再起動時の再接続:**

FastAPI が再起動すると `TerminalRelayManager` のインメモリ状態は消失するが、tmux セッション自体は生存している。クライアントが WebSocket 再接続した時点で `get_or_create` が新しい `TerminalRelay` を作成し、`pipe-pane` を再開始するため、サーバー側での能動的な再発見処理は不要。

### WebSocket ハンドラ（ws_handler.py）

```python
@router.websocket("/ws/terminal/{session_id}")
async def terminal_websocket(
    websocket: WebSocket,
    session_id: str,
    db: aiosqlite.Connection = Depends(get_db),
) -> None:
    # 1. WebSocket accept（FastAPI では accept() 前に close() を呼ぶと例外が発生するため、先に accept する）
    await websocket.accept()

    # 2. session_id → DB からセッション取得
    session = await session_repository.get_by_id(db, session_id)
    if not session:
        await websocket.close(code=4404, reason="session not found")
        return

    tmux_name = session["tmux_name"]

    # 3. tmux セッション生存確認
    if not await tmux_gateway.has_session(tmux_name):
        # tmux 消失 → DB 修復
        await session_repository.update_status(db, session_id, "finished")
        await db.commit()
        await event_bus.publish(SessionStatusChanged(...))
        await websocket.close(code=4410, reason="tmux session lost")
        return

    # 4. relay 取得 or 作成
    manager: TerminalRelayManager = websocket.app.state.terminal_relay_manager
    relay = await manager.get_or_create(tmux_name)

    # 5. スクロールバック送信
    scrollback = await relay.capture_scrollback()
    if scrollback:
        await websocket.send_bytes(scrollback)

    # 6. クライアント登録
    relay.add_client(websocket)

    try:
        # 7. クライアントからのメッセージを処理
        while True:
            message = await websocket.receive_text()
            data = json.loads(message)
            if data["type"] == "input":
                await relay.send_input(data["data"])
            elif data["type"] == "resize":
                await relay.resize(data["cols"], data["rows"])
    except WebSocketDisconnect:
        pass
    finally:
        # 8. クリーンアップ
        relay.remove_client(websocket)
        if not relay._clients:
            await manager.remove(tmux_name)
```

### tmux_gateway.py への追加関数

既存の `tmux_gateway.py` に以下の関数を追加する:

```python
async def pipe_pane(name: str, command: str) -> None:
    """Start or stop pipe-pane for a tmux session."""
    await _run_tmux("pipe-pane", "-t", name, command)

async def pipe_pane_stop(name: str) -> None:
    """Stop pipe-pane for a tmux session."""
    await _run_tmux("pipe-pane", "-t", name, "")

async def capture_pane(name: str) -> bytes:
    """Capture pane content including scrollback (max 1000 lines) with ANSI escapes."""
    proc = await _run_tmux(
        "capture-pane", "-t", name, "-p", "-e", "-S", "-1000"
    )
    stdout = await proc.stdout.read() if proc.stdout else b""
    return stdout

async def resize_window(name: str, cols: int, rows: int) -> None:
    """Resize tmux window."""
    await _run_tmux(
        "resize-window", "-t", name, "-x", str(cols), "-y", str(rows)
    )
```

### Vite プロキシ設定

既存の `/ws` プロキシ設定で `/ws/terminal/{session_id}` もカバーされるため、`vite.config.ts` の変更は不要。

---

## フロントエンド実装設計

### ディレクトリ構成の変更

```
frontend/src/
├── components/
│   └── task-view/
│       ├── TaskView.tsx              # 変更: TerminalPlaceholder → TerminalPane
│       ├── TerminalPane.tsx          # 新規: xterm.js ターミナル
│       └── TerminalPlaceholder.tsx   # 維持: セッションなし時のフォールバック
│
└── hooks/
    └── useTerminal.ts               # 新規: xterm.js + WebSocket 管理
```

### useTerminal hook

```typescript
interface UseTerminalOptions {
  sessionId: string | null;
  containerRef: React.RefObject<HTMLDivElement | null>;
}

interface UseTerminalReturn {
  status: "connecting" | "connected" | "disconnected" | "error";
}

function useTerminal({ sessionId, containerRef }: UseTerminalOptions): UseTerminalReturn {
  // 1. Terminal インスタンス管理
  //    - sessionId 変更時に前のインスタンスを dispose して新規作成
  //    - containerRef.current に terminal.open() でアタッチ
  //
  // 2. FitAddon 管理
  //    - ResizeObserver で containerRef のサイズ変更を監視
  //    - fitAddon.fit() で cols/rows を再計算
  //    - デバウンス 100ms
  //
  // 3. WebSocket 接続管理
  //    - ws://localhost:8000/ws/terminal/{sessionId} に接続
  //      （Vite proxy 経由: /ws/terminal/{sessionId}）
  //    - onopen: status = "connected"
  //    - onmessage (binary): terminal.write(data)
  //    - onclose: 自動再接続（指数バックオフ、最大10回）
  //    - onerror: status = "error"
  //
  // 4. 入力の中継
  //    - terminal.onData(data => ws.send(JSON.stringify({type:"input", data})))
  //
  // 5. リサイズの中継
  //    - fitAddon.fit() 後に ws.send(JSON.stringify({type:"resize", cols, rows}))
  //
  // 6. クリーンアップ
  //    - useEffect の cleanup で ws.close() + terminal.dispose()
}
```

**Terminal の設定:**

```typescript
const terminal = new Terminal({
  cursorBlink: true,
  fontSize: 14,
  fontFamily: "'SF Mono', 'Menlo', 'Monaco', 'Courier New', monospace",
  theme: {
    background: "#1C1917",  // bgTerminal
    foreground: "#E7E5E4",
    cursor: "#E7E5E4",
  },
  convertEol: true,
  scrollback: 5000,
});

terminal.loadAddon(new FitAddon());
terminal.loadAddon(new WebLinksAddon());
```

**WebSocket 再接続ロジック:**

```typescript
// 指数バックオフ: 1s, 2s, 4s, 8s, ... 最大 30s
// 最大リトライ: 10 回
// 再接続成功時: retries = 0 にリセット
// 最大リトライ超過時: status = "error", terminal に赤文字でエラー表示
const delay = Math.min(1000 * 2 ** retries, 30000);
```

### TerminalPane コンポーネント

```typescript
interface TerminalPaneProps {
  session: SessionResponse | null;
}

function TerminalPane({ session }: TerminalPaneProps) {
  const containerRef = useRef<HTMLDivElement>(null);

  // session が active（running/suspended/stopped）の場合のみ useTerminal を呼ぶ
  const activeSessionId =
    session && ["running", "suspended", "stopped"].includes(session.status)
      ? session.id
      : null;

  const { status } = useTerminal({
    sessionId: activeSessionId,
    containerRef,
  });

  return (
    <div className="h-full flex flex-col">
      {/* タイトルバー */}
      <div className="flex items-center gap-2 px-4 py-3 border-b border-border bg-bg-warm">
        <span className="w-3 h-3 rounded-full bg-red-500" />
        <span className="w-3 h-3 rounded-full bg-yellow-500" />
        <span className="w-3 h-3 rounded-full bg-green-500" />
        <span className="ml-2 text-sm text-text2 font-mono">
          {session?.tmux_name ?? "セッションなし"}
        </span>
        {/* セッション状態 + 終了ボタン（既存実装を維持） */}
      </div>

      {/* ターミナル本体 or プレースホルダー */}
      {activeSessionId ? (
        <div ref={containerRef} className="flex-1 bg-bg-terminal" />
      ) : (
        <TerminalPlaceholder tmuxName={session?.tmux_name ?? null} />
      )}
    </div>
  );
}
```

### TaskView の変更

```typescript
// Before (Phase 4):
<TerminalPlaceholder tmuxName={latestSession?.tmux_name ?? null} />

// After (Phase 5):
<TerminalPane session={latestSession ?? null} />
```

`latestSession` は `useTaskSessions` から取得済み。アクティブなセッション（running / suspended / stopped）を優先して選択するロジックは TaskView 側に実装する。

---

## 追加 npm パッケージ

```bash
npm install @xterm/xterm @xterm/addon-fit @xterm/addon-web-links
```

---

## Error Handling

### バックエンド

| エラー | 処理 |
|--------|------|
| DB にセッションが存在しない | WebSocket close 4404 |
| tmux セッションが消失 | DB 修復（status → finished）→ EventBus 通知 → WebSocket close 4410 |
| pipe-pane 開始失敗（TmuxCommandFailed） | WebSocket close 4500 → ログに ERROR |
| send-keys 失敗 | ログに WARNING、WebSocket は維持（一時的なエラーの可能性） |
| resize-window 失敗 | ログに WARNING、WebSocket は維持 |
| pipe 読み取り中に EOF | tmux 消失の可能性 → has-session で確認 → 修復 or 再接続 |

### フロントエンド

| エラー | 処理 |
|--------|------|
| WebSocket 接続失敗 | 指数バックオフで自動再接続（最大 10 回） |
| 再接続上限超過 | ターミナルに赤文字で `\r\n[接続に失敗しました。ページをリロードしてください]` を表示 |
| WebSocket close 4404 | ターミナルに `[セッションが見つかりません]` を表示 |
| WebSocket close 4410 | ターミナルに `[tmuxセッションが終了しました]` を表示、SWR キャッシュ無効化 |

---

## Testing

### バックエンド

**単体テスト（`tests/unit/terminal/`）:**

- `test_relay.py`:
  - TerminalRelay のクライアント追加/削除
  - 最後のクライアント削除時の自動停止
  - send_input のエスケープ処理
  - resize のパラメータ検証

- `test_relay_manager.py`:
  - get_or_create の重複防止
  - remove 後の再作成
  - cleanup_all

**統合テスト（`tests/integration/`）:**

- `test_terminal_ws.py`:
  - 存在しない session_id → 4404 close
  - tmux 未起動時 → 4410 close
  - WebSocket メッセージの JSON パース（tmux はモック）

テスト時の tmux 操作は `tmux_gateway` をモック（`AsyncMock`）する。実際の tmux 連携はスモークテストで確認する。

### フロントエンド

自動テストは導入しない（Phase 4 と同じ方針）。Biome lint/format + TypeScript 型チェックで品質を担保し、手動スモークテストで動作確認する。

### スモークテスト項目

- [ ] タスクにセッションを dispatch → 右パネルに xterm.js ターミナルが表示される
- [ ] ターミナルにキー入力 → tmux セッションに反映される
- [ ] Claude Code の出力がリアルタイムにブラウザに表示される
- [ ] ブラウザウィンドウをリサイズ → ターミナルのレイアウトが追従する
- [ ] ページをリロード → スクロールバックが復元される
- [ ] 別タスクを選択 → 前のターミナル接続が切断され、新しいセッションに切り替わる
- [ ] セッションを終了 → ターミナルが切断されプレースホルダーに切り替わる
- [ ] 同時に `tmux attach` → ブラウザと CLI で同じセッションを操作できる

---

## Security Considerations

- WebSocket `/ws/terminal/{session_id}` は localhost からの接続のみ（Vite proxy 経由、CORSはバックエンド側で制限済み）
- `send-keys -l` のリテラルモードを使用し、tmux のキーバインド解釈によるコマンドインジェクションを防ぐ
- pipe-pane の出力パスは一時ディレクトリに作成し、アプリ終了時にクリーンアップする
