import { useCallback, useEffect, useMemo, useState } from "react";

import api from "../services/api.js";

const STORAGE_KEY = "jt_theme_v1";
const VALID = ["light", "dark", "auto"];

function isValid(v) {
  return VALID.includes(v);
}

function readPersisted() {
  if (typeof localStorage === "undefined") return "auto";
  try {
    const v = localStorage.getItem(STORAGE_KEY);
    return isValid(v) ? v : "auto";
  } catch {
    return "auto";
  }
}

function persist(theme) {
  try {
    localStorage.setItem(STORAGE_KEY, theme);
  } catch {
    /* storage may be unavailable */
  }
}

function prefersDark() {
  if (typeof window === "undefined" || !window.matchMedia) return false;
  return window.matchMedia("(prefers-color-scheme: dark)").matches;
}

function resolve(theme) {
  if (theme === "auto") return prefersDark() ? "dark" : "light";
  return theme;
}

function apply(theme) {
  if (typeof document === "undefined") return;
  const resolved = resolve(theme);
  document.documentElement.setAttribute("data-theme", resolved);
  // Keep a hint around for SSR/embeds; harmless in the browser.
  document.documentElement.style.colorScheme = resolved;
}

// Apply early (before React mounts paint) to avoid a flash of the wrong theme.
apply(readPersisted());

/**
 * useTheme — 3-state theme state machine.
 *
 * Returns:
 *   - theme: "light" | "dark" | "auto" (what the user chose)
 *   - resolved: "light" | "dark" (what's actually applied right now)
 *   - setTheme(v): change + persist
 */
export function useTheme() {
  const [theme, setThemeState] = useState(readPersisted);
  const [resolved, setResolved] = useState(() => resolve(readPersisted()));

  const setTheme = useCallback(
    (value) => {
      if (!isValid(value)) return;
      setThemeState(value);
      persist(value);
      apply(value);
      setResolved(resolve(value));
      // Best-effort server sync — safe to fail silently (preference is local-first).
      api.put("/student/preferences", { prefs: { theme: value } }).catch(() => {});
    },
    [],
  );

  // Re-resolve when the OS theme changes and the user is on "auto".
  useEffect(() => {
    if (typeof window === "undefined" || !window.matchMedia) return undefined;
    const mq = window.matchMedia("(prefers-color-scheme: dark)");
    const onChange = () => {
      if (theme === "auto") {
        apply("auto");
        setResolved(resolve("auto"));
      }
    };
    mq.addEventListener?.("change", onChange);
    return () => mq.removeEventListener?.("change", onChange);
  }, [theme]);

  return useMemo(
    () => ({ theme, resolved, setTheme }),
    [theme, resolved, setTheme],
  );
}
