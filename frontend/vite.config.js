import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// The React dev server calls "/api/*", which Vite proxies to the FastAPI
// backend on :8000 (so there are no CORS issues in development).
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      "/api": {
        target: "http://localhost:8000",
        changeOrigin: true,
        rewrite: (p) => p.replace(/^\/api/, ""),
      },
    },
  },
});
