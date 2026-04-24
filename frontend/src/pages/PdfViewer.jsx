import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";

import AppShell from "../components/AppShell.jsx";
import { get } from "../services/api.js";

export default function PdfViewer() {
  const { subject, book, chapter } = useParams();
  const [loaded, setLoaded] = useState(false);
  const [chapterTitle, setChapterTitle] = useState(null);

  // Pull the chapter title from the syllabus so the header reads like "Ch 1 · ..."
  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const d = await get(`/syllabus/${subject}`);
        if (cancelled) return;
        for (const b of d.books || []) {
          for (const ch of b.chapters || []) {
            if (b.slug === book && String(ch.num) === String(chapter)) {
              setChapterTitle(ch.title || null);
              return;
            }
          }
        }
      } catch {
        /* non-fatal */
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [subject, book, chapter]);

  const params = new URLSearchParams({ subject, book, chapter });
  const pdfSrc = `/api/pdf/file?${params.toString()}`;

  const subjectTitle = subject ? subject[0].toUpperCase() + subject.slice(1) : "";

  return (
    <AppShell>
      <div className="flex flex-col gap-4">
        <nav className="text-sm text-muted flex items-center flex-wrap gap-x-2">
          <Link to="/" className="hover:text-ink">← Home</Link>
          <span>·</span>
          <Link to="/syllabus" className="hover:text-ink">Syllabus</Link>
          <span>·</span>
          <Link to={`/subject/${subject}`} className="hover:text-ink">
            {subjectTitle}
          </Link>
          <span>·</span>
          <Link to={`/subject/${subject}/ch/${chapter}`} className="hover:text-ink">
            Chapter {chapter}
          </Link>
        </nav>

        <header className="flex items-baseline justify-between gap-3 flex-wrap">
          <h1 className="font-semibold tracking-tight">
            <span className="text-muted/70">Ch {chapter}</span>
            {chapterTitle ? ` · ${chapterTitle}` : ""}
          </h1>
          <div className="flex items-center gap-3 text-sm">
            <a
              href={pdfSrc}
              target="_blank"
              rel="noopener noreferrer"
              className="text-muted hover:text-ink"
              title="Open in a new browser tab"
            >
              open in new tab ↗
            </a>
            <a
              href={pdfSrc}
              download
              className="text-muted hover:text-ink"
              title="Download this PDF"
            >
              download ↓
            </a>
          </div>
        </header>

        <div className="relative rounded-default overflow-hidden shadow-card bg-surface border border-border-soft">
          {!loaded && (
            <div className="absolute inset-0 flex items-center justify-center bg-surface/80 backdrop-blur-sm z-10">
              <div className="flex flex-col items-center gap-3 text-muted text-sm">
                <div className="h-1 w-40 rounded-full bg-muted/15 overflow-hidden">
                  <div
                    className="h-full w-1/3 rounded-full bg-accent/80"
                    style={{ animation: "jt-shimmer 1.4s linear infinite" }}
                  />
                </div>
                loading PDF…
              </div>
              <style>{`
                @keyframes jt-shimmer {
                  0%   { transform: translateX(-100%); }
                  100% { transform: translateX(310%); }
                }
              `}</style>
            </div>
          )}
          <iframe
            title={`${subjectTitle} Chapter ${chapter}`}
            src={pdfSrc}
            onLoad={() => setLoaded(true)}
            loading="lazy"
            className="w-full block bg-bg"
            // viewport height minus approximate header/nav/footer space.
            // Minimum keeps the iframe usable on small screens.
            style={{ height: "calc(100vh - 14rem)", minHeight: "32rem" }}
            // PDFs render natively in Chromium/Firefox/Safari; the sandbox
            // blocks script execution but still allows the PDF plugin.
            sandbox="allow-same-origin allow-scripts allow-forms allow-downloads allow-popups allow-popups-to-escape-sandbox"
          />
        </div>

        <p className="text-xs text-muted">
          Viewing the original NCERT textbook PDF. Rishi's lesson on the
          chapter's concepts is at{" "}
          <Link
            to={`/subject/${subject}/ch/${chapter}`}
            className="text-accent hover:underline"
          >
            the chapter map
          </Link>
          .
        </p>
      </div>
    </AppShell>
  );
}
