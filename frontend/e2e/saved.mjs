/**
 * Saved cases in real browsers: save, close, come back, replan, history, restart, a stranger,
 * two tabs, no database, expiry, deletion. All cases are fictional.
 *
 * It restarts the backend and cuts off the database, so it needs a stack of its own:
 *   backend:   python -m tests.saved_cases_stack
 *   frontend:  a build with NEXT_PUBLIC_API_URL=http://127.0.0.1:8100, on port 3100
 */
import assert from "node:assert/strict";
import { mkdirSync, mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { fileURLToPath } from "node:url";

import { openBrowser } from "./browser.mjs";

const SITE = process.env.SITE_URL ?? "http://localhost:3100";
const ORDERS = process.env.STACK_ORDERS ?? "http://127.0.0.1:8101";
const API = process.env.API_URL ?? "http://127.0.0.1:8100";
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

const profile = mkdtempSync(join(tmpdir(), "deadlock-e2e-kept-"));
let page = await openBrowser(shots, profile);
let stranger = null;

const figures = () =>
  page.evaluate(
    `[...document.querySelectorAll("section[aria-labelledby=overview] [data-figures] dd > span:first-child")].filter((e) => e.checkVisibility()).map((e) => e.innerText).join(", ")`,
  );
/** Not its title, because the button “Working out your recovery plan” has the same words. */
const planShown = (browser = page) =>
  browser.until(
    `document.querySelector("section[aria-labelledby=overview]")?.checkVisibility()`,
    "the plan",
  );
const savedShown = async () => {
  await planShown();
  await page.see("Kept until");
};
const cards = (browser = page) =>
  browser.evaluate(
    `[...document.querySelectorAll("[data-case]")].filter((e) => e.checkVisibility()).map((e) => e.innerText)`,
  );
const noSidewaysScroll = async (where) =>
  assert.equal(
    await page.evaluate("document.documentElement.scrollWidth <= innerWidth"),
    true,
    `${where} scrolls sideways`,
  );
/** What another tab of the same browser would do. The page itself does not notice. */
const elsewhere = (path, method = "GET", body = null, browser = page) =>
  browser.evaluate(`fetch("/api/v1/sessions${path}", {
    method: "${method}",
    headers: { "Content-Type": "application/json" },
    ${body ? `body: ${JSON.stringify(JSON.stringify(body))},` : ""}
  }).then(async (r) => ({ status: r.status, body: await r.json().catch(() => null) }))`);
const openCases = async (browser = page) => {
  await browser.goto(`${SITE}/cases`);
  await browser.see("My recovery cases");
  await browser.until(
    `!document.body.innerText.includes("Looking for your saved cases")`,
    "the list to arrive",
  );
};
const load = async (name) => {
  await page.goto(`${SITE}/demo`);
  await page.click(name);
  await page.see("Is this right?");
  await page.click("This is right, make my plan");
  await planShown();
};
const save = async () => {
  await page.click("Save this case", "main");
  await page.see("What is stored on the server");
  await page.click("Save this case", "[role=dialog]");
  await savedShown();
};
/** The browser reports refused requests in its console. Here they are the point. */
const expected = (error) => /Failed to load resource/.test(error);

try {
  await order("empty");
  await page.size(1360, 900);

  at("1 Open the app, nothing is saved");
  await page.goto(`${SITE}/`);
  await page.click("Open my saved cases");
  await page.see("You have no saved cases in this browser");
  await page.shot("40-no-cases");

  at("2-4 Start a fictional case, confirm it, get a plan");
  await load("Load this case");
  const first = await figures();
  await page.see("This plan is only in this browser tab");
  assert.deepEqual((await order("count")).recovery_sessions, 0);

  at("5 Save it, after reading what is stored");
  await page.click("Save this case", "main");
  await page.see("nobody can open the case again");
  await page.see("30 days after you last used it");
  await page.shot("41-save", false);
  assert.equal((await order("count")).recovery_sessions, 0);
  await page.click("Not now");
  await save();
  assert.equal((await order("count")).recovery_sessions, 1);
  assert.equal(await figures(), first);
  await page.shot("42-saved");

  at("   The key is out of reach for scripts");
  const { cookies } = await page.send("Network.getCookies");
  const key = cookies.find((cookie) => cookie.name === "deadlock_key");
  assert.deepEqual(
    [key.httpOnly, key.sameSite, key.path, key.session],
    [true, "Strict", "/", false],
  );
  const readable = await page.evaluate(
    "document.cookie + JSON.stringify(localStorage) + JSON.stringify(sessionStorage) + location.href",
  );
  assert.equal(readable.includes(key.value), false);

  at("6 It appears under My cases");
  await page.click("My cases");
  await page.see("Under way");
  assert.equal((await cards()).length, 1);
  await page.shot("43-my-cases");
  const id = await page.evaluate("document.querySelector('[data-case]').dataset.case");

  at("7 Close the browser and open it again");
  await page.close();
  page = await openBrowser(shots, profile);
  await page.size(1360, 900);
  await page.goto(`${SITE}/`);
  assert.equal(await page.evaluate("sessionStorage.length <= 1"), true);
  await page.click("My cases");
  await page.see("Under way");

  at("8-9 Resume: the plan is as it was, without any question");
  await page.click("Continue");
  await savedShown();
  assert.equal(await figures(), first);

  at("10-11 An office refuses, and the revised plan is saved");
  await page.click("Office refused: Collect a birth record");
  await page.click("Refused, plan again");
  await page.see("Your plan has changed");
  const second = await figures();
  assert.notEqual(second, first);
  assert.deepEqual(await order("count"), {
    session_owners: 1,
    recovery_sessions: 1,
    case_revisions: 2,
    plans: 2,
    replanning_events: 1,
  });

  at("12 The plan before is in the history");
  await page.click("History");
  await page.see("Plan 2: Refused");
  await page.see("Plan 1: First saved plan");
  await page.shot("44-history");
  await page.click("View plan 1");
  await page.see("Earlier plan 1");
  await page.see("This is history. Do not follow it");
  await page.see("From this plan to your current one");
  await page.shot("45-earlier-plan");
  assert.equal(await figures(), second); // Looking back changed nothing.
  await page.click("Back to the history");

  at("13-14 A document is recovered, and the progress shows it");
  await page.click("Actions");
  await page.click("Mark as recovered");
  await page.type("Paid", "120");
  await page.type("Visits", "2");
  await page.click("Recovered, update my plan");
  await page.see("Done: Recovered");
  await page.see("Already behind you");
  await page.see("₹120");
  const third = await figures();

  at("15-17 The backend restarts, and everything is still there");
  await order("restart");
  await page.goto(`${SITE}/cases`);
  await page.see("2 applications behind you");
  await page.click("Back to this case");
  await savedShown();
  assert.equal(await figures(), third);
  await page.close();
  page = await openBrowser(shots, profile);
  await page.size(1360, 900);
  await openCases();
  await page.click("Continue");
  await planShown();
  assert.equal(await figures(), third);
  await page.see("₹120");
  await page.click("History");
  await page.see("Plan 3: Recovered");
  await page.see("Plan 1: First saved plan");

  at("18-19 Another browser gets nowhere");
  stranger = await openBrowser(shots);
  await openCases(stranger);
  await stranger.see("You have no saved cases in this browser");
  for (const [path, method, body] of [
    [`/${id}`, "GET"],
    [`/${id}/history`, "GET"],
    [`/${id}/plans/1`, "GET"],
    [`/${id}/plans`, "POST"],
    [`/${id}`, "DELETE"],
  ]) {
    const { status } = await elsewhere(path, method, body, stranger);
    assert.equal(status, 401, `${method} ${path}`);
  }
  // Also with a key of its own.
  const own = await (await fetch(`${API}/api/v1/scenarios/deadlock`)).json();
  const theirs = await elsewhere(
    "",
    "POST",
    {
      case: own.case,
      preferences: own.preferences,
      request_id: crypto.randomUUID(),
    },
    stranger,
  );
  assert.equal(theirs.status, 201);
  for (const method of ["GET", "DELETE"]) {
    const reply = await elsewhere(`/${id}`, method, null, stranger);
    assert.equal(reply.status, 404);
    assert.equal(reply.body.error.code, "saved_case_not_found");
  }
  assert.equal((await cards(stranger)).length, 0);

  at("   Another website cannot use the cookie");
  const foreign = await fetch(`${SITE}/api/v1/sessions/${id}`, {
    method: "DELETE",
    headers: { Origin: "https://evil.example", Cookie: `deadlock_key=${key.value}` },
  });
  assert.equal(foreign.status, 403);

  at("20 Two tabs: a change from elsewhere is not overwritten");
  await page.click("Actions");
  const current = (await elsewhere(`/${id}`)).body;
  const other = await elsewhere(`/${id}/events`, "POST", {
    event: { type: "preferences_changed", preferences: { objective: "cheapest" } },
    based_on: current.plan.version,
    request_id: crypto.randomUUID(),
  });
  assert.equal(other.status, 200);
  await page.click("Office refused");
  await page.click("Refused, plan again");
  await page.see("Your last change was not saved");
  await page.shot("46-conflict");
  assert.equal((await order("count")).replanning_events, 3);
  await page.click("Load the newest version");
  await page.see("Lowest cost");
  assert.equal(await page.has("Your last change was not saved"), false);

  at("21 Change the answers of the saved case");
  await page.click("Check my answers");
  await page.see("You are changing a saved case");
  await page.click("Leave it as it was");
  await planShown();
  await page.click("Check my answers");
  await page.click("Back");
  await page.click("Fastest recovery");
  await page.click("Continue");
  await page.see("Is this right?");
  await page.shot("47-editing");
  await page.click("This is right, save and plan again");
  await page.see("Done: Changed your answers");
  await page.click("History");
  await page.see("You changed your answers");

  at("22 Without the database: demonstrations work, saved cases say what is wrong");
  await page.click("Actions");
  await order("database-off");
  await page.click("Office refused");
  await page.click("Refused, plan again");
  await page.see("cannot be reached right now");
  await page.see("Your current plan is unchanged");
  await page.shot("48-no-database", false);
  await page.press("Escape");
  const before = await figures();
  await page.goto(`${SITE}/plan`);
  await page.see("Copy in this tab");
  assert.equal(await figures(), before);
  await page.shot("49-copy-in-tab");
  await openCases();
  await page.see("They are not lost");
  assert.equal(await page.has("You have no saved cases"), false);
  await stranger.goto(`${SITE}/demo`);
  await stranger.click("Load this case");
  await stranger.click("This is right, make my plan");
  await planShown(stranger);
  await stranger.click("Save this case", "main");
  await stranger.see("Nothing was saved. Your plan stays in this tab");
  await order("database-on");
  await stranger.click("Try again");
  await stranger.see("What is stored on the server");
  await page.click("Try again");
  await page.see("2 applications behind you");

  at("   The same while the backend is down");
  await order("stop");
  if (process.env.NEXT_PUBLIC_API_MAY_SLEEP === "true") {
    // As on free hosting: the page waits for the start, and goes on without a click.
    await page.goto(`${SITE}/cases`);
    await page.see("The planning service is starting", 20);
    await order("restart");
  } else {
    await openCases();
    await page.see("They are not lost", 40);
    await order("restart");
    await page.click("Try again");
  }
  await page.see("2 applications behind you", 30);

  at("23 Another, independent case with results of the same day");
  await page.click("Back to this case");
  await savedShown();
  await page.click("Start another case");
  await page.see("What happened?");
  await load("Load Several documents on one day");
  await save();
  await page.click("Timeline");
  const marks = `[...document.querySelectorAll("[data-mark=at-once]")].filter((e) => e.checkVisibility()).length`;
  const immediate = await page.evaluate(marks);
  assert.ok(immediate > 0);
  const sameDay = await figures();
  await openCases();
  assert.equal((await cards()).length, 2);
  await page.click("Back to this case");
  await savedShown();
  await page.click("Timeline");
  assert.equal(await page.evaluate(marks), immediate);
  assert.equal(await figures(), sameDay);
  await openCases();
  await page.evaluate("sessionStorage.clear()");
  await openCases();
  await page.click("Continue", `[data-case="${id}"]`);
  await planShown();
  assert.equal(await figures(), before);

  at("24 All demonstrations can be saved and opened again");
  const { scenarios } = await (await fetch(`${API}/api/v1/scenarios`)).json();
  assert.equal(scenarios.length, 10);
  for (const scenario of scenarios) {
    await page.goto(`${SITE}/demo`);
    await page.click(
      scenario.id === "flood" ? "Load this case" : `Load ${scenario.title}`,
    );
    await page.click("This is right, make my plan");
    await planShown();
    const shown = await page.evaluate(
      `document.querySelector("section[aria-labelledby=overview]").innerText`,
    );
    await save();
    await page.evaluate("sessionStorage.clear()");
    await openCases();
    await page.click("Continue"); // The one that was saved last comes first.
    await planShown();
    await savedShown();
    assert.equal(
      await page.evaluate(
        `document.querySelector("section[aria-labelledby=overview]").innerText`,
      ),
      shown,
      scenario.id,
    );
  }

  at("25 A real case waits for verified rules");
  await page.goto(`${SITE}/demo`);
  await page.see("Invented people, real rules");
  await page.click("Load", "section[aria-labelledby=real-rules]");
  await page.click("This is right, make my plan");
  await page.see("Real rules, coverage not complete");
  await save();
  assert.equal(await page.has("Do not follow it"), false);
  await openCases();
  await page.see("On hold");
  await page.see("After:");
  // TEST ONLY, in the memory of this stack: nobody has approved the real rules.
  await order("restart-with-test-approval");
  await page.click("Back to this case");
  await page.see("This plan is out of date. Do not follow it.");
  await page.shot("50-out-of-date");
  await page.click("Make a new plan");
  await page.see("Done: Made a new plan");
  assert.equal(await page.has("Do not follow it"), false);
  await order("restart");
  await page.goto(`${SITE}/plan`);
  await page.see("May not be used any more");
  await page.click("Make a new plan");
  await page.see("Done: Made a new plan");
  await page.click("History");
  await page.see("Plan 3: Planned again with newer rules");

  at("26 On a phone");
  await page.size(360, 780);
  for (const [path, text] of [
    ["/plan", "Kept until"],
    ["/cases", "My recovery cases"],
  ]) {
    await page.goto(`${SITE}${path}`);
    await page.see(text);
    await noSidewaysScroll(path);
  }
  await page.see("Under way");
  await page.shot("51-phone-cases", false);
  await page.click("Continue", `[data-case="${id}"]`);
  await planShown();
  await page.click("History");
  await page.see("Plan 1: First saved plan");
  await noSidewaysScroll("The history");
  await page.shot("52-phone-history");
  await page.click("View plan 1");
  await page.see("Earlier plan 1");
  await noSidewaysScroll("An earlier plan");
  await page.size(1360, 900);

  at("27 Delete a case, for good");
  await page.goto(`${SITE}/plan`);
  await page.click("Delete this case");
  await page.see("Delete this case for good?");
  await page.shot("53-delete", false);
  await page.click("Keep it");
  assert.equal((await elsewhere(`/${id}`)).status, 200);
  await page.click("Delete this case");
  await page.click("Delete for good");
  await page.see("My recovery cases");
  await page.until(`!document.querySelector('[data-case="${id}"]')`, "the case to be gone");
  assert.equal((await elsewhere(`/${id}`)).status, 404);
  await page.goto(`${SITE}/plan`);
  await page.see("You have no plan yet");

  at("28 After a month without a visit everything has expired");
  await openCases();
  await page.click("Continue");
  await savedShown();
  await order("a-month-passes");
  await page.goto(`${SITE}/plan`);
  await page.see("This saved case can no longer be opened");
  await page.shot("54-expired");
  await openCases();
  await page.see("You have no saved cases in this browser");
  await page.goto(`${SITE}/plan`);
  await page.click("Go on without saving");
  await page.see("This plan is only in this browser tab");
  await save(); // With a new key.
  const renewed = (await page.send("Network.getCookies")).cookies.find(
    (cookie) => cookie.name === "deadlock_key",
  );
  assert.notEqual(renewed.value, key.value);

  at("29 With the last case the key goes, too");
  await page.click("Delete this case");
  await page.click("Delete for good");
  await page.see("You have no saved cases in this browser");
  const left = (await page.send("Network.getCookies")).cookies;
  assert.equal(left.some((cookie) => cookie.name === "deadlock_key"), false);

  const errors = [...page.errors, ...stranger.errors].filter((e) => !expected(e));
  assert.deepEqual(errors, []);
  console.log("\nEverything worked.");
} catch (error) {
  console.error(`\nFAILED at “${step}”\n${error.stack ?? error}`);
  await page.shot("99-failed").catch(() => {});
  process.exitCode = 1;
} finally {
  await page.close();
  await stranger?.close();
  rmSync(profile, { recursive: true, force: true, maxRetries: 10, retryDelay: 200 });
}
