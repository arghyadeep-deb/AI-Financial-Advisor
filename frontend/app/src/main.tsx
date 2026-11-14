import { createRoot } from "react-dom/client";
import "@fontsource/newsreader/latin-400.css";
import "@fontsource/newsreader/latin-ext-400.css";
import "@fontsource/newsreader/latin-500.css";
import "@fontsource/newsreader/latin-ext-500.css";
import "./styles/fonts.css";          // Geist variable (latin + latin-ext, from @fontsource-variable/geist)
import "./styles/tokens.css";
import "./styles/base.css";
import { App } from "./App";

// The "Skip to content" link must not touch the hash (the hash is the router): move focus to <main> instead.
document.querySelector<HTMLAnchorElement>("a.skip")?.addEventListener("click", (e) => {
  e.preventDefault();
  document.getElementById("main")?.focus();
});

// No StrictMode: it double-runs effects, which would call every bridged view's API requests twice.
createRoot(document.getElementById("root")!).render(<App />);
