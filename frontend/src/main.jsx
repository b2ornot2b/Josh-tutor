import React from "react";
import ReactDOM from "react-dom/client";

import "katex/dist/katex.min.css";
import "./design/tokens.css";
import "./design/kiosk.css";
import App from "./App.jsx";

ReactDOM.createRoot(document.getElementById("root")).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>,
);
