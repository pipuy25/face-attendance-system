import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// Cổng 5173 nằm trong CORS_ORIGINS mặc định của backend.
export default defineConfig({
  plugins: [react()],
  server: { port: 5173, strictPort: true },
});
