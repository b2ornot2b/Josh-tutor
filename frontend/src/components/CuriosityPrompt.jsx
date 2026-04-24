import { Link } from "react-router-dom";

/**
 * Small tile on Home inviting Joshua into the curiosity thread.
 * Deliberately minimal — the page itself is where the input lives.
 */
export default function CuriosityPrompt() {
  return (
    <Link
      to="/curious"
      className="flex items-center gap-3 rounded-default bg-surface shadow-card p-4 hover:shadow-md transition-shadow border border-border-soft"
    >
      <span className="text-xl" aria-hidden>💭</span>
      <div className="flex-1 flex flex-col">
        <span className="font-medium">Ask Rishi anything</span>
        <span className="text-xs text-muted">
          Random questions welcome — they build up as a log you can revisit.
        </span>
      </div>
      <span className="text-accent text-sm">ask →</span>
    </Link>
  );
}
