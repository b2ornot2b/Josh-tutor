import DOMPurify from "dompurify";
import { useMemo } from "react";

/**
 * Render an LLM-generated inline SVG diagram from a lesson card.
 *
 * Defence-in-depth:
 *   1. Backend strips scripts/iframes/on* handlers before caching.
 *   2. DOMPurify runs here with the SVG profile before inserting the markup
 *      into the DOM via dangerouslySetInnerHTML.
 *
 * The SVG inherits the surrounding `color` (since we instructed the model to
 * use `currentColor` for strokes/fills where it can), so it works in both
 * light and dark themes.
 */
export default function DiagramBlock({ svg, className = "" }) {
  const clean = useMemo(() => {
    if (!svg || typeof svg !== "string") return "";
    try {
      return DOMPurify.sanitize(svg, {
        USE_PROFILES: { svg: true, svgFilters: true },
      });
    } catch {
      return "";
    }
  }, [svg]);

  if (!clean) return null;

  return (
    <figure
      aria-label="Diagram"
      className={[
        "my-2 w-full flex items-center justify-center text-ink [&_svg]:w-full [&_svg]:max-w-[480px] [&_svg]:h-auto",
        className,
      ].join(" ")}
      // eslint-disable-next-line react/no-danger
      dangerouslySetInnerHTML={{ __html: clean }}
    />
  );
}
