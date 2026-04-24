import { BrowserRouter, Route, Routes } from "react-router-dom";

import { StudentProvider } from "./state/student";
import { routes } from "./routes.js";

export default function App() {
  return (
    <BrowserRouter>
      <StudentProvider>
        <main className="min-h-screen px-4 py-6 md:px-8 md:py-10 lg:px-12 lg:py-12 max-w-7xl mx-auto">
          <Routes>
            {routes.map(({ path, Component }) => (
              <Route key={path} path={path} element={<Component />} />
            ))}
          </Routes>
        </main>
      </StudentProvider>
    </BrowserRouter>
  );
}
