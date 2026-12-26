import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

export default defineConfig({
  plugins: [react()],
  // Mismo puerto que en Docker: es la única dirección que la API de consulta acepta (CORS).
  server: { port: 8080, strictPort: true },
  test: { environment: "jsdom", globals: true },
});
