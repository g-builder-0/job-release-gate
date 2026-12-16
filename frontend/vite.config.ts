/// <reference types="vitest/config" />
// Development server and test setup for the screens. All data is synthetic.
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// The Vite server passes /api to Django, so the screens and the API share one origin (D-065).
const apiTarget = process.env.API_TARGET ?? "http://127.0.0.1:8000";

export default defineConfig({
  plugins: [react()],
  server: {
    port: Number(process.env.PORT ?? 5173),
    strictPort: true,
    proxy: { "/api": { target: apiTarget, changeOrigin: false } },
  },
  test: {
    environment: "jsdom",
    globals: true,
    setupFiles: ["src/test/setup.ts"],
    include: ["src/**/*.test.{ts,tsx}"],
    // A fixed zone, so tests of local times give the same answer on every machine (D-128).
    env: { TZ: "America/Chicago" },
  },
});
