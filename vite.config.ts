import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// Read the Actions environment without requiring @types/node in the Vite config.
const runtime = globalThis as typeof globalThis & {
  process?: { env?: Record<string, string | undefined> };
};
const isGitHubPages = runtime.process?.env?.GITHUB_ACTIONS === "true";

// GitHub Pages serves this project from /yacine-tv-web/.
// Render serves the same build at the domain root.
export default defineConfig({
  base: isGitHubPages ? "/yacine-tv-web/" : "/",
  plugins: [react()],
});
