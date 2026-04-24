/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,jsx}"],
  // Dark mode is driven by the data-theme="dark" attribute on <html>.
  // The useTheme hook sets it based on the user's light/dark/auto pick.
  darkMode: ['selector', 'html[data-theme="dark"]'],
  theme: {
    extend: {
      colors: {
        bg: "var(--color-bg)",
        surface: "var(--color-surface)",
        "surface-raised": "var(--color-surface-raised)",
        ink: "var(--color-ink)",
        accent: "var(--color-accent)",
        highlight: "var(--color-highlight)",
        muted: "var(--color-muted)",
        "border-soft": "var(--color-border)",
      },
      fontFamily: {
        body: "var(--font-body)",
      },
      fontSize: {
        body: "var(--font-size-body)",
        h1: "var(--font-size-h1)",
        h2: "var(--font-size-h2)",
      },
      borderRadius: {
        default: "var(--radius)",
      },
      boxShadow: {
        card: "var(--shadow-card)",
      },
      minHeight: {
        touch: "var(--touch-min)",
      },
      minWidth: {
        touch: "var(--touch-min)",
      },
    },
  },
  plugins: [],
};
