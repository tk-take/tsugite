import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    port: 3000,
    proxy: {
      "/tasks": {
        target: "http://localhost:8000",
      },
      "/sessions": {
        target: "http://localhost:8000",
      },
      "/hooks": {
        target: "http://localhost:8000",
      },
      "/projects": {
        target: "http://localhost:8000",
      },
      "/files": {
        target: "http://localhost:8000",
      },
      "/health": {
        target: "http://localhost:8000",
      },
      "/ws": {
        target: "ws://localhost:8000",
        ws: true,
      },
    },
  },
});
