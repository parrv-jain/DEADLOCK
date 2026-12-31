/**
 * Runs after `next build`. Writes the hashes of the scripts inside each page into that page's
 * Content-Security-Policy. See lib/security-headers.ts.
 *
 * It stops the build when it cannot vouch for a page: one that is rendered or refreshed later could
 * contain other scripts than those it saw.
 */
import { createHash } from "node:crypto";
import { readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { pathToFileURL } from "node:url";

const TOKEN = /'pinned-scripts:([^']+)'/g;
const INLINE = /<script(?![^>]*\ssrc=)[^>]*>([\s\S]*?)<\/script>/g;

export function hashesOf(html) {
  const found = [...html.matchAll(INLINE)].map(
    ([, code]) => `'sha256-${createHash("sha256").update(code).digest("base64")}'`,
  );
  return [...new Set(found)].sort();
}

/** The hashes replace the token of their page. Everything must match up exactly. */
export function pin(headers, pages, read) {
  const written = new Set();
  const done = headers.map((rule) => ({
    ...rule,
    headers: rule.headers.map(({ key, value }) => ({
      key,
      value: value.replace(TOKEN, (_, page) => {
        written.add(page);
        const hashes = hashesOf(read(page));
        if (!hashes.length) throw new Error(`${page} has no scripts, which cannot be right`);
        return hashes.join(" ");
      }),
    })),
  }));
  const forgotten = pages.filter((page) => !written.has(page));
  if (forgotten.length)
    throw new Error(`no policy for ${forgotten.join(", ")}: add to lib/security-headers.ts`);
  return done;
}

export function staticPages(prerendered) {
  if (Object.keys(prerendered.dynamicRoutes).length)
    throw new Error("a page with a variable address cannot be pinned");
  return Object.entries(prerendered.routes)
    .filter(([page, how]) => how.routeType === "page" && page !== "/_global-error")
    .map(([page, how]) => {
      if (how.response !== "complete" || how.initialRevalidateSeconds)
        throw new Error(`${page} is not completely built in advance, so its scripts can change`);
      return page;
    });
}

function main(folder) {
  // Vercel can take the headers over while Next.js still builds. Then this comes too late, and
  // browsers would show empty pages. See docs/FREE_DEPLOYMENT.md.
  if (process.env.NEXT_ADAPTER_PATH)
    throw new Error("an adapter has read the headers already. Set NEXT_ENABLE_ADAPTER=0");
  const json = (name) => JSON.parse(readFileSync(join(folder, name), "utf8"));
  const pages = staticPages(json("prerender-manifest.json"));
  const later = Object.entries(json("app-path-routes-manifest.json"))
    .filter(([name, page]) => name.endsWith("/page") && page !== "/_global-error")
    .map(([, page]) => page)
    .filter((page) => !pages.includes(page));
  if (later.length) throw new Error(`rendered on request: ${later.join(", ")}`);
  const manifest = json("routes-manifest.json");
  const file = (page) => (page === "/" ? "index" : page.slice(1));
  manifest.headers = pin(manifest.headers, pages, (page) =>
    readFileSync(join(folder, "server", "app", `${file(page)}.html`), "utf8"),
  );
  writeFileSync(join(folder, "routes-manifest.json"), JSON.stringify(manifest));
  console.log(`Pinned the inline scripts of ${pages.length} pages.`);
}

if (import.meta.url === pathToFileURL(process.argv[1] ?? "").href) {
  try {
    main(".next");
  } catch (error) {
    console.error(`The inline scripts were not pinned: ${error.message}`);
    process.exit(1);
  }
}
