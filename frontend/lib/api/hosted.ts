/**
 * Only for hosting where the backend has a public address of its own (docs/FREE_DEPLOYMENT.md).
 * This website's server then passes requests on itself, with a secret that proves where they come
 * from. Runs on the server only: browsers never see the address or the secret.
 */
type Environment = Record<string, string | undefined>;

const PREFIX = "/api/v1/";
/** Longer than a page waits for a plan, so that the page decides. */
export const PROXY_TIMEOUT_MS = 65_000;
/** What the backend needs to know about a request. Nothing else is passed on. */
const ASKED = ["accept", "content-type", "cookie", "origin", "sec-fetch-site"];
/** What browsers need to know about an answer. Cookies are copied separately. */
const ANSWERED = [
  "cache-control",
  "content-security-policy",
  "content-type",
  "cross-origin-resource-policy",
  "referrer-policy",
  "retry-after",
  "strict-transport-security",
  "x-content-type-options",
  "x-request-id",
];

/** Whether requests go through app/api/v1 instead of the `rewrites` in next.config.ts. */
export const usesSecret = (env: Environment) => Boolean(env.API_PROXY_SECRET);

/** Stops a build at Vercel whose pages could not work, or that would lead visitors elsewhere. */
export function checkHosting(env: Environment): void {
  if (!env.VERCEL) return;
  const problems: string[] = [];
  if (env.NEXT_PUBLIC_API_URL !== "same-origin")
    problems.push(`NEXT_PUBLIC_API_URL must be "same-origin"`);
  if (!/^https:\/\/(?!localhost|127\.)[^/]+\/?$/.test(env.API_PROXY_URL ?? ""))
    problems.push("API_PROXY_URL must be the https:// address of the backend, without a path");
  if ((env.API_PROXY_SECRET ?? "").length < 32)
    problems.push("API_PROXY_SECRET must be the same secret as at the backend");
  if (problems.length)
    throw new Error(`Settings of this project at Vercel: ${problems.join("; ")}`);
}

/** The visitor's address, for the limits. Vercel overwrites this header, others may not. */
function visitorOf(request: Request, env: Environment): string {
  const reported = env.VERCEL ? request.headers.get("x-forwarded-for") : null;
  return reported?.split(",").at(-1)?.trim() ?? "";
}

export async function passOn(
  request: Request,
  env: Environment = process.env,
): Promise<Response> {
  const { pathname, search } = new URL(request.url);
  const { API_PROXY_URL: backend, API_PROXY_SECRET: secret } = env;
  if (!backend || !secret) return unreachable(502);
  const target = new URL(pathname + search, backend);
  if (!target.pathname.startsWith(PREFIX)) return unreachable(502);

  const headers = new Headers();
  for (const name of ASKED) {
    const value = request.headers.get(name);
    if (value !== null) headers.set(name, value);
  }
  headers.set("x-deadlock-proxy", secret);
  headers.set("x-deadlock-visitor", visitorOf(request, env));
  let answer: Response;
  let body: ArrayBuffer | null;
  try {
    const sent = await request.arrayBuffer();
    answer = await fetch(target, {
      method: request.method,
      headers,
      body: sent.byteLength ? sent : undefined,
      redirect: "manual",
      cache: "no-store",
      signal: AbortSignal.timeout(PROXY_TIMEOUT_MS),
    });
    body = answer.status === 204 ? null : await answer.arrayBuffer();
  } catch (error) {
    const late = error instanceof DOMException && error.name === "TimeoutError";
    return unreachable(late ? 504 : 502);
  }
  // While it starts, the host of the backend may answer with a page of its own.
  const isOurs = answer.headers.get("content-type")?.startsWith("application/json");
  if (body !== null && !isOurs) return unreachable(502);

  const passed = new Headers();
  for (const name of ANSWERED) {
    const value = answer.headers.get(name);
    if (value !== null) passed.set(name, value);
  }
  for (const cookie of answer.headers.getSetCookie())
    passed.append("set-cookie", cookie);
  return new Response(body, { status: answer.status, headers: passed });
}

/** Not JSON, so the pages know that it does not come from the planning service. */
function unreachable(status: 502 | 504): Response {
  return new Response("The planning service does not answer.", {
    status,
    headers: { "cache-control": "no-store", "x-content-type-options": "nosniff" },
  });
}
