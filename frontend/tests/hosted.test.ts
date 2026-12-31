import assert from "node:assert/strict";
import { test } from "node:test";

import { checkHosting, passOn } from "@/lib/api/hosted";
import { createWaker, LONGEST_START_MS } from "@/lib/api/wake";

const SECRET = "only-for-tests-only-for-tests-only-for-tests";
const VERCEL = {
  VERCEL: "1",
  NEXT_PUBLIC_API_URL: "same-origin",
  API_PROXY_URL: "https://api.example",
  API_PROXY_SECRET: SECRET,
};
const ask = (path: string, init: RequestInit = {}) =>
  new Request(`https://site.example${path}`, init);

test("a request is passed on with the secret, the visitor and nothing invented", async (t) => {
  const sent: [string, RequestInit][] = [];
  t.mock.method(globalThis, "fetch", async (url: URL, init: RequestInit) => {
    sent.push([url.href, init]);
    const headers = new Headers({
      "Content-Type": "application/json",
      "Cache-Control": "no-store",
      Server: "somebody",
    });
    headers.append("Set-Cookie", "__Host-deadlock_key=a; HttpOnly; Secure");
    headers.append("Set-Cookie", "other=b");
    return new Response("{}", { status: 201, headers });
  });
  const answer = await passOn(
    ask("/api/v1/sessions?x=1", {
      method: "POST",
      body: `{"a":1}`,
      headers: {
        "Content-Type": "application/json",
        Cookie: "__Host-deadlock_key=a",
        Origin: "https://site.example",
        "Sec-Fetch-Site": "same-origin",
        "X-Forwarded-For": "192.0.2.1",
        "X-Deadlock-Visitor": "10.0.0.1",
        "X-Deadlock-Proxy": "guess",
        "X-Other": "no",
      },
    }),
    VERCEL,
  );
  const [[url, init]] = sent;
  assert.equal(url, "https://api.example/api/v1/sessions?x=1");
  assert.equal(init.method, "POST");
  assert.equal(new TextDecoder().decode(init.body as ArrayBuffer), `{"a":1}`);
  assert.deepEqual(Object.fromEntries(init.headers as Headers), {
    "content-type": "application/json",
    cookie: "__Host-deadlock_key=a",
    origin: "https://site.example",
    "sec-fetch-site": "same-origin",
    "x-deadlock-proxy": SECRET,
    "x-deadlock-visitor": "192.0.2.1",
  });
  assert.equal(answer.status, 201);
  assert.equal(answer.headers.getSetCookie().length, 2);
  assert.equal(answer.headers.get("server"), null);
  assert.equal(JSON.stringify([...answer.headers]).includes(SECRET), false);

  // Elsewhere than at Vercel, this header comes from the visitor.
  const forged = ask("/api/v1/health", { headers: { "X-Forwarded-For": "1.1.1.1" } });
  await passOn(forged, { ...VERCEL, VERCEL: undefined });
  assert.equal((sent[1][1].headers as Headers).get("x-deadlock-visitor"), "");
});

test("only the API is reached, and a foreign page is no answer", async (t) => {
  const html = async () =>
    new Response("<p>Starting", { headers: { "Content-Type": "text/html" } });
  const fetched = t.mock.method(globalThis, "fetch", html);
  for (const path of ["/health", "/api/v1/../../health", "/api/v1/%2e%2e/x"])
    assert.equal((await passOn(ask(path), VERCEL)).status, 502, path);
  assert.equal(fetched.mock.callCount(), 0);
  assert.equal((await passOn(ask("/api/v1/health"), VERCEL)).status, 502);
  t.mock.method(globalThis, "fetch", async () => {
    throw new DOMException("late", "TimeoutError");
  });
  assert.equal((await passOn(ask("/api/v1/health"), VERCEL)).status, 504);
  t.mock.method(globalThis, "fetch", async () => new Response(null, { status: 204 }));
  assert.equal((await passOn(ask("/api/v1/health"), VERCEL)).status, 204);
});

test("a build at Vercel stops when a setting is missing or leads to this computer", () => {
  checkHosting({});
  checkHosting(VERCEL);
  for (const [wrong, name] of [
    [{ NEXT_PUBLIC_API_URL: undefined }, /NEXT_PUBLIC_API_URL/],
    [{ API_PROXY_URL: undefined }, /API_PROXY_URL/],
    [{ API_PROXY_URL: "https://localhost" }, /API_PROXY_URL/],
    [{ API_PROXY_URL: "http://api.example" }, /API_PROXY_URL/],
    [{ API_PROXY_SECRET: "hunter2" }, /API_PROXY_SECRET/],
  ] as const) {
    assert.throws(
      () => checkHosting({ ...VERCEL, ...wrong }),
      (error: Error) => name.test(error.message) && !error.message.includes("hunter2"),
    );
  }
});

test("everybody waits for one start of the service, which is asked again after a pause", async () => {
  let clock = 0;
  let asked = 0;
  const waker = createWaker({
    ask: async () => {
      asked += 1;
      if (asked < 3) throw new Error("not yet");
      return true;
    },
    now: () => clock,
    pause: async (ms) => void (clock += ms),
  });
  assert.deepEqual(await Promise.all([waker.awake(), waker.awake()]), [true, true]);
  assert.equal(asked, 3);
  clock += 9 * 60_000;
  waker.answered();
  clock += 9 * 60_000;
  await waker.awake();
  assert.equal(asked, 3);
  clock += 2 * 60_000;
  await waker.awake();
  assert.equal(asked, 4);
});

test("a service that never starts is given up, and can be tried again", async () => {
  let clock = 0;
  let works = false;
  const waker = createWaker({
    ask: async () => works,
    now: () => clock,
    pause: async (ms) => void (clock += ms),
  });
  assert.equal(await waker.awake(), false);
  assert.ok(clock <= LONGEST_START_MS && clock > LONGEST_START_MS - 10_000);
  works = true;
  assert.equal(await waker.awake(), true);
});
