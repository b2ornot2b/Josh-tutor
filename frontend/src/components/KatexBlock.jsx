import { useMemo } from "react";
import katex from "katex";

export default function KatexBlock({ expression, display = false, className = "" }) {
  const html = useMemo(() => {
    if (!expression) return "";
    try {
      return katex.renderToString(expression, {
        throwOnError: false,
        displayMode: display,
        output: "html",
        strict: "ignore",
      });
    } catch (e) {
      return `<span class="text-muted">${String(e.message || e)}</span>`;
    }
  }, [expression, display]);

  const Tag = display ? "div" : "span";
  return (
    <Tag
      className={className}
      // eslint-disable-next-line react/no-danger
      dangerouslySetInnerHTML={{ __html: html }}
    />
  );
}
