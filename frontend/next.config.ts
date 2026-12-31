import type { NextConfig } from "next";

import { apiAddress, proxyAddress } from "./lib/api/address";
import { checkHosting, PROXY_TIMEOUT_MS, usesSecret } from "./lib/api/hosted";
import { securityHeaders } from "./lib/security-headers";

const { API_PROXY_URL, NEXT_PUBLIC_API_URL, NODE_ENV } = process.env;

checkHosting(process.env);

const nextConfig: NextConfig = {
  poweredByHeader: false,
  // Nobody gets a page rendered on request: it would cost work, and have scripts without a hash.
  // The titles are fixed, so link previews need nothing else.
  htmlLimitedBots: /^$/,
  headers: async () =>
    securityHeaders(
      apiAddress(NEXT_PUBLIC_API_URL),
      NODE_ENV === "development",
    ),
  // The access key of saved cases is a cookie of this website, so the browser must reach them under
  // this website's own address. With a secret, app/api/v1 passes them on instead.
  rewrites: async () =>
    usesSecret(process.env)
      ? []
      : [
          {
            source: "/api/v1/:path*",
            destination: `${proxyAddress(API_PROXY_URL, NEXT_PUBLIC_API_URL)}/api/v1/:path*`,
          },
        ],
  // Longer than the page waits for a plan (PLAN_TIMEOUT_MS), so that the page decides.
  experimental: { proxyTimeout: PROXY_TIMEOUT_MS },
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
