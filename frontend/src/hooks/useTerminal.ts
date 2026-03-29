import { FitAddon } from "@xterm/addon-fit";
import { WebLinksAddon } from "@xterm/addon-web-links";
import { Terminal } from "@xterm/xterm";
import { useEffect, useRef, useState } from "react";

/** ターミナル接続の状態 */
type TerminalStatus = "connecting" | "connected" | "disconnected" | "error";

interface UseTerminalOptions {
  /** 接続先のセッションID。nullの場合は接続しない */
  sessionId: string | null;
  /** xterm.jsをマウントするDOM要素のref */
  containerRef: React.RefObject<HTMLDivElement | null>;
}

interface UseTerminalReturn {
  status: TerminalStatus;
}

/**
 * xterm.js + WebSocket によるターミナル接続を管理するフック。
 * sessionId変更時にTerminalインスタンスを再作成し、WS /ws/terminal/{sessionId}に接続する。
 * ResizeObserverでコンテナサイズ変更を監視し、リサイズイベントをサーバーに送信する。
 */
export function useTerminal({
  sessionId,
  containerRef,
}: UseTerminalOptions): UseTerminalReturn {
  const [status, setStatus] = useState<TerminalStatus>("disconnected");
  const terminalRef = useRef<Terminal | null>(null);
  const wsRef = useRef<WebSocket | null>(null);
  const fitAddonRef = useRef<FitAddon | null>(null);
  const retriesRef = useRef(0);
  const reconnectTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const resizeTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  useEffect(() => {
    if (!sessionId || !containerRef.current) {
      setStatus("disconnected");
      return;
    }

    const container = containerRef.current;

    // Create terminal
    const terminal = new Terminal({
      cursorBlink: true,
      fontSize: 14,
      fontFamily: "'SF Mono', 'Menlo', 'Monaco', 'Courier New', monospace",
      theme: {
        background: "#faf8f3",
        foreground: "#3d3329",
        cursor: "#3d3329",
        selectionBackground: "#ddd5c8",
      },
      convertEol: true,
      scrollback: 5000,
    });

    const fitAddon = new FitAddon();
    terminal.loadAddon(fitAddon);
    terminal.loadAddon(new WebLinksAddon());

    terminal.open(container);
    fitAddon.fit();

    // macOS向けキーバインド（paste()は\nを\rに変換するため、WSに直接送信）
    function sendRaw(data: string) {
      const ws = wsRef.current;
      if (ws?.readyState === WebSocket.OPEN) {
        ws.send(JSON.stringify({ type: "input", data }));
      }
    }

    terminal.attachCustomKeyEventHandler((event: KeyboardEvent) => {
      if (event.type !== "keydown") return true;
      // Cmd+← : 行頭 (Ctrl+A)
      if (event.metaKey && event.key === "ArrowLeft") {
        sendRaw("\x01");
        return false;
      }
      // Cmd+→ : 行末 (Ctrl+E)
      if (event.metaKey && event.key === "ArrowRight") {
        sendRaw("\x05");
        return false;
      }
      // Shift+Enter : 改行（ブラケットペーストで\nを送信）
      if (event.shiftKey && event.key === "Enter") {
        sendRaw("\x1b[200~\n\x1b[201~");
        return false;
      }
      return true;
    });

    terminalRef.current = terminal;
    fitAddonRef.current = fitAddon;

    // WebSocket接続管理。disposedフラグでクリーンアップ後の非同期コールバックを無視する
    let disposed = false;

    function connect() {
      if (disposed) return;

      const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
      const ws = new WebSocket(
        `${protocol}//${window.location.host}/ws/terminal/${sessionId}`,
      );
      ws.binaryType = "arraybuffer";
      wsRef.current = ws;
      setStatus("connecting");

      ws.onopen = () => {
        if (disposed) {
          ws.close();
          return;
        }
        retriesRef.current = 0;
        setStatus("connected");
      };

      ws.onmessage = (event) => {
        if (disposed) return;
        if (event.data instanceof ArrayBuffer) {
          terminal.write(new Uint8Array(event.data));
        }
      };

      ws.onclose = (event) => {
        if (disposed) return;

        // バックエンド固有のクローズコード（4404: セッション未発見, 4410: tmux消失）
        if (event.code === 4404) {
          terminal.write("\r\n\x1b[31m[セッションが見つかりません]\x1b[0m\r\n");
          setStatus("error");
          return;
        }
        if (event.code === 4410) {
          terminal.write(
            "\r\n\x1b[31m[tmuxセッションが終了しました]\x1b[0m\r\n",
          );
          setStatus("error");
          return;
        }

        setStatus("disconnected");

        // Auto-reconnect with exponential backoff
        if (retriesRef.current < 10) {
          const delay = Math.min(1000 * 2 ** retriesRef.current, 30000);
          retriesRef.current += 1;
          reconnectTimerRef.current = setTimeout(connect, delay);
        } else {
          terminal.write(
            "\r\n\x1b[31m[接続に失敗しました。ページをリロードしてください]\x1b[0m\r\n",
          );
          setStatus("error");
        }
      };

      ws.onerror = () => {
        // onclose will fire after onerror, handling reconnection there
      };
    }

    connect();

    // キー入力をJSON形式でWebSocketに中継
    const onDataDisposable = terminal.onData((data) => {
      const ws = wsRef.current;
      if (ws?.readyState === WebSocket.OPEN) {
        ws.send(JSON.stringify({ type: "input", data }));
      }
    });

    // コンテナリサイズ時にfitAddon.fit()でcols/rowsを再計算し、サーバーに通知（100msデバウンス）
    function sendResize() {
      const ws = wsRef.current;
      if (ws?.readyState === WebSocket.OPEN && fitAddonRef.current) {
        fitAddonRef.current.fit();
        const dims = fitAddonRef.current.proposeDimensions();
        if (dims) {
          ws.send(
            JSON.stringify({
              type: "resize",
              cols: dims.cols,
              rows: dims.rows,
            }),
          );
        }
      }
    }

    const resizeObserver = new ResizeObserver(() => {
      if (resizeTimerRef.current) {
        clearTimeout(resizeTimerRef.current);
      }
      resizeTimerRef.current = setTimeout(() => {
        if (!disposed) {
          sendResize();
        }
      }, 100);
    });

    resizeObserver.observe(container);

    // Cleanup
    return () => {
      disposed = true;
      if (reconnectTimerRef.current) {
        clearTimeout(reconnectTimerRef.current);
      }
      if (resizeTimerRef.current) {
        clearTimeout(resizeTimerRef.current);
      }
      resizeObserver.disconnect();
      onDataDisposable.dispose();
      wsRef.current?.close();
      wsRef.current = null;
      terminal.dispose();
      terminalRef.current = null;
      fitAddonRef.current = null;
    };
  }, [sessionId, containerRef]);

  return { status };
}
