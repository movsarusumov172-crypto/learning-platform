import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// The backend checks the request origin and keeps the guest cookie on /api/v1, so the API must
// be served from the page's own origin: this proxy does that in development and in preview.
const backend = process.env.LEARNING_API_ORIGIN ?? "http://127.0.0.1:8000";
const proxy = { "/api/v1": { target: backend } };

export default defineConfig({
  plugins: [react()],
  server: { proxy },
  preview: { proxy },
});
