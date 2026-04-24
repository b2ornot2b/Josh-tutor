import { useEffect, useState } from "react";

import { get } from "../services/api.js";

/**
 * Rishi's short "Your week, briefly" note on Home. Pulls /api/student/recap
 * (cached server-side for the day), only renders if there's real content.
 */
export default function RecapCard() {
  const [recap, setRecap] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const data = await get("/student/recap");
        if (!cancelled) setRecap(data);
      } catch (e) {
        if (!cancelled) setError(e.message || "couldn't load recap");
      }
    })();
    return () => {
      cancelled = true;
    };
  }, []);

  if (error || !recap || !recap.has_content) return null;

  return (
    <article className="rounded-default bg-surface shadow-card p-5 md:p-6 flex flex-col gap-2 border-l-4 border-accent/50">
      <header className="flex items-baseline justify-between gap-3">
        <span className="text-xs uppercase tracking-wide text-accent font-medium">
          {recap.title_hint || "Your week"}
        </span>
        <span className="text-xs text-muted">Rishi's note</span>
      </header>
      <p className="leading-relaxed whitespace-pre-wrap">{recap.text}</p>
    </article>
  );
}
