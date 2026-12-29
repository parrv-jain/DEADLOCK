import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { test } from "node:test";

import { apiAddress, proxyAddress } from "@/lib/api/address";
import { ANY_OTHER, PAGES, securityHeaders } from "@/lib/security-headers";
import { hashesOf, pin, staticPages } from "../scripts/pin-inline-scripts.mjs";

const API = "https://api.example.org/some/path";
const of = (rules: ReturnType<typeof securityHeaders>, source: string) =>
  Object.fromEntries(
    rules
      .find((rule) => rule.source === source)!
      .headers.map(({ key, value }) => [key, value]),
  );
const EVERYWHERE = "/((?!api/).*)";

test("a build allows no script that is not known", () => {
  const rules = securityHeaders(API, false);
  for (const { source, headers } of rules) {
    const policy = headers.find((h) => h.key === "Content-Security-Policy")!.value;
    assert.doesNotMatch(policy, /unsafe|\*|https?:(?!\/\/api\.example\.org)/, source);
    assert.match(policy, /connect-src 'self' https:\/\/api\.example\.org;/);
    assert.match(policy, /object-src 'none'.*frame-ancestors 'none'/);
  }
  assert.match(of(rules, EVERYWHERE)["Strict-Transport-Security"], /max-age/);
});

test("the exceptions for development stay in development", () => {
  const dev = of(securityHeaders("", true), EVERYWHERE);
  assert.match(dev["Content-Security-Policy"], /'unsafe-eval'/);
  assert.equal(dev["Strict-Transport-Security"], undefined);
  assert.match(dev["Content-Security-Policy"], /connect-src 'self' ws:/);
});

test("without an address of its own the API needs no exception", () => {
  const { "Content-Security-Policy": policy } = of(securityHeaders("", false), "/plan");
  assert.match(policy, /connect-src 'self';/);
});

test("the address of the API is a web address, or that of the website", () => {
  assert.equal(apiAddress(undefined), "http://127.0.0.1:8000");
  assert.equal(apiAddress(""), "http://127.0.0.1:8000");
  assert.equal(apiAddress("https://api.example.org/"), "https://api.example.org");
  assert.equal(apiAddress("same-origin"), "");
  // Git Bash turns "/" into a folder of Windows.
  for (const wrong of ["/", "C:/Program Files/Git/", "javascript:x", "https://"])
    assert.throws(() => apiAddress(wrong), /same-origin/, wrong);
  assert.equal(proxyAddress(undefined, "same-origin"), "http://127.0.0.1:8000");
  assert.equal(proxyAddress(undefined, "http://a.example"), "http://a.example");
  assert.equal(proxyAddress("http://b.example/", "same-origin"), "http://b.example");
});

test("the hashes of a page replace its mark, and only scripts inside the page count", () => {
  const code = "self.x=1";
  const hash = `'sha256-${createHash("sha256").update(code).digest("base64")}'`;
  const html = `<script src="/a.js" async=""></script><script>${code}</script><script id="x">${code}</script>`;
  assert.deepEqual(hashesOf(html), [hash]);
  const pinned = pin(securityHeaders(API, false), [...PAGES, ANY_OTHER], () => html);
  assert.equal(JSON.stringify(pinned).includes("pinned-scripts"), false);
  assert.equal(JSON.stringify(pinned).split(hash).length - 1, PAGES.length + 1);
});

test("the build stops for a page that it cannot vouch for", () => {
  const html = "<script>1</script>";
  const rules = securityHeaders(API, false);
  assert.throws(() => pin(rules, [...PAGES, ANY_OTHER, "/new"], () => html), /\/new/);
  assert.throws(() => pin(rules, [...PAGES, ANY_OTHER], () => "<p>"), /no scripts/);
  const page = { routeType: "page", response: "complete" };
  assert.deepEqual(staticPages({ routes: { "/": page }, dynamicRoutes: {} }), ["/"]);
  for (const routes of [
    { "/": { ...page, initialRevalidateSeconds: 60 } },
    { "/": { ...page, response: "partial" } },
  ]) {
    assert.throws(() => staticPages({ routes, dynamicRoutes: {} }), /can change/);
  }
  assert.throws(() => staticPages({ routes: {}, dynamicRoutes: { "/[id]": {} } }));
});

test("the source has no way around React's escaping, and no lasting browser storage", () => {
  const files = ["app", "components", "lib"].flatMap((folder) =>
    readdirSync(folder, { recursive: true, encoding: "utf8" })
      .filter((name) => /\.tsx?$/.test(name))
      .map((name) => join(folder, name)),
  );
  assert.ok(files.length > 40);
  for (const file of files) {
    const text = readFileSync(file, "utf8");
    assert.doesNotMatch(
      text,
      /dangerouslySetInnerHTML|\.innerHTML|localStorage|document\.cookie|\beval\(|indexedDB/,
      file,
    );
    // A page opened from here must not be able to reach back.
    for (const [link] of text.matchAll(/<a\b[^>]*target="_blank"[^>]*>/g))
      assert.match(link, /noopener/, file);
  }
});
