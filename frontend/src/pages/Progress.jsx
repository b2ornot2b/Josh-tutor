import { useEffect, useState } from "react";
import { Link } from "react-router-dom";

import AppShell from "../components/AppShell.jsx";
import { get } from "../services/api.js";

function SubjectRow({ s }) {
  const pct = Math.round((s.mastery_pct || 0) * 100);
  const hasContent = s.total_concepts > 0;
  return (
    <article className="rounded-default bg-surface shadow-card p-4 md:p-5 flex flex-col gap-2">
      <div className="flex items-baseline justify-between gap-4">
        <div className="flex items-baseline gap-3">
          <h3 className="font-semibold">{s.title}</h3>
          {hasContent ? (
            <span className="text-xs text-muted">
              {s.mastered}/{s.total_concepts} mastered
            </span>
          ) : (
            <span className="text-xs text-muted">not yet ingested</span>
          )}
        </div>
        <span className="text-sm text-muted">{pct}%</span>
      </div>
      <div className="h-1.5 w-full rounded-full bg-bg overflow-hidden">
        <div
          className="h-full bg-accent transition-[width]"
          style={{ width: `${pct}%` }}
        />
      </div>
      {hasContent && (
        <div className="flex items-center justify-between text-xs text-muted">
          <span>{s.in_progress} in progress</span>
          <Link to={`/subject/${s.slug}`} className="hover:text-ink">
            browse →
          </Link>
        </div>
      )}
    </article>
  );
}

export default function Progress() {
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const d = await get("/student/progress");
        if (!cancelled) setData(d);
      } catch (e) {
        if (!cancelled) setError(e.message || "Could not load progress");
      }
    })();
    return () => {
      cancelled = true;
    };
  }, []);

  return (
    <AppShell>
      <div className="flex flex-col gap-6">
        <nav className="text-sm text-muted">
          <Link to="/" className="hover:text-ink">← Home</Link>
        </nav>

        <header className="flex flex-col gap-1">
          <h1 className="font-semibold tracking-tight">Your progress</h1>
          <p className="text-muted">
            {data
              ? `Current streak: ${data.streak_days} day${data.streak_days === 1 ? "" : "s"} · Longest: ${data.longest_streak}`
              : "Loading..."}
          </p>
        </header>

        {error && <p className="text-muted">{error}</p>}

        <section className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {(data?.subjects ?? []).map((s) => (
            <SubjectRow key={s.slug} s={s} />
          ))}
        </section>
      </div>
    </AppShell>
  );
}
