import React from "react";
import ReactDOM from "react-dom/client";
import { BrowserRouter } from "react-router-dom";
import { App } from "./App";
import { ErrorBoundary } from "./components/ErrorBoundary";
import "./styles.css";
import "./brain/brain.css";
import { startAutoEnter } from "./lib/motion";

startAutoEnter();   // screens, cards, toasts and menus ease in the same way everywhere (anime.js)

// The phone app (Add to Home Screen): caches only the shell, never /api/ (public/sw.js).
if (import.meta.env.PROD && "serviceWorker" in navigator) {
  window.addEventListener("load", () => navigator.serviceWorker.register("/sw.js").catch(() => {}));   // quiet on purpose: without the service worker the dashboard still works, just not as an installed app
}

ReactDOM.createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <ErrorBoundary>
      <BrowserRouter>
        <App />
      </BrowserRouter>
    </ErrorBoundary>
  </React.StrictMode>,
);
