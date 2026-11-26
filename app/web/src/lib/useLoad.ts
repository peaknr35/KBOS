// One way to load a screen's data so a failure is never mistaken for "nothing here" or an endless spinner.
// Pair it with <LoadError> from components/ui.tsx.
import { useCallback, useEffect, useRef, useState } from "react";

export interface Load<T> {
  data: T | null;          // the last good answer; kept when a later refresh fails
  error: string | null;    // why the latest load failed; null again as soon as one succeeds
  loading: boolean;        // the first load (or a Retry) is in flight; quiet refreshes don't set it
  retry: () => void;       // load again, showing the spinner
  reload: () => Promise<void>;   // load again quietly (after an action, or from a live event)
}

/** Runs `fn` on mount and whenever `deps` change; with `pollMs` it also re-runs on that interval.
 *  Only one request runs at a time. A poll tick that finds one in flight is skipped, and a reload() that finds one
 *  in flight waits for it and then loads once more, so a slow answer always lands (a server slower than the poll gap
 *  must not leave the spinner up forever). Only a Retry, a deps change or unmount drops an answer still in flight. */
export function useLoad<T>(fn: () => Promise<T>, deps: unknown[] = [], pollMs = 0): Load<T> {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const latest = useRef(fn);
  latest.current = fn;
  const seq = useRef(0);
  const pending = useRef<Promise<void> | null>(null);   // the request in flight, if any
  const again = useRef(false);                          // someone asked for fresher data while it was in flight

  const start = useCallback((): Promise<void> => {
    const mine = ++seq.current;                         // supersedes any request still in flight
    again.current = false;
    const p: Promise<void> = Promise.resolve().then(() => latest.current()).then(
      (d) => { if (mine === seq.current) { setData(d); setError(null); setLoading(false); } },
      (e) => { if (mine === seq.current) { setError(e?.message || "The request failed"); setLoading(false); } },
    ).then(() => {
      if (mine !== seq.current) return;                 // superseded: the newer request owns `pending`
      pending.current = null;
      if (again.current) return start();
    });
    pending.current = p;
    return p;
  }, []);

  const reload = useCallback((): Promise<void> => {
    if (pending.current) { again.current = true; return pending.current; }
    return start();
  }, [start]);

  useEffect(() => {
    setLoading(true);
    start();
    const t = pollMs > 0 ? setInterval(() => { if (!pending.current) start(); }, pollMs) : null;
    // unmounted or deps changed: drop answers still in flight
    return () => { seq.current++; pending.current = null; again.current = false; if (t) clearInterval(t); };
  }, [...deps, pollMs]); // eslint-disable-line react-hooks/exhaustive-deps

  const retry = useCallback(() => { setLoading(true); start(); }, [start]);
  return { data, error, loading, retry, reload };
}
