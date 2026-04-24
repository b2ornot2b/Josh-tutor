import { Link } from "react-router-dom";

export default function PlanCard({ plan, studentName = "Joshua" }) {
  const hasPlan = plan && plan.today && plan.today.new;

  return (
    <section
      className="rounded-default shadow-card p-6 md:p-8 flex flex-col gap-4 text-white"
      style={{
        background:
          "radial-gradient(circle at 0% 0%, #3E8A63 0%, #2F6F4E 55%, #265A3F 100%)",
      }}
    >
      <div className="flex items-baseline justify-between gap-4">
        <h1 className="tracking-tight">Welcome back, {studentName}.</h1>
      </div>

      {hasPlan ? (
        <div className="flex flex-col gap-3">
          <p className="text-white/90">
            Today: <strong>{plan.today.new.subject_title || plan.today.new.subjectTitle}</strong>
            {plan.today.new.chapter_title ? ` — ${plan.today.new.chapter_title}` : ""}
            {plan.today.new.title ? ` · ${plan.today.new.title}` : ""}
          </p>
          {plan.today.new.reason?.includes("school") && (
            <span className="inline-flex items-center gap-1.5 self-start rounded-default bg-white/15 text-white/90 text-xs px-2 py-1">
              <span aria-hidden>📓</span>
              Picked because your teacher just covered it
            </span>
          )}
          <div className="flex flex-wrap gap-3">
            <Link
              to={`/lesson/${plan.today.new.concept_id || plan.today.new.conceptId}`}
              className="inline-flex items-center rounded-default bg-white text-[#1C1C1A] px-4 py-2 font-medium hover:bg-white/90 transition-colors"
            >
              Start today's lesson
            </Link>
            {plan.today.reviews?.length > 0 && (
              <span className="inline-flex items-center rounded-default bg-white/15 px-3 py-2 text-sm">
                + {plan.today.reviews.length} quick review{plan.today.reviews.length === 1 ? "" : "s"}
              </span>
            )}
          </div>
        </div>
      ) : (
        <div className="flex flex-col gap-3">
          <p className="text-white/90">
            Rishi is getting ready for you. Let's start with a short check-in so
            he can tailor today's plan.
          </p>
          <Link
            to="/diagnostic"
            className="inline-flex w-fit items-center rounded-default bg-white text-ink px-4 py-2 font-medium hover:bg-bg transition-colors"
          >
            Begin check-in
          </Link>
        </div>
      )}
    </section>
  );
}
