/**
 * REST APIクライアント。
 * Viteプロキシ経由でバックエンド（localhost:8000）にアクセスするため、BASE_URLは空文字。
 */

const BASE_URL = "";

/** APIエラーレスポンスをラップする例外クラス */
export class ApiError extends Error {
  status: number;
  body: { error: string; message: string };

  constructor(status: number, body: { error: string; message: string }) {
    super(body.message);
    this.status = status;
    this.body = body;
  }
}

async function get<T>(path: string): Promise<T> {
  const res = await fetch(`${BASE_URL}${path}`);
  if (!res.ok) throw new ApiError(res.status, await res.json());
  return res.json();
}

async function post<T>(path: string, body?: unknown): Promise<T> {
  const res = await fetch(`${BASE_URL}${path}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: body ? JSON.stringify(body) : undefined,
  });
  if (!res.ok) throw new ApiError(res.status, await res.json());
  return res.json();
}

async function patch<T>(path: string, body: unknown): Promise<T> {
  const res = await fetch(`${BASE_URL}${path}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!res.ok) throw new ApiError(res.status, await res.json());
  return res.json();
}

export const api = { get, post, patch };

/** SWRのデフォルトfetcherとして使用するGETラッパー */
export const fetcher = <T>(url: string): Promise<T> => api.get<T>(url);
