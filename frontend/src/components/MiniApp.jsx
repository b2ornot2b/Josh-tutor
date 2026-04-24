import { useEffect, useMemo, useRef } from "react";

/**
 * Render an LLM-generated mini-app in a sandboxed iframe.
 *
 * Safety posture:
 *   - `sandbox="allow-scripts"` only. NO `allow-same-origin`, NO forms, NO
 *     navigation, NO popups. The iframe gets an opaque origin, so its JS
 *     cannot read our cookies/storage, make same-origin XHR to our API,
 *     navigate the parent frame, or install service workers.
 *   - Backend has already stripped external URLs / fetch / XHR / link tags
 *     before caching. This is defence-in-depth.
 *   - Content is delivered via `srcdoc`, not a URL, so no network request.
 *
 * The wrapper passes the page's ink/bg colours into the document via CSS
 * variables so widgets that honour `var(--ink, ...)` inherit the theme.
 */
export default function MiniApp({ html, title = "Try it" }) {
  const iframeRef = useRef(null);

  // Read current ink + bg from the host document so the widget can blend.
  const themeVars = useMemo(() => {
    if (typeof document === "undefined") return ":root{}";
    const st = getComputedStyle(document.documentElement);
    const ink = st.getPropertyValue("--color-ink").trim() || "#1c1c1a";
    const bg = st.getPropertyValue("--color-surface").trim() || "#ffffff";
    const accent = st.getPropertyValue("--color-accent").trim() || "#2f6f4e";
    return `:root{--ink:${ink};--bg:${bg};--accent:${accent};}`;
  }, []);

  const src = useMemo(() => {
    if (!html) return "";
    // Inject theme vars before the existing <style> so the widget's own
    // styles (which come after) win on specific rules.
    const injected = `<style>${themeVars}</style>`;
    if (/<head[^>]*>/i.test(html)) {
      return html.replace(/<head[^>]*>/i, (m) => m + injected);
    }
    if (/<html[^>]*>/i.test(html)) {
      return html.replace(
        /<html[^>]*>/i,
        (m) => m + `<head>${injected}</head>`,
      );
    }
    return injected + html;
  }, [html, themeVars]);

  useEffect(() => {
    const el = iframeRef.current;
    if (!el) return undefined;
    // Listen for height reports from well-behaved widgets that
    // postMessage({type:"jt-resize",height:N}). Optional — we already set a
    // sensible default height.
    const onMsg = (e) => {
      if (!el.contentWindow || e.source !== el.contentWindow) return;
      if (!e.data || e.data.type !== "jt-resize") return;
      const h = Math.min(480, Math.max(120, Number(e.data.height) || 0));
      if (h > 0) el.style.height = `${h}px`;
    };
    window.addEventListener("message", onMsg);
    return () => window.removeEventListener("message", onMsg);
  }, []);

  if (!html) return null;

  return (
    <figure className="my-2 flex flex-col gap-1.5">
      <iframe
        ref={iframeRef}
        title={title}
        srcDoc={src}
        // Opaque-origin sandbox: scripts run, but no same-origin access.
        sandbox="allow-scripts"
        referrerPolicy="no-referrer"
        loading="lazy"
        className="w-full rounded-default border border-border-soft bg-bg"
        style={{ height: "280px" }}
      />
      <figcaption className="text-xs text-muted">
        Interactive · {title}
      </figcaption>
    </figure>
  );
}
