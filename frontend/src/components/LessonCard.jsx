import { useState } from "react";

import KatexBlock from "./KatexBlock.jsx";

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
    <article className="rounded-default bg-white shadow-card p-5 md:p-6 flex flex-col gap-3">
      <h3 className="font-semibold">{card.title}</h3>
      <p className="whitespace-pre-wrap leading-relaxed">
        <MathEnrichedText text={card.body} />
      </p>
      {card.math && (
        <KatexBlock expression={card.math.replace(/^\$+|\$+$/g, "")} display className="my-2" />
      )}
    </article>
  );
}

function ShowCard({ card }) {
  return (
    <article className="rounded-default bg-white shadow-card p-5 md:p-6 flex flex-col gap-3 border-l-4 border-accent/60">
      <h3 className="font-semibold flex items-center gap-2">
        <span aria-hidden>📐</span>
        {card.title}
      </h3>
      <div className="whitespace-pre-wrap leading-relaxed">
        <MathEnrichedText text={card.body} />
      </div>
      {card.math && (
        <KatexBlock expression={card.math.replace(/^\$+|\$+$/g, "")} display className="my-2" />
      )}
    </article>
  );
}

function CheckCard({ card, onAnswered }) {
  const [selected, setSelected] = useState(null);
  const [input, setInput] = useState("");
  const [result, setResult] = useState(null);

  const grade = (value) => {
    const correct =
      (value || "").trim().toLowerCase() === String(card.answer || "").trim().toLowerCase();
    const feedback = correct
      ? card.feedback_correct || "Nice."
      : card.feedback_wrong || "Not quite — have another think.";
    setResult({ correct, feedback });
    onAnswered && onAnswered(correct);
  };

  const submit = () => {
    if (card.kind === "short") grade(input);
    else if (selected != null) grade(selected);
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
                  ? "border-accent bg-white"
                  : "border-transparent bg-white hover:border-accent/40",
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
          className="min-h-touch rounded-default border border-muted/30 bg-white px-4 py-2"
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
          disabled={card.kind !== "short" ? selected == null : input.length === 0}
          className="self-start min-h-touch rounded-default bg-accent text-white px-4 py-2 disabled:opacity-50"
        >
          Check my answer
        </button>
      ) : (
        <p
          className={[
            "rounded-default px-4 py-3",
            result.correct ? "bg-accent/10" : "bg-white border border-muted/30",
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
      <h3 className="font-semibold flex items-center gap-2">
        <span aria-hidden>🪢</span>
        {card.title}
      </h3>
      <p className="whitespace-pre-wrap leading-relaxed">
        <MathEnrichedText text={card.body} />
      </p>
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
        <article className="rounded-default bg-white shadow-card p-5">
          <pre className="text-xs text-muted">{JSON.stringify(card, null, 2)}</pre>
        </article>
      );
  }
}
