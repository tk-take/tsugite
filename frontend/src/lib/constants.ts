/** WebSocketイベント接続とリトライに関する定数 */

/** イベント配信用WebSocketのURL（Viteプロキシ経由） */
export const WS_EVENTS_URL = `ws://${window.location.host}/ws/events`;

/** WebSocket再接続の最大リトライ回数 */
export const MAX_RECONNECT_RETRIES = 10;
/** WebSocket再接続の最大遅延（ms）。指数バックオフの上限値 */
export const MAX_RECONNECT_DELAY_MS = 30_000;
/** WebSocket再接続の初回遅延（ms） */
export const INITIAL_RECONNECT_DELAY_MS = 1_000;
