import { useStudent } from "../state/student";

const SUBJECTS = [
  "Math",
  "Science",
  "Social Studies",
  "English",
  "Hindi",
  "Computer Science",
];

export default function Home() {
  const { name } = useStudent();

  return (
    <div className="flex flex-col gap-8">
      <header className="flex flex-col gap-2">
        <h1 className="font-semibold tracking-tight">
          Hello, {name}.
        </h1>
        <p className="text-muted">Rishi is getting ready for you.</p>
      </header>

      <section className="grid grid-cols-2 md:grid-cols-3 gap-4">
        {SUBJECTS.map((subject) => (
          <div
            key={subject}
            className="rounded-default bg-white shadow-card p-6 min-h-touch flex items-center justify-center text-center"
          >
            <span className="font-medium">{subject}</span>
          </div>
        ))}
      </section>
    </div>
  );
}
