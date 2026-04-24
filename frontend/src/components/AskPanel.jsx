import { useEffect, useRef, useState } from "react";

import { stream } from "../services/api.js";
import MicButton from "./MicButton.jsx";

export default function AskPanel({ subject, chapter, concept, title = "Ask Rishi" }) {
  const [messages, setMessages] = useState([]); // {role, content}
  const [input, setInput] = useState("");
  const [pending, setPending] = useState(false);
  const bodyRef = useRef(null);
  const cancelRef = useRef(null);

  useEffect(() => {
    if (bodyRef.current) {
      bodyRef.current.scrollTop = bodyRef.current.scrollHeight;
    }
  }, [messages, pending]);

  const send = () => {
    const text = input.trim();
    if (!text || pending) return;
    setInput("");
    setMessages((m) => [
      ...m,
      { role: "user", content: text },
      { role: "assistant", content: "" },
    ]);
    setPending(true);

    cancelRef.current = stream("/chat", {
      body: { message: text, subject, chapter, concept },
      onDelta: (delta) => {
        setMessages((m) => {
          const copy = m.slice();
          const last = copy[copy.length - 1];
          if (last && last.role === "assistant") {
            copy[copy.length - 1] = { ...last, content: last.content + delta };
          }
          return copy;
        });
      },
      onDone: () => setPending(false),
      onError: () => {
        setMessages((m) => [
          ...m,
          {
            role: "system",
            content: "Couldn't reach Rishi. Check your connection and try again.",
          },
        ]);
        setPending(false);
      },
    });
  };

  const onKey = (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      send();
    }
  };

  useEffect(() => () => cancelRef.current && cancelRef.current(), []);

  return (
    <aside className="rounded-default bg-surface shadow-card p-4 md:p-5 flex flex-col gap-3 h-full min-h-[24rem] lg:min-h-[32rem]">
      <header className="flex items-center justify-between">
        <h3 className="font-semibold">{title}</h3>
        {subject && (
          <span className="text-xs text-muted">
            {subject}
            {chapter ? ` · Ch ${chapter}` : ""}
          </span>
        )}
      </header>
      <div
        ref={bodyRef}
        className="flex-1 overflow-y-auto flex flex-col gap-3 min-h-[12rem]"
      >
        {messages.length === 0 && (
          <p className="text-muted text-sm">
            Ask anything about this concept. Rishi will ground his answer in the
            chapter.
          </p>
        )}
        {messages.map((m, i) => (
          <div
            key={i}
            className={[
              "rounded-default px-3 py-2 whitespace-pre-wrap leading-relaxed",
              m.role === "user"
                ? "bg-bg self-end max-w-[85%]"
                : m.role === "assistant"
                  ? "bg-accent/5 self-start max-w-full"
                  : "bg-highlight/20 text-sm",
            ].join(" ")}
          >
            {m.content || (m.role === "assistant" && pending ? "…" : "")}
          </div>
        ))}
      </div>
      <div className="flex gap-2 items-center">
        <input
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={onKey}
          placeholder="Type or hold the mic"
          disabled={pending}
          className="flex-1 min-h-touch rounded-default border border-border-soft px-3"
        />
        <button
          type="button"
          onClick={send}
          disabled={pending || input.trim().length === 0}
          className="min-h-touch rounded-default bg-accent text-white px-4 disabled:opacity-50"
        >
          {pending ? "…" : "Ask"}
        </button>
      </div>
      <div className="flex justify-center pt-1">
        <MicButton
          size="md"
          subject={subject}
          chapter={chapter}
          concept={concept}
        />
      </div>
    </aside>
  );
}
