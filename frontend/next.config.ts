import type { NextConfig } from "next";

// In development the backend serves the pictures that sellers upload (in production they come from the CDN).
const api = new URL(process.env.NEXT_PUBLIC_API_URL || "http://localhost:8010");

const nextConfig: NextConfig = {
  reactStrictMode: true,
  // SITE_URL reaches the browser bundle too (src/config/site-url.ts holds the default).
  env: { SITE_URL: process.env.SITE_URL ?? "" },
  // Dev and build write to different folders, so `npm run dev` and `npm run build` can never trip over each
  // other (that clash causes "ENOENT ... .next/server/pages/_document.js").
  //   dev            -> .next-dev
  //   build / start  -> .next
  // NEXT_DIST_DIR still lets scripts (check-routes, screenshots) build into their own folder.
  distDir: process.env.NEXT_DIST_DIR || (process.env.NODE_ENV === "production" ? ".next" : ".next-dev"),
  images: {
    remotePatterns: [{ protocol: api.protocol === "https:" ? "https" : "http", hostname: api.hostname, port: api.port, pathname: "/api/v1/uploads/dev-media/**" }],
  },
  experimental: {
    // Import only the icons / helpers that are used instead of compiling the whole library on every page.
    optimizePackageImports: ["@phosphor-icons/react", "lucide-react", "framer-motion"],
  },
};

export default nextConfig;
