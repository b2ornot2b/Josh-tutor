import { Link } from "react-router-dom";

function dotColour(status) {
  if (status.mastered) return "bg-accent";
  if (!status.unlocked) return "bg-muted/40";
  if (status.attempts > 0) return "bg-highlight";
  return "bg-surface border border-accent";
}

export default function ConceptNode({ status, isLast = false }) {
  const locked = !status.unlocked;
  return (
    <li className="relative pl-9">
      {!isLast && (
        <span
          className="absolute left-3 top-6 bottom-0 w-px bg-muted/30"
          aria-hidden
        />
      )}
      <span
        className={[
          "absolute left-1.5 top-2 w-4 h-4 rounded-full",
          dotColour(status),
        ].join(" ")}
        aria-hidden
      />
      <div className="flex flex-col gap-1">
        <div className="flex items-baseline justify-between gap-2">
          <h4 className="font-medium">{status.title}</h4>
          <span className="text-xs text-muted">
            {status.mastered
              ? "mastered"
              : locked
                ? "locked"
                : status.attempts > 0
                  ? `${Math.round(status.score * 100)}%`
                  : "ready"}
          </span>
        </div>
        <div className="flex flex-wrap gap-2 text-xs">
          {status.unlocked && !status.mastered && (
            <Link
              to={`/lesson/${status.concept_id}`}
              className="rounded-default bg-accent text-white px-3 py-1 hover:bg-accent/90"
            >
              Lesson
            </Link>
          )}
          {status.unlocked && (
            <Link
              to={`/mastery/${status.concept_id}`}
              className="rounded-default border border-accent text-accent px-3 py-1 hover:bg-accent/5"
            >
              Mastery check
            </Link>
          )}
          {!status.unlocked && status.prereqs_missing?.length > 0 && (
            <span className="text-muted">
              locked — needs {status.prereqs_missing.length} prereq
              {status.prereqs_missing.length === 1 ? "" : "s"}
            </span>
          )}
        </div>
      </div>
    </li>
  );
}
