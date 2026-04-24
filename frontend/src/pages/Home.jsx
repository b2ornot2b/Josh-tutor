import { useEffect, useState } from "react";

import AppShell from "../components/AppShell.jsx";
import CuriosityPrompt from "../components/CuriosityPrompt.jsx";
import PlanCard from "../components/PlanCard.jsx";
import RecapCard from "../components/RecapCard.jsx";
import SchoolLogPrompt from "../components/SchoolLogPrompt.jsx";
import SubjectTile from "../components/SubjectTile.jsx";
import { get } from "../services/api.js";
import { useStudent } from "../state/student.jsx";

export default function Home() {
  const { name } = useStudent();
  const [subjects, setSubjects] = useState(null);
  const [plan, setPlan] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const [subjectsData, planData] = await Promise.all([
          get("/subjects"),
          get("/student/plan").catch(() => null),
        ]);
        if (cancelled) return;
        setSubjects(subjectsData);
        setPlan(planData);
      } catch (e) {
        if (!cancelled) setError(e.message || "Could not load subjects");
      }
    })();
    return () => {
      cancelled = true;
    };
  }, []);

  return (
    <AppShell>
      <div className="flex flex-col gap-8">
        <PlanCard plan={plan} studentName={name} />

        <RecapCard />

        <SchoolLogPrompt />

        <CuriosityPrompt />

        <section className="flex flex-col gap-3">
          <h2 className="text-h2 font-semibold tracking-tight">Subjects</h2>
          {error && (
            <p className="text-sm text-muted">
              Couldn't reach the backend — showing empty subjects for now.
            </p>
          )}
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
            {(subjects ?? FALLBACK_SUBJECTS).map((s) => (
              <SubjectTile
                key={s.slug}
                slug={s.slug}
                title={s.title}
                chapterCount={s.chapter_count ?? 0}
                progress={0}
                ready={(s.chapter_count ?? 0) > 0}
              />
            ))}
          </div>
        </section>
      </div>
    </AppShell>
  );
}

const FALLBACK_SUBJECTS = [
  { slug: "math", title: "Math", chapter_count: 0 },
  { slug: "science", title: "Science", chapter_count: 0 },
  { slug: "sst", title: "Social Studies", chapter_count: 0 },
  { slug: "english", title: "English", chapter_count: 0 },
  { slug: "hindi", title: "Hindi", chapter_count: 0 },
  { slug: "cs", title: "Computer Science", chapter_count: 0 },
];
