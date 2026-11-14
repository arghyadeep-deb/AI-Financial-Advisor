import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

const API_PREFIXES = [
  "allocation-assumptions", "allocation-plans", "allocation-proposals", "allocation-scenarios", "analysis", "auth", "billing", "budgets", "chat", "credit",
  "debt-scenarios", "debts", "education", "finance-snapshot", "goal-plans", "goals", "health", "household-exports", "household-invites", "households",
  "ledger", "ledger-category-suggestions", "ledger-links", "monthly-reports", "networth", "notifications", "obligation-candidates", "obligation-settlements",
  "obligations", "planning", "policies", "portfolio", "preferences", "privacy", "profile", "receivables", "sessions", "statement-accounts",
  "statement-documents", "statement-formats", "statement-imports", "support", "tax", "threads", "transactions",
];

// Served by FastAPI at /app/. The build is plain hashed files (no inline script or style), so the strict CSP holds.
export default defineConfig({
  base: "/app/",
  plugins: [react()],
  build: {
    outDir: "../dist", emptyOutDir: true, sourcemap: false, target: "es2022",
    rollupOptions: {
      // api.js is also emitted at a fixed path (js/api.js) because the browser tests import it directly. It is a separate copy of the module, used only by those tests; the app uses its own bundled one.
      preserveEntrySignatures: "exports-only",
      input: { main: "index.html", api: "src/legacy/api.js" },
      output: { entryFileNames: (c) => (c.name === "api" ? "js/api.js" : "assets/[name]-[hash].js") },
    },
  },
  // Dev only (npm run dev, open /app/): every API path prefix the app calls goes to the backend. Taken from the API's own route list
  // (GET /openapi.json) so planning's dynamic paths (budgets, goals, debts, obligations) are covered too.
  server: { proxy: { [`^/(${API_PREFIXES.join("|")})(/|\\?|$)`]: { target: "http://127.0.0.1:8000", changeOrigin: false } } },
});
