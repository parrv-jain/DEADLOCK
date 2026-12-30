/**
 * What browsers are told about every page of this website. Used by next.config.ts.
 *
 * Next.js puts small scripts into each page. All pages are built in advance, so a one-time value
 * (nonce) cannot allow them. Instead, scripts/pin-inline-scripts.mjs replaces PINNED(page) with the
 * hashes of exactly those scripts after each build. If it does not run, browsers refuse them.
 */

/** Pages with their own list of scripts. The build fails if one is missing here. */
export const PAGES = [
  "/",
  "/cases",
  "/demo",
  "/plan",
  "/plan/print",
  "/rules",
  "/start",
] as const;
/** Every other address shows "not found". */
export const ANY_OTHER = "/_not-found";

const PINNED = (page: string) => `'pinned-scripts:${page}'`;

/** One year. Browsers follow this only when it arrives over HTTPS. */
const HTTPS_ONLY = "max-age=31536000";

function contentPolicy(page: string, apiUrl: string, isDev: boolean): string {
  // Empty: the API has this website's own address.
  const api = apiUrl && ` ${new URL(apiUrl).origin}`;
  return Object.entries({
    "default-src": "'self'",
    // The development server compiles code in the browser and reloads it over a socket.
    "script-src": isDev
      ? "'self' 'unsafe-inline' 'unsafe-eval'"
      : `'self' ${PINNED(page)}`,
    "style-src": isDev ? "'self' 'unsafe-inline'" : "'self'",
    "img-src": "'self' data:",
    "font-src": "'self'",
    "connect-src": `'self'${api}${isDev ? " ws:" : ""}`,
    "object-src": "'none'",
    "frame-src": "'none'",
    "base-uri": "'none'",
    "form-action": "'self'",
    "frame-ancestors": "'none'",
  })
    .map(([name, value]) => `${name} ${value}`)
    .join("; ");
}

export function securityHeaders(apiUrl: string, isDev: boolean) {
  const policy = (page: string) => ({
    key: "Content-Security-Policy",
    value: contentPolicy(page, apiUrl, isDev),
  });
  return [
    {
      // Answers of the API bring their own headers.
      source: "/((?!api/).*)",
      headers: [
        policy(ANY_OTHER),
        { key: "X-Content-Type-Options", value: "nosniff" },
        { key: "X-Frame-Options", value: "DENY" },
        { key: "Referrer-Policy", value: "no-referrer" },
        { key: "Cross-Origin-Opener-Policy", value: "same-origin" },
        {
          key: "Permissions-Policy",
          value:
            "camera=(), microphone=(), geolocation=(), payment=(), usb=()",
        },
        ...(isDev
          ? []
          : [{ key: "Strict-Transport-Security", value: HTTPS_ONLY }]),
      ],
    },
    // The last match counts, so these replace the policy above. Pages hold nothing about a person,
    // but an old copy would ask for scripts that a new version no longer has.
    ...PAGES.map((page) => ({
      source: page,
      headers: [policy(page), { key: "Cache-Control", value: "no-cache" }],
    })),
  ];
}
