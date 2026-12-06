import { fileURLToPath, URL } from "node:url";
import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

// Blind labeling API (python -m housing_workbench.labeling_server serve); sheets never enter the bundle.
const api = { "/api": { target: "http://127.0.0.1:5174", changeOrigin: false } };

export default defineConfig({
  base: "./",
  plugins: [react(), tailwindcss()],
  resolve: {
    alias: { "@": fileURLToPath(new URL("./src", import.meta.url)) },
  },
  build: {
    chunkSizeWarningLimit: 900,
    rollupOptions: {
      output: {
        manualChunks: {
          charts: ["recharts"],
          vendor: ["react", "react-dom", "react-router"],
        },
      },
    },
  },
  server: { proxy: api },
  preview: { port: 5173, proxy: api },
  test: { environment: "node", include: ["src/**/*.test.ts"] },
});
