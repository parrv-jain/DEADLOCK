/**
 * Attacks on a production build in a real browser: foreign scripts, frames, other websites, a
 * stranger, too many requests. Also automatic accessibility checks. All cases are fictional.
 *
 * It uses up the request limit and restarts the backend, so it needs the stack of e2e/saved.mjs.
 */
import assert from "node:assert/strict";
import { mkdirSync, readFileSync } from "node:fs";
import { createServer } from "node:http";
import { fileURLToPath } from "node:url";

import { openBrowser } from "./browser.mjs";

const SITE = process.env.SITE_URL ?? "http://localhost:3100";
const ORDERS = process.env.STACK_ORDERS ?? "http://127.0.0.1:8101";
const API = process.env.API_URL ?? "http://127.0.0.1:8100";
const PAGES = ["/", "/start", "/demo", "/rules", "/cases", "/plan", "/plan/print"];
const AXE = readFileSync(
  fileURLToPath(new URL("../node_modules/axe-core/axe.min.js", import.meta.url)),
  "utf8",
);
const shots = fileURLToPath(new URL("screenshots", import.meta.url));
mkdirSync(shots, { recursive: true });

const order = async (name) => {
  const response = await fetch(`${ORDERS}/${name}`, { method: "POST" });
  assert.equal(response.status, 200, name);
  return response.json();
};
let step = "start";
const at = (name) => {
  step = name;
  console.log(`- ${name}`);
};

/** Another website, which this browser visits as well. */
const evil = createServer((request, response) => {
  response.setHeader("Content-Type", "text/html");
  const code = `window.stolen = true;`;
  response.end(
    request.url === "/code.js"
      ? code
      : `<title>Other site</title><form method="post" action="${SITE}/api/v1/sessions/key"></form>`,
  );
});
await new Promise((resolve) => evil.listen(0, "127.0.0.1", resolve));
const EVIL = `http://127.0.0.1:${evil.address().port}`;

const page = await openBrowser(shots);
/** What the browser refused, on purpose, during one attack. */
const refusals = () => page.errors.splice(0);
const clean = (where) => assert.deepEqual(refusals(), [], where);

const planShown = () =>
  page.until(
    `document.querySelector("section[aria-labelledby=overview]")?.checkVisibility()`,
    "the plan",
  );

/** A button that was just enabled is still pale for one frame, and axe would measure that. */
const FADED = `Promise.allSettled(document.getAnimations()
  .filter((a) => a.effect?.getComputedTiming().endTime !== Infinity).map((a) => a.finished))`;

async function accessible(where) {
  await page.evaluate(AXE);
  const found = await page.evaluate(`(async () => {
    await ${FADED};
    const { violations } = await axe.run(document, {
      runOnly: ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"],
    });
    return violations.map((v) => v.id + ": " + v.nodes.map((n) => n.target.join(" ")).slice(0, 4).join(" | "));
  })()`);
  assert.deepEqual(found, [], `${where} (axe)`);
}

try {
  await order("empty");
  await page.size(1360, 900);

  at("1 Every page arrives with its protections");
  for (const path of [...PAGES, "/no-such-page"]) {
    const { headers } = await fetch(SITE + path);
    const policy = headers.get("content-security-policy");
    assert.match(policy, /script-src 'self' 'sha256-/, path);
    assert.doesNotMatch(policy, /unsafe|pinned-scripts|\*/, path);
    assert.match(policy, /frame-ancestors 'none'/, path);
    assert.equal(headers.get("x-content-type-options"), "nosniff", path);
    assert.equal(headers.get("x-frame-options"), "DENY", path);
    assert.equal(headers.get("referrer-policy"), "no-referrer", path);
    assert.match(headers.get("permissions-policy"), /camera=\(\)/, path);
    assert.match(headers.get("strict-transport-security"), /max-age=\d{8}/, path);
    assert.equal(headers.get("x-powered-by"), null, path);
    assert.match(headers.get("cache-control"), /no-cache/, path);
  }
  for (const path of ["/api/v1/scenarios", "/api/v1/sessions"]) {
    const { headers } = await fetch(SITE + path);
    assert.equal(headers.get("cache-control"), "no-store", path);
    assert.match(headers.get("content-security-policy"), /default-src 'none'/, path);
  }

  at("2 No page needs anything that its policy refuses, and axe finds nothing");
  for (const path of PAGES) {
    await page.goto(SITE + path);
    await page.until(`!document.querySelector("[aria-busy=true]")`, `${path} to settle`);
    await accessible(path);
    clean(path);
  }

  at("3 The same for a plan, its graph, a dialog and the print view");
  await page.goto(`${SITE}/demo`);
  await page.click("Load this case");
  await page.see("Is this right?");
  await accessible("confirmation");
  await page.click("This is right, make my plan");
  await planShown();
  // They wait for the list of documents. axe leaves out what is disabled.
  await page.until(
    `(() => { const all = [...document.querySelectorAll("[aria-labelledby=update] button")]; return all.length && all.every((e) => !e.disabled); })()`,
    "the buttons for changes",
  );
  await accessible("plan");
  await page.click("Save this case", "main");
  await page.see("What is stored on the server");
  await accessible("save dialog");
  await page.shot("70-save-terms", false);
  await page.click("Save this case", "[role=dialog]");
  await page.see("Kept until");
  for (const tab of ["Checklist", "Timeline", "Alternatives", "History", "Graph"]) {
    await page.click(tab, "[role=tablist]");
    await accessible(tab);
  }
  await page.until(`Boolean(document.querySelector(".react-flow__node"))`, "the graph");
  await accessible("graph");
  await page.goto(`${SITE}/plan/print`);
  await page.see("Print or save as PDF");
  await accessible("print view");
  await page.size(390, 844);
  await page.goto(`${SITE}/cases`);
  await page.see("Under way");
  await accessible("cases on a phone");
  await page.size(1360, 900);
  clean("plan");
  const mine = await page.evaluate("document.querySelector('[data-case]').dataset.case");

  at("4 A script that got into the page does not run");
  const attempts = {
    "written into the page": `const s = document.createElement("script"); s.textContent = "window.stolen = true"; document.body.append(s)`,
    "of another website": `const s = document.createElement("script"); s.src = "${EVIL}/code.js"; document.body.append(s)`,
    "in an attribute": `document.body.insertAdjacentHTML("beforeend", "<img src=x onerror='window.stolen = true'>")`,
    "in a frame": `document.body.insertAdjacentHTML("beforeend", "<iframe src='${EVIL}'></iframe>")`,
    "that moves the base address": `document.head.insertAdjacentHTML("beforeend", "<base href='${EVIL}/'>")`,
  };
  for (const [how, code] of Object.entries(attempts)) {
    await page.evaluate(`(() => { ${code} })()`);
    await new Promise((resolve) => setTimeout(resolve, 300));
    assert.equal(await page.evaluate("window.stolen ?? null"), null, how);
    assert.match(refusals().join("\n"), /Content Security Policy/, how);
  }
  assert.equal(
    await page.evaluate("document.baseURI.startsWith(location.origin)"),
    true,
  );

  at("5 It cannot send anything to another website, either");
  const sent = await page.evaluate(
    `fetch("${EVIL}/", { method: "POST", body: "x", mode: "no-cors" }).then(() => "sent", () => "refused")`,
  );
  assert.equal(sent, "refused");
  refusals();

  at("6 Another website cannot show, read, change or create anything");
  const before = await order("count");
  await page.goto(EVIL);
  await page.evaluate(
    `document.body.insertAdjacentHTML("beforeend", "<iframe src='${SITE}/cases'></iframe>")`,
  );
  await new Promise((resolve) => setTimeout(resolve, 1000));
  assert.match(refusals().join("\n"), /frame|Framing/i);
  for (const base of [SITE, API]) {
    for (const [method, path] of [
      ["GET", "sessions"],
      ["GET", `sessions/${mine}`],
      ["POST", "sessions/key"],
      ["DELETE", `sessions/${mine}`],
      ["POST", `sessions/${mine}/plans`],
    ]) {
      const got = await page.evaluate(
        `fetch("${base}/api/v1/${path}", { method: "${method}", credentials: "include" }).then((r) => r.status, () => "refused")`,
      );
      assert.equal(got, "refused", `${method} ${base}/${path}`);
    }
    // Such a request arrives without asking first. The server has to refuse it by itself.
    await page.evaluate(
      `fetch("${base}/api/v1/sessions/key", { method: "POST", credentials: "include", mode: "no-cors", body: "{}" }).catch(() => {})`,
    );
  }
  await page.evaluate("document.forms[0].submit()");
  await page.see("not");
  assert.deepEqual(await order("count"), before);
  refusals();

  at("7 The case is still there for its own browser, and nobody else");
  await page.goto(`${SITE}/cases`);
  await page.see("Under way");
  for (const headers of [{}, { cookie: "deadlock_key=" + "A".repeat(43) }]) {
    for (const path of ["", "/history", "/plans/1"]) {
      const answer = await fetch(`${SITE}/api/v1/sessions/${mine}${path}`, { headers });
      assert.ok([401, 404].includes(answer.status), `${path} ${answer.status}`);
      assert.equal((await answer.text()).includes("plan_id"), false);
    }
  }
  clean("back at the site");

  at("8 Too many requests are refused in plain words, and nothing is lost");
  const scenario = await (await fetch(`${API}/api/v1/scenarios`)).json();
  const { id } = scenario.scenarios[0];
  const detail = await (await fetch(`${API}/api/v1/scenarios/${id}`)).json();
  const body = JSON.stringify({ case: detail.case });
  // Nobody asked this server to believe such a header, so all who send it share one limit.
  const ask = (from) =>
    fetch(`${API}/api/v1/plan`, {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-Forwarded-For": from },
      body,
    });
  let refused = null;
  for (let i = 0; i < 90 && !refused; i += 1) {
    const answer = await ask(`9.9.9.${i}`);
    if (answer.status === 429) refused = answer;
    else assert.equal(answer.status, 200, await answer.text());
  }
  assert.ok(refused, "no limit was reached");
  assert.ok(Number(refused.headers.get("retry-after")) >= 1);
  assert.equal((await refused.json()).error.code, "too_many_requests");

  at("   The same message in the app");
  await page.goto(`${SITE}/demo`);
  await page.answer(
    "/api/v1/plan",
    { error: { code: "too_many_requests", message: "Too many requests came from your connection. Wait 7 seconds, then try again.", details: [] } },
    429,
  );
  await page.click("Load this case");
  await page.see("Is this right?");
  await page.click("This is right, make my plan");
  await page.see("Wait 7 seconds");
  await accessible("refused request");
  await page.shot("71-too-many", false);
  await page.answer("/api/v1/plan", null);
  await order("restart");
  await page.click("This is right, make my plan");
  await planShown();
  assert.deepEqual(
    refusals().filter((error) => !/Failed to load resource/.test(error)),
    [],
  );
  console.log("\nEverything worked.");
} catch (error) {
  console.error(`\nFAILED at “${step}”\n${error.stack ?? error}`);
  console.error(page.errors.slice(0, 5));
  await page.shot("99-failed-security").catch(() => {});
  process.exitCode = 1;
} finally {
  await order("restart").catch(() => {}); // Gives the used-up requests back.
  await page.close();
  evil.close();
}
