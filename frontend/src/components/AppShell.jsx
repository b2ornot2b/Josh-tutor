import { Link, NavLink } from "react-router-dom";

import { useStudent } from "../state/student.jsx";
import ModelPicker from "./ModelPicker.jsx";
import StreakBadge from "./StreakBadge.jsx";
import ThemeToggle from "./ThemeToggle.jsx";

const NAV = [
  { to: "/", label: "Home", end: true },
  { to: "/syllabus", label: "Syllabus" },
  { to: "/school", label: "School" },
  { to: "/progress", label: "Progress" },
];

export default function AppShell({ children }) {
  const { name, streak } = useStudent();
  return (
    <>
      <header className="flex items-center justify-between gap-4 mb-6 md:mb-8">
        <Link to="/" className="flex items-center gap-2 text-ink no-underline">
          <span className="inline-block w-8 h-8 rounded-default bg-accent" aria-hidden />
          <span className="text-lg font-semibold tracking-tight">Rishi</span>
        </Link>

        <nav className="flex items-center gap-1">
          {NAV.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.end}
              className={({ isActive }) =>
                [
                  "min-h-touch px-3 py-1.5 rounded-default text-sm transition-colors",
                  isActive
                    ? "bg-accent/10 text-accent font-medium"
                    : "text-muted hover:text-ink hover:bg-bg",
                ].join(" ")
              }
            >
              {item.label}
            </NavLink>
          ))}
        </nav>

        <div className="flex items-center gap-2 md:gap-3">
          <ThemeToggle />
          <ModelPicker />
          <span className="text-sm text-muted hidden lg:inline">Hi, {name}</span>
          <StreakBadge days={streak} />
        </div>
      </header>
      {children}
    </>
  );
}
