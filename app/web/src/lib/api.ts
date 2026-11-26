// One place for HTTP: base URL, auth token, BYOK headers, JSON errors, SSE streams.
import { useEffect, useState } from "react";
import { useKeys } from "../store/keys";
import { useSettings } from "../store/settings";
import { readSSE, type SSEMessage } from "./sse";

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

/** Turn whatever was typed in Settings into a usable origin, or "" (= this site) if it isn't a valid http(s) URL. */
export function normalizeServerUrl(raw: string): string {
  let v = (raw || "").trim().replace(/[\s/.]+$/, ""); // stray trailing slash / dot / space ("http://127.0.0.1:8787.")
  if (!v) return "";
  if (!/^https?:\/\//i.test(v)) v = `http://${v}`;
  try {
    const u = new URL(v);
    return u.origin;
  } catch {
    return "";
  }
}

export function url(path: string): string {
  return normalizeServerUrl(useSettings.getState().serverUrl) + path;
}

export function headers(provider?: string, extra: Record<string, string> = {}): Record<string, string> {
  const { apiToken, provider: selected } = useSettings.getState();
  const p = provider ?? selected;
  // Names the dashboard; the server takes it as your own word only with your token and a same-origin browser fetch.
  const h: Record<string, string> = { "X-KBOS-Client": "dashboard", ...extra };
  if (apiToken) h["Authorization"] = `Bearer ${apiToken}`;
  if (p) h["X-Provider"] = p;
  const key = p ? useKeys.getState().keys[p] : undefined;
  if (key) h["X-Provider-Key"] = key;
  return h;
}

async function errorText(res: Response): Promise<string> {
  try {
    const j = await res.json();
    if (typeof j.detail === "string") return j.detail;
    if (Array.isArray(j.detail)) return j.detail.map((d: any) => `${d.loc?.slice(-1)[0]}: ${d.msg}`).join("; ");
    return j.error || JSON.stringify(j);
  } catch {
    return res.statusText;
  }
}

export async function api<T = any>(path: string, opts: { method?: string; body?: any; provider?: string; form?: FormData } = {}): Promise<T> {
  const init: RequestInit = { method: opts.method || (opts.body || opts.form ? "POST" : "GET"), headers: headers(opts.provider) };
  if (opts.form) init.body = opts.form;
  else if (opts.body !== undefined) {
    init.body = JSON.stringify(opts.body);
    (init.headers as Record<string, string>)["Content-Type"] = "application/json";
  }
  const res = await fetch(url(path), init);
  if (!res.ok) throw new ApiError(res.status, await errorText(res));
  const type = res.headers.get("content-type") || "";
  return (type.includes("json") ? res.json() : res.text()) as Promise<T>;
}

export async function* stream(path: string, body: any, opts: { provider?: string; signal?: AbortSignal; method?: string; lastEventId?: string } = {}): AsyncGenerator<SSEMessage> {
  const h = headers(opts.provider, { Accept: "text/event-stream" });
  if (body !== undefined) h["Content-Type"] = "application/json";
  if (opts.lastEventId) h["Last-Event-ID"] = opts.lastEventId;
  const res = await fetch(url(path), {
    method: opts.method || (body !== undefined ? "POST" : "GET"),
    headers: h,
    body: body !== undefined ? JSON.stringify(body) : undefined,
    signal: opts.signal,
  });
  if (!res.ok) throw new ApiError(res.status, await errorText(res));
  yield* readSSE(res, opts.signal);
}

/** URL for things the browser loads by itself (iframes, downloads). The API token never goes in a URL (it would land
 *  in logs and history): the server signs a link for that one path, valid once for 10 minutes. */
export async function signedUrl(path: string): Promise<string> {
  const r = await api<{ url: string }>("/api/link", { body: { path } });
  return url(r.url);
}

/** React hook form of signedUrl: undefined until the link is ready (or when path is undefined). */
export function useSignedUrl(path: string | undefined): string | undefined {
  const [u, setU] = useState<string | undefined>(undefined);
  useEffect(() => {
    let live = true;
    setU(undefined);
    if (path) signedUrl(path).then((x) => live && setU(x)).catch(() => live && setU(undefined));
    return () => { live = false; };
  }, [path]);
  return u;
}

export async function loadConfig() {
  const cfg = await api("/api/config");
  useSettings.getState().set({ config: cfg });
  return cfg;
}
