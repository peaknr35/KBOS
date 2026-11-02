import { defineConfig } from "vitest/config";
import react from "@vitejs/plugin-react";

// Dashboard smoke tests (M62): the screens people use to check what KBOS knows. `npm test`.
export default defineConfig({
  plugins: [react()],
  test: { environment: "jsdom", include: ["src/**/*.test.tsx", "src/**/*.test.ts"] },
});
