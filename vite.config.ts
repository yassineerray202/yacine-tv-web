import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// GitHub Pages serves this project from /yacine-tv-web/.
// Render serves the same build at the domain root.
const base = process.env.GITHUB_ACTIONS === "true" ? "/yacine-tv-web/" : "/";

export default defineConfig({ base, plugins: [react()] });
