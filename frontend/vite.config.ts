import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import { VitePWA } from "vite-plugin-pwa";

export default defineConfig({
  plugins: [
    react(),
    VitePWA({
      registerType: "autoUpdate",
      manifest: {
        name: "TimeTabler – Xếp thời khóa biểu",
        short_name: "TimeTabler",
        theme_color: "#334155",
        display: "standalone",
      },
    }),
  ],
});