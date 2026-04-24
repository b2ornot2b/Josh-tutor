import { useEffect, useState } from "react";
import { Link } from "react-router-dom";

import { get } from "../services/api.js";

function todayIso() {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(
    d.getDate(),
  ).padStart(2, "0")}`;
}

/**
 * Small card on Home that nudges Joshua to log school. Shows:
 *   - if no log today: "What did you do in school today?" + button
 *   - if logged today: a subtle confirmation
 */
export default function SchoolLogPrompt() {
  const [today, setToday] = useState(null); // null=loading, false=none, obj=log

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const rows = await get("/log/recent?limit=5");
        if (cancelled) return;
        const iso = todayIso();
        const found = (rows || []).find((r) => r.log_date === iso);
        setToday(found || false);
      } catch {
        if (!cancelled) setToday(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, []);

  if (today === null) return null;

  if (today) {
    return (
      <Link
        to="/school"
        className="flex items-center gap-3 rounded-default bg-surface shadow-card p-4 hover:shadow-md transition-shadow"
      >
        <span className="text-xl" aria-hidden>📓</span>
        <div className="flex-1 flex flex-col">
          <span className="text-sm font-medium">
            Today's school log saved.
          </span>
          <span className="text-xs text-muted">
            {today.link_status === "linked"
              ? `${today.concept_ids.length} concept${today.concept_ids.length === 1 ? "" : "s"} linked to your plan.`
              : "Rishi is still linking it…"}
          </span>
        </div>
      </Link>
    );
  }

  return (
    <Link
      to="/school"
      className="flex items-center gap-3 rounded-default bg-highlight/15 shadow-card p-4 border border-highlight/30 hover:bg-highlight/20 transition-colors"
    >
      <span className="text-xl" aria-hidden>📓</span>
      <div className="flex-1 flex flex-col">
        <span className="font-medium">What did you do in school today?</span>
        <span className="text-xs text-muted">
          A quick note helps Rishi plan what to cover with you.
        </span>
      </div>
      <span className="text-accent text-sm">log →</span>
    </Link>
  );
}
