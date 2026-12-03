import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

const apiProxyTarget =
  process.env.DATA_CONCIERGE_API_PROXY ?? "http://localhost:8030";

export default defineConfig({
  plugins: [react()],
  server: {
    port: Number(process.env.FE_DEV_PORT) || 3041,
    host: true,
    proxy: {
      "/api": {
        target: apiProxyTarget,
        changeOrigin: true,
      },
    },
  },
  build: {
    outDir: "dist",
  },
});
