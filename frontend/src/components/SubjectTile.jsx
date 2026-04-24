import { Link } from "react-router-dom";

export default function SubjectTile({ slug, title, chapterCount = 0, progress = 0, ready = true }) {
  const pct = Math.max(0, Math.min(100, Math.round(progress * 100)));
  const body = (
    <div
      className={[
        "rounded-default bg-surface shadow-card p-5 md:p-6 min-h-touch flex flex-col gap-3",
        ready ? "hover:shadow-md transition-shadow" : "opacity-60",
      ].join(" ")}
    >
      <div className="flex items-start justify-between">
        <h2 className="text-h2 font-semibold tracking-tight">{title}</h2>
        <span
          className="text-xs text-muted"
          aria-label={`${chapterCount} chapter${chapterCount === 1 ? "" : "s"}`}
        >
          {chapterCount} {chapterCount === 1 ? "chapter" : "chapters"}
        </span>
      </div>
      <div className="mt-auto">
        <div className="h-1.5 w-full rounded-full bg-bg overflow-hidden">
          <div
            className="h-full bg-accent transition-[width]"
            style={{ width: `${pct}%` }}
            aria-hidden
          />
        </div>
        <div className="mt-1.5 text-xs text-muted">
          {ready ? (pct > 0 ? `${pct}% mastered` : "start here") : "not yet ready"}
        </div>
      </div>
    </div>
  );
  return ready ? <Link to={`/subject/${slug}`} className="block">{body}</Link> : body;
}
