import { useEffect, useRef, useState } from "react";

import { get, post } from "../services/api.js";

/**
 * Compact dropdown in the header that lists available LiteLLM models
 * and lets Joshua switch between them. The selection persists server-side
 * in student preferences.
 */
export default function ModelPicker() {
  const [open, setOpen] = useState(false);
  const [state, setState] = useState({ current: null, available: [] });
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);
  const rootRef = useRef(null);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const data = await get("/models");
        if (!cancelled) setState(data);
      } catch (e) {
        if (!cancelled) setError(e.message || "couldn't reach model catalog");
      }
    })();
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    const onDocClick = (e) => {
      if (rootRef.current && !rootRef.current.contains(e.target)) setOpen(false);
    };
    window.addEventListener("click", onDocClick);
    return () => window.removeEventListener("click", onDocClick);
  }, []);

  const pick = async (id) => {
    if (busy || id === state.current) {
      setOpen(false);
      return;
    }
    setBusy(true);
    setError(null);
    try {
      const resp = await post("/models/select", { model: id });
      setState((s) => ({ ...s, current: resp.current }));
      setOpen(false);
    } catch (e) {
      setError(e.message || "couldn't switch model");
    } finally {
      setBusy(false);
    }
  };

  const currentMeta = state.available.find((m) => m.id === state.current);
  const label = currentMeta?.label || state.current || "model…";

  return (
    <div ref={rootRef} className="relative">
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        disabled={!state.available.length}
        title={error || "Pick the AI model Rishi uses"}
        className={[
          "min-h-touch inline-flex items-center gap-1.5 rounded-default px-3 py-1.5 text-sm border transition-colors",
          open
            ? "bg-accent/10 text-accent border-accent/40"
            : "bg-surface text-ink border-border-soft hover:border-accent/40",
          busy ? "opacity-60 cursor-wait" : "",
        ].join(" ")}
      >
        <span aria-hidden>🧠</span>
        <span className="max-w-[10rem] truncate">{label}</span>
        <span aria-hidden className="text-muted text-xs">▾</span>
      </button>

      {open && state.available.length > 0 && (
        <div
          role="menu"
          className="absolute right-0 mt-2 w-64 rounded-default bg-surface shadow-card border border-border-soft overflow-hidden z-10"
        >
          <div className="px-3 py-2 text-xs text-muted border-b border-border-soft">
            Rishi's AI model
          </div>
          <ul>
            {state.available.map((m) => {
              const isCurrent = m.id === state.current;
              return (
                <li key={m.id}>
                  <button
                    type="button"
                    onClick={() => pick(m.id)}
                    disabled={busy}
                    className={[
                      "w-full text-left px-3 py-2 flex items-start gap-2 hover:bg-bg transition-colors",
                      isCurrent ? "bg-accent/5" : "",
                    ].join(" ")}
                  >
                    <span
                      className={[
                        "inline-block w-1.5 h-1.5 rounded-full mt-2",
                        isCurrent ? "bg-accent" : "bg-muted/20",
                      ].join(" ")}
                      aria-hidden
                    />
                    <span className="flex-1 flex flex-col">
                      <span className="text-sm font-medium">{m.label}</span>
                      {m.tag && (
                        <span className="text-xs text-muted">{m.tag}</span>
                      )}
                    </span>
                    {isCurrent && (
                      <span className="text-accent text-xs">✓</span>
                    )}
                  </button>
                </li>
              );
            })}
          </ul>
        </div>
      )}
    </div>
  );
}
