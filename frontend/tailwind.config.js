/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,jsx}"],
  theme: {
    extend: {
      colors: {
        bg: "var(--color-bg)",
        ink: "var(--color-ink)",
        accent: "var(--color-accent)",
        highlight: "var(--color-highlight)",
        muted: "var(--color-muted)",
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
