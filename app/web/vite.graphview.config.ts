import { defineConfig } from "vite";

// The offline viewer that `kbos graphify` inlines into graph.html: one self-contained script (three.js included).
// `npm run build:graphview` → app/src/kbos/graphify/viewer.js (shipped with the Python package).
export default defineConfig({
  publicDir: false,            // never copy the dashboard's public/ (PWA files, its CONTEXT.md) into the Python package
  build: {
    outDir: "../src/kbos/graphify",
    emptyOutDir: false,
    sourcemap: false,
    lib: { entry: "src/graphview/main.ts", formats: ["iife"], name: "KbosGraphView", fileName: () => "viewer.js" },
  },
});
