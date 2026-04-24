import { useEffect, useMemo, useRef, useState } from "react";

import { useTips } from "../hooks/useTips.js";

const ROTATE_MS = 5500;

const FLAVOR_LABEL = {
  recap: "Remember",
  curiosity: "Did you know?",
  mnemonic: "Quick trick",
};

function shuffled(arr) {
  const copy = arr.slice();
  for (let i = copy.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1));
    [copy[i], copy[j]] = [copy[j], copy[i]];
  }
  return copy;
}

/**
 * ShimmerBar — indeterminate progress indicator. CSS-only.
 */
function ShimmerBar({ label = "Rishi is thinking…" }) {
  return (
    <div className="flex flex-col gap-1.5" aria-live="polite" aria-busy="true">
      <div className="flex items-baseline justify-between text-xs text-muted">
        <span>{label}</span>
        <span className="text-[10px] uppercase tracking-wide opacity-60">
          tips
        </span>
      </div>
      <div className="relative h-1.5 w-full rounded-full bg-muted/15 overflow-hidden">
        <div
          className="absolute inset-y-0 w-1/3 rounded-full bg-accent/80"
          style={{ animation: "jt-shimmer 1.6s linear infinite" }}
        />
      </div>
      <style>{`
        @keyframes jt-shimmer {
          0% { transform: translateX(-100%); }
          100% { transform: translateX(310%); }
        }
      `}</style>
    </div>
  );
}

/**
 * LoadingCarousel — a warm waiting state. Shows:
 *   - an indeterminate progress bar with a label
 *   - a rotating card of tips (Rishi-voiced) so the wait feels generative
 *
 * Props:
 *   label        — e.g. "Generating today's lesson…"
 *   minHeight    — tailwind min-h class (default "min-h-[14rem]")
 *   flavors      — filter to specific tip flavors (default: all)
 */
export default function LoadingCarousel({
  label = "Rishi is thinking…",
  minHeight = "min-h-[14rem]",
  flavors = null,
}) {
  const { tips } = useTips();
  const filtered = useMemo(() => {
    if (!tips?.length) return [];
    return flavors ? tips.filter((t) => flavors.includes(t.flavor)) : tips;
  }, [tips, flavors]);

  // Shuffle once per mount so repeat waits don't feel samey.
  const order = useMemo(() => shuffled(filtered), [filtered]);
  const [idx, setIdx] = useState(0);
  const timerRef = useRef(null);

  useEffect(() => {
    if (order.length <= 1) return undefined;
    timerRef.current = window.setInterval(() => {
      setIdx((i) => (i + 1) % order.length);
    }, ROTATE_MS);
    return () => window.clearInterval(timerRef.current);
  }, [order.length]);

  const current = order[idx];

  return (
    <section
      className={[
        "rounded-default bg-surface shadow-card p-5 md:p-6 flex flex-col gap-4",
        minHeight,
      ].join(" ")}
    >
      <ShimmerBar label={label} />

      {current ? (
        <article
          key={`${idx}-${current.title}`}
          className="flex-1 flex flex-col gap-2 animate-[jt-fade_450ms_ease-out]"
        >
          <div className="flex items-baseline justify-between gap-3">
            <span className="text-xs font-medium uppercase tracking-wide text-accent">
              {FLAVOR_LABEL[current.flavor] || "Tip"}
            </span>
            {current.tag && (
              <span className="text-xs text-muted">{current.tag}</span>
            )}
          </div>
          <h4 className="font-semibold">{current.title}</h4>
          <p className="text-ink leading-relaxed">{current.body}</p>
        </article>
      ) : (
        <div className="flex-1 flex items-center justify-center text-muted text-sm">
          Putting the kettle on…
        </div>
      )}

      {order.length > 1 && (
        <div className="flex items-center justify-center gap-1.5">
          {order.map((_, i) => (
            <span
              key={i}
              className={[
                "block h-1.5 w-1.5 rounded-full transition-colors",
                i === idx ? "bg-accent" : "bg-muted/25",
              ].join(" ")}
              aria-hidden
            />
          ))}
        </div>
      )}

      <style>{`
        @keyframes jt-fade {
          0%   { opacity: 0; transform: translateY(6px); }
          100% { opacity: 1; transform: translateY(0);   }
        }
      `}</style>
    </section>
  );
}
