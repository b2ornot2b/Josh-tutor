export default function StreakBadge({ days = 0 }) {
  if (days <= 0) {
    return (
      <span className="inline-flex items-center gap-1.5 text-sm text-muted">
        <span aria-hidden>·</span>
        <span>no streak yet</span>
      </span>
    );
  }
  return (
    <span
      className="inline-flex items-center gap-1.5 rounded-default bg-highlight/15 text-ink px-3 py-1 text-sm font-medium"
      aria-label={`${days}-day streak`}
    >
      <span aria-hidden>🔥</span>
      <span>{days}-day streak</span>
    </span>
  );
}
