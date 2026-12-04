import { defineConfig } from "vite";

export default defineConfig({
  root: ".",
  publicDir: "src/assets",
  server: {
    port: 5173,
    open: false,
    proxy: {
      "/api": {
        target: "http://localhost:5000",
        changeOrigin: true,
      },
    },
  },
  build: {
    outDir: "dist",
    emptyOutDir: true,
  },
});
