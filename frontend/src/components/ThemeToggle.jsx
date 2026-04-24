import { useTheme } from "../hooks/useTheme.js";

const OPTIONS = [
  { value: "light", icon: "☀", label: "Light" },
  { value: "auto", icon: "◐", label: "Auto" },
  { value: "dark", icon: "☾", label: "Dark" },
];

export default function ThemeToggle() {
  const { theme, setTheme } = useTheme();
  return (
    <div
      role="radiogroup"
      aria-label="Theme"
      className="inline-flex items-center rounded-default border border-border-soft bg-surface p-0.5"
    >
      {OPTIONS.map((opt) => {
        const active = theme === opt.value;
        return (
          <button
            key={opt.value}
            role="radio"
            aria-checked={active}
            aria-label={opt.label}
            title={opt.label}
            onClick={() => setTheme(opt.value)}
            className={[
              "min-h-touch w-9 md:w-10 flex items-center justify-center rounded-[8px] text-sm transition-colors",
              active
                ? "bg-accent/15 text-accent"
                : "text-muted hover:text-ink hover:bg-bg",
            ].join(" ")}
          >
            <span aria-hidden>{opt.icon}</span>
          </button>
        );
      })}
    </div>
  );
}
