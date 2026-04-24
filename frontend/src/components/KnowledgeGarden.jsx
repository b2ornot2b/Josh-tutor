import { Link } from "react-router-dom";

/**
 * The garden: a grid of dot-squares, one per concept, grouped by chapter row.
 *
 * Color encodes mastery state:
 *   green      — mastered
 *   amber      — attempted, not yet mastered
 *   ring       — unlocked and ready (not started)
 *   grey fill  — locked / not decomposed / placeholder slot
 *
 * Each square is a <Link> to the concept's lesson (when one exists).
 */
function stateFor(concept) {
  if (!concept) return "empty";
  if (concept.mastered) return "mastered";
  if (concept.attempts > 0) return "progress";
  if (concept.unlocked) return "ready";
  return "locked";
}

function stateClasses(s) {
  switch (s) {
    case "mastered":
      return "bg-accent border-transparent";
    case "progress":
      return "bg-highlight border-transparent";
    case "ready":
      return "bg-surface border border-accent";
    case "locked":
      return "bg-muted/20 border-transparent";
    default:
      return "bg-muted/10 border border-dashed border-muted/20";
  }
}

function Dot({ concept, chapter, book, placeholder }) {
  const s = placeholder ? "empty" : stateFor(concept);
  const label = placeholder
    ? `Ch ${chapter.num} · no concepts yet`
    : `${concept.title} · ${s}`;
  const square = (
    <span
      title={label}
      aria-label={label}
      className={[
        "w-4 h-4 rounded-[4px] inline-block transition-transform",
        stateClasses(s),
        concept ? "hover:scale-125 cursor-pointer" : "",
      ].join(" ")}
    />
  );
  if (concept) {
    return <Link to={`/lesson/${concept.id}`}>{square}</Link>;
  }
  return square;
}

function ChapterRow({ chapter, book, dense = false }) {
  const concepts = chapter.concepts || [];
  const placeholderCount = concepts.length === 0 ? 4 : 0;
  return (
    <div className="flex items-start gap-3">
      <div className="w-40 md:w-56 shrink-0 pt-0.5 flex items-center gap-1.5">
        <Link
          to={`/subject/${book}/ch/${chapter.num}`}
          className="text-xs text-muted hover:text-ink truncate"
          title={chapter.title || `Chapter ${chapter.num}`}
        >
          <span className="text-muted/70">Ch {chapter.num}</span>
          {chapter.title ? ` · ${chapter.title}` : ""}
        </Link>
        {chapter.pdf_url && (
          <a
            href={chapter.pdf_url}
            target="_blank"
            rel="noopener noreferrer"
            className="text-muted/70 hover:text-ink shrink-0"
            title="Open the original NCERT PDF"
            aria-label={`View ${chapter.title || `Chapter ${chapter.num}`} PDF`}
          >
            <span aria-hidden>📄</span>
          </a>
        )}
      </div>
      <div
        className={[
          "flex flex-wrap gap-1.5",
          dense ? "gap-1" : "",
        ].join(" ")}
      >
        {concepts.map((c) => (
          <Dot key={c.id} concept={c} chapter={chapter} book={book} />
        ))}
        {Array.from({ length: placeholderCount }).map((_, i) => (
          <Dot key={`ph-${i}`} placeholder chapter={chapter} book={book} />
        ))}
      </div>
    </div>
  );
}

export default function KnowledgeGarden({ books, dense = false }) {
  if (!books || books.length === 0) return null;
  return (
    <div className="flex flex-col gap-5">
      {books.map((book) => (
        <section key={book.slug} className="flex flex-col gap-2">
          {books.length > 1 && (
            <h3 className="text-sm uppercase tracking-wide text-muted">
              {book.title}
            </h3>
          )}
          <div className="flex flex-col gap-1.5">
            {book.chapters.map((ch) => (
              <ChapterRow
                key={`${book.slug}-${ch.num}`}
                chapter={ch}
                book={book.slug}
                dense={dense}
              />
            ))}
          </div>
        </section>
      ))}

      {/* Legend */}
      <div className="flex items-center gap-4 text-xs text-muted flex-wrap pt-2">
        <span className="inline-flex items-center gap-1.5">
          <span className="w-3 h-3 rounded-[3px] bg-accent" /> mastered
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span className="w-3 h-3 rounded-[3px] bg-highlight" /> in progress
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span className="w-3 h-3 rounded-[3px] bg-surface border border-accent" /> ready
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span className="w-3 h-3 rounded-[3px] bg-muted/20" /> locked
        </span>
      </div>
    </div>
  );
}
