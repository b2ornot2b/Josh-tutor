import { useState } from "react";

import { post } from "../services/api.js";
import { readAloud } from "../services/voice.js";
import DiagramBlock from "./DiagramBlock.jsx";
import KatexBlock from "./KatexBlock.jsx";
import MiniApp from "./MiniApp.jsx";

function SpeakerButton({ text, label = "Read aloud" }) {
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState(null);
  const play = async () => {
    if (!text?.trim() || busy) return;
    setBusy(true);
    setErr(null);
    try {
      await readAloud(text);
    } catch (e) {
      setErr(e?.message || "Couldn't play audio");
    } finally {
      setBusy(false);
    }
  };
  return (
    <button
      type="button"
      onClick={play}
      aria-label={label}
      title={err || label}
      className={[
        "inline-flex items-center justify-center w-9 h-9 rounded-full shrink-0",
        busy ? "bg-accent/20" : "bg-bg hover:bg-accent/10",
        err ? "text-highlight" : "text-muted",
      ].join(" ")}
    >
      <svg viewBox="0 0 24 24" fill="currentColor" className="w-5 h-5" aria-hidden>
        <path d="M3 10v4a1 1 0 0 0 1 1h3l4 4a1 1 0 0 0 1.7-.7V5.7A1 1 0 0 0 11 5l-4 4H4a1 1 0 0 0-1 1z" />
        {!busy && (
          <path d="M16.5 12a4.5 4.5 0 0 0-2.25-3.9v7.8A4.5 4.5 0 0 0 16.5 12zm-2.25-8a.75.75 0 0 0-.75.75v.13A8.5 8.5 0 0 1 19.5 12a8.5 8.5 0 0 1-6 8.12v.13a.75.75 0 0 0 1 .7 10 10 0 0 0 0-17.9.75.75 0 0 0-.25-.05z" />
        )}
      </svg>
    </button>
  );
}

function MathEnrichedText({ text }) {
  // Render inline $...$ math; leave $$...$$ for block mode.
  if (!text) return null;
  const parts = [];
  const re = /(\$\$[^$]+\$\$|\$[^$]+\$)/g;
  let lastIdx = 0;
  let match;
  let key = 0;
  while ((match = re.exec(text)) !== null) {
    if (match.index > lastIdx) {
      parts.push(<span key={key++}>{text.slice(lastIdx, match.index)}</span>);
    }
    const raw = match[0];
    if (raw.startsWith("$$") && raw.endsWith("$$")) {
      parts.push(
        <KatexBlock key={key++} expression={raw.slice(2, -2)} display className="my-2" />,
      );
    } else {
      parts.push(
        <KatexBlock key={key++} expression={raw.slice(1, -1)} />,
      );
    }
    lastIdx = match.index + raw.length;
  }
  if (lastIdx < text.length) {
    parts.push(<span key={key++}>{text.slice(lastIdx)}</span>);
  }
  return <>{parts}</>;
}

function ExplainCard({ card }) {
  return (
    <article className="rounded-default bg-surface shadow-card p-5 md:p-6 flex flex-col gap-3">
      <header className="flex items-start gap-3 justify-between">
        <h3 className="font-semibold">{card.title}</h3>
        <SpeakerButton text={`${card.title}. ${card.body || ""}`} />
      </header>
      <p className="whitespace-pre-wrap leading-relaxed">
        <MathEnrichedText text={card.body} />
      </p>
      {card.math && (
        <KatexBlock expression={card.math.replace(/^\$+|\$+$/g, "")} display className="my-2" />
      )}
      {card.svg && <DiagramBlock svg={card.svg} />}
      {card.app && <MiniApp html={card.app} title={card.title} />}
    </article>
  );
}

function ShowCard({ card }) {
  return (
    <article className="rounded-default bg-surface shadow-card p-5 md:p-6 flex flex-col gap-3 border-l-4 border-accent/60">
      <header className="flex items-start gap-3 justify-between">
        <h3 className="font-semibold flex items-center gap-2">
          <span aria-hidden>📐</span>
          {card.title}
        </h3>
        <SpeakerButton text={`${card.title}. ${card.body || ""}`} />
      </header>
      {card.svg && <DiagramBlock svg={card.svg} />}
      <div className="whitespace-pre-wrap leading-relaxed">
        <MathEnrichedText text={card.body} />
      </div>
      {card.math && (
        <KatexBlock expression={card.math.replace(/^\$+|\$+$/g, "")} display className="my-2" />
      )}
      {card.app && <MiniApp html={card.app} title={card.title} />}
    </article>
  );
}

function CheckCard({ card, onAnswered }) {
  const [selected, setSelected] = useState(null);
  const [input, setInput] = useState("");
  const [result, setResult] = useState(null);
  const [grading, setGrading] = useState(false);

  const applyResult = (correct, feedback) => {
    setResult({ correct, feedback });
    onAnswered && onAnswered(correct);
  };

  const gradeLocal = (value) => {
    const correct =
      (value || "").trim().toLowerCase() ===
      String(card.answer || "").trim().toLowerCase();
    const feedback = correct
      ? card.feedback_correct || "Nice."
      : card.feedback_wrong || "Not quite — have another think.";
    applyResult(correct, feedback);
  };

  const gradeShortRemote = async (value) => {
    setGrading(true);
    try {
      const data = await post("/check/grade", {
        question: card.question || "",
        expected: card.answer || "",
        given: value,
        kind: "short",
      });
      applyResult(!!data.correct, data.feedback || "");
    } catch {
      gradeLocal(value); // fall back if the backend is unreachable
    } finally {
      setGrading(false);
    }
  };

  const submit = () => {
    if (grading) return;
    if (card.kind === "short") {
      gradeShortRemote(input);
    } else if (selected != null) {
      gradeLocal(selected);
    }
  };

  return (
    <article className="rounded-default bg-highlight/10 shadow-card p-5 md:p-6 flex flex-col gap-3">
      <h3 className="font-semibold flex items-center gap-2">
        <span aria-hidden>💡</span>
        {card.title || "Try it"}
      </h3>
      <p className="whitespace-pre-wrap leading-relaxed">
        <MathEnrichedText text={card.question} />
      </p>
      {card.kind !== "short" && card.options && (
        <div className="flex flex-col gap-2">
          {card.options.map((opt) => (
            <button
              key={opt}
              type="button"
              onClick={() => setSelected(opt)}
              disabled={!!result}
              className={[
                "min-h-touch text-left rounded-default border px-4 py-2 transition-colors",
                selected === opt
                  ? "border-accent bg-surface"
                  : "border-transparent bg-surface hover:border-accent/40",
                result && opt === card.answer ? "ring-2 ring-accent" : "",
              ].join(" ")}
            >
              {opt}
            </button>
          ))}
        </div>
      )}
      {card.kind === "short" && (
        <input
          className="min-h-touch rounded-default border border-border-soft bg-surface px-4 py-2"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder="Type your answer..."
          disabled={!!result}
        />
      )}
      {!result ? (
        <button
          type="button"
          onClick={submit}
          disabled={
            grading ||
            (card.kind !== "short" ? selected == null : input.trim().length === 0)
          }
          className="self-start min-h-touch rounded-default bg-accent text-white px-4 py-2 disabled:opacity-50"
        >
          {grading ? "Grading…" : "Check my answer"}
        </button>
      ) : (
        <p
          className={[
            "rounded-default px-4 py-3",
            result.correct ? "bg-accent/10" : "bg-surface border border-border-soft",
          ].join(" ")}
        >
          <strong>{result.correct ? "✓" : "Not quite."}</strong> {result.feedback}
        </p>
      )}
    </article>
  );
}

function ConnectCard({ card }) {
  return (
    <article className="rounded-default bg-accent/5 shadow-card p-5 md:p-6 flex flex-col gap-2 border-l-4 border-accent">
      <header className="flex items-start gap-3 justify-between">
        <h3 className="font-semibold flex items-center gap-2">
          <span aria-hidden>🪢</span>
          {card.title}
        </h3>
        <SpeakerButton text={`${card.title}. ${card.body || ""}`} />
      </header>
      <p className="whitespace-pre-wrap leading-relaxed">
        <MathEnrichedText text={card.body} />
      </p>
      {card.svg && <DiagramBlock svg={card.svg} />}
    </article>
  );
}

export default function LessonCard({ card, onAnswered }) {
  switch (card.type) {
    case "explain":
      return <ExplainCard card={card} />;
    case "show":
      return <ShowCard card={card} />;
    case "check":
      return <CheckCard card={card} onAnswered={onAnswered} />;
    case "connect":
      return <ConnectCard card={card} />;
    default:
      return (
        <article className="rounded-default bg-surface shadow-card p-5">
          <pre className="text-xs text-muted">{JSON.stringify(card, null, 2)}</pre>
        </article>
      );
  }
}
