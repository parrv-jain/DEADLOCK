import type { NextConfig } from "next";

/**
 * The access key of saved cases is a cookie of this website, so the browser must reach them under
 * this website's own address. Read when building; the browser never sees it.
 */
const API_PROXY_URL = (
  process.env.API_PROXY_URL ??
  process.env.NEXT_PUBLIC_API_URL ??
  "http://127.0.0.1:8000"
).replace(/\/$/, "");

const nextConfig: NextConfig = {
  rewrites: async () => [
    {
      source: "/api/v1/sessions/:path*",
      destination: `${API_PROXY_URL}/api/v1/sessions/:path*`,
    },
  ],
  // Longer than the page waits for a plan (PLAN_TIMEOUT_MS), so that the page decides.
  experimental: { proxyTimeout: 65_000 },
  cacheComponents: true,
  partialPrefetching: true,
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
};

export default nextConfig;
