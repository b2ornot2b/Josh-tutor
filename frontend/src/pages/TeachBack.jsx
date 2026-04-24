import { useEffect, useRef, useState } from "react";
import { Link, useParams } from "react-router-dom";

import AppShell from "../components/AppShell.jsx";
import { post, stream } from "../services/api.js";

function Bubble({ role, text, stage }) {
  const base = "rounded-default px-3 py-2 whitespace-pre-wrap leading-relaxed";
  if (role === "user") {
    return (
      <div className={[base, "bg-bg self-end max-w-[85%]"].join(" ")}>
        {text}
      </div>
    );
  }
  const tone =
    stage === "wrapup"
      ? "bg-accent/10 border border-accent/30"
      : "bg-surface border border-border-soft";
  return (
    <div className={[base, tone, "self-start max-w-full"].join(" ")}>
      {text}
      {stage && (
        <div className="text-[11px] uppercase tracking-wide text-muted mt-1">
          {stage === "wrapup" ? "Rishi" : "curious-student Rishi"}
        </div>
      )}
    </div>
  );
}

export default function TeachBack() {
  const { conceptId } = useParams();
  const [sessionId, setSessionId] = useState(null);
  const [messages, setMessages] = useState([]); // {role, text, stage?}
  const [input, setInput] = useState("");
  const [pending, setPending] = useState(false);
  const [closed, setClosed] = useState(false);
  const [error, setError] = useState(null);
  const bodyRef = useRef(null);
  const cancelRef = useRef(null);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const data = await post("/teach/start", { concept_id: conceptId });
        if (cancelled) return;
        setSessionId(data.session_id);
        setMessages([
          { role: "assistant", text: data.opening, stage: "opening" },
        ]);
      } catch (e) {
        if (!cancelled) setError(e.message || "Could not start teach-it-back");
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [conceptId]);

  useEffect(() => {
    if (bodyRef.current) bodyRef.current.scrollTop = bodyRef.current.scrollHeight;
  }, [messages, pending]);

  useEffect(() => () => cancelRef.current && cancelRef.current(), []);

  const send = () => {
    const text = input.trim();
    if (!text || !sessionId || pending || closed) return;
    setInput("");
    setMessages((m) => [
      ...m,
      { role: "user", text },
      { role: "assistant", text: "", stage: "probe" },
    ]);
    setPending(true);

    cancelRef.current = stream("/teach/reply", {
      body: { session_id: sessionId, message: text },
      onDelta: (delta) => {
        setMessages((m) => {
          const copy = m.slice();
          const last = copy[copy.length - 1];
          if (last && last.role === "assistant") {
            copy[copy.length - 1] = { ...last, text: last.text + delta };
          }
          return copy;
        });
      },
      onDone: () => {
        setPending(false);
        // Closed flag is delivered via the final `done` event; we infer
        // based on message count (Rishi's 3rd reply is the wrapup).
        setMessages((m) => {
          const assistantReplies = m.filter((x) => x.role === "assistant").length;
          // opening + probe1 + probe2 + wrapup = 4 assistant messages
          if (assistantReplies >= 4) setClosed(true);
          // Stage on the latest reply is final; relabel if it was the wrapup.
          const copy = m.slice();
          if (assistantReplies >= 4 && copy.length) {
            copy[copy.length - 1] = {
              ...copy[copy.length - 1],
              stage: "wrapup",
            };
          }
          return copy;
        });
      },
      onError: (err) => {
        setPending(false);
        setMessages((m) => [
          ...m,
          { role: "system", text: "Couldn't reach Rishi. Try again." },
        ]);
        setError(err?.message || "stream error");
      },
    });
  };

  const onKey = (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      send();
    }
  };

  return (
    <AppShell>
      <div className="flex flex-col gap-6 max-w-3xl">
        <nav className="text-sm text-muted">
          <Link to="/" className="hover:text-ink">← Home</Link>
          <span className="mx-2">·</span>
          <Link to={`/lesson/${conceptId}`} className="hover:text-ink">
            back to lesson
          </Link>
        </nav>

        <header className="flex flex-col gap-1">
          <h1 className="font-semibold tracking-tight">Teach Rishi</h1>
          <p className="text-muted">
            You just mastered this. Now try explaining it in your own words.
            Rishi will play the confused student and ask one follow-up.
          </p>
        </header>

        {error && (
          <p className="rounded-default bg-surface shadow-card p-4 text-muted">
            {error}
          </p>
        )}

        <article className="rounded-default bg-surface shadow-card p-4 md:p-5 flex flex-col gap-3 min-h-[24rem]">
          <div ref={bodyRef} className="flex-1 overflow-y-auto flex flex-col gap-3">
            {messages.map((m, i) => (
              <Bubble key={i} role={m.role} text={m.text} stage={m.stage} />
            ))}
            {pending &&
              !messages[messages.length - 1]?.text &&
              (
                <div className="text-muted text-sm">Rishi is thinking…</div>
              )}
          </div>

          {!closed ? (
            <div className="flex gap-2">
              <input
                value={input}
                onChange={(e) => setInput(e.target.value)}
                onKeyDown={onKey}
                disabled={pending}
                placeholder="Explain it in your own words…"
                className="flex-1 min-h-touch rounded-default border border-border-soft bg-surface px-3"
              />
              <button
                type="button"
                onClick={send}
                disabled={pending || !input.trim()}
                className="min-h-touch rounded-default bg-accent text-white px-4 disabled:opacity-50"
              >
                {pending ? "…" : "Send"}
              </button>
            </div>
          ) : (
            <div className="flex flex-wrap gap-2">
              <Link
                to="/"
                className="min-h-touch rounded-default bg-accent text-white px-4 py-2"
              >
                Back home
              </Link>
              <Link
                to={`/lesson/${conceptId}`}
                className="min-h-touch rounded-default bg-surface border border-border-soft text-muted px-4 py-2 hover:text-ink"
              >
                Revisit the lesson
              </Link>
            </div>
          )}
        </article>
      </div>
    </AppShell>
  );
}
