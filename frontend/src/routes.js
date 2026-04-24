import Diagnostic from "./pages/Diagnostic.jsx";
import Home from "./pages/Home.jsx";
import Lesson from "./pages/Lesson.jsx";

export const routes = [
  { path: "/", Component: Home, label: "Home" },
  { path: "/diagnostic", Component: Diagnostic, label: "Check-in" },
  { path: "/lesson/:conceptId", Component: Lesson, label: "Lesson" },
];
