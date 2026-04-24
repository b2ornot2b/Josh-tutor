import { Link } from "react-router-dom";

import { useStudent } from "../state/student.jsx";
import StreakBadge from "./StreakBadge.jsx";

export default function AppShell({ children }) {
  const { name, streak } = useStudent();
  return (
    <>
      <header className="flex items-center justify-between mb-6 md:mb-8">
        <Link to="/" className="flex items-center gap-2 text-ink no-underline">
          <span className="inline-block w-8 h-8 rounded-default bg-accent" aria-hidden />
          <span className="text-lg font-semibold tracking-tight">Rishi</span>
        </Link>
        <div className="flex items-center gap-3">
          <span className="text-sm text-muted hidden md:inline">Hi, {name}</span>
          <StreakBadge days={streak} />
        </div>
      </header>
      {children}
    </>
  );
}
