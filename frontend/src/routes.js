import ChapterMap from "./pages/ChapterMap.jsx";
import Curiosity from "./pages/Curiosity.jsx";
import Diagnostic from "./pages/Diagnostic.jsx";
import Home from "./pages/Home.jsx";
import Lesson from "./pages/Lesson.jsx";
import MasteryCheck from "./pages/MasteryCheck.jsx";
import PdfViewer from "./pages/PdfViewer.jsx";
import Progress from "./pages/Progress.jsx";
import School from "./pages/School.jsx";
import SubjectOverview from "./pages/SubjectOverview.jsx";
import Syllabus from "./pages/Syllabus.jsx";
import TeachBack from "./pages/TeachBack.jsx";

export const routes = [
  { path: "/", Component: Home, label: "Home" },
  { path: "/syllabus", Component: Syllabus, label: "Syllabus" },
  { path: "/diagnostic", Component: Diagnostic, label: "Check-in" },
  { path: "/lesson/:conceptId", Component: Lesson, label: "Lesson" },
  { path: "/mastery/:conceptId", Component: MasteryCheck, label: "Mastery" },
  { path: "/teach/:conceptId", Component: TeachBack, label: "Teach back" },
  { path: "/curious", Component: Curiosity, label: "Ask anything" },
  { path: "/progress", Component: Progress, label: "Progress" },
  { path: "/school", Component: School, label: "School log" },
  { path: "/subject/:subject", Component: SubjectOverview, label: "Subject" },
  { path: "/subject/:subject/ch/:chapter", Component: ChapterMap, label: "Chapter" },
  { path: "/pdf/:subject/:book/:chapter", Component: PdfViewer, label: "PDF" },
];
