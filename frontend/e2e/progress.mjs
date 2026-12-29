/**
 * Recovery management in real browsers: apply, follow, receive, get refused, stop, print, and
 * come back later. All cases are fictional.
 *
 * It needs the stack of saved.mjs, and must not run at the same time as that walkthrough:
 *   backend:   python -m tests.saved_cases_stack
 *   frontend:  a build with NEXT_PUBLIC_API_URL=http://127.0.0.1:8100, on port 3100
 */
import assert from "node:assert/strict";
import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from "node:fs";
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

/** Days, fees and visits left, as shown at the top. */
const figures = () =>
  page.evaluate(
    `[...document.querySelectorAll("section[aria-labelledby=overview] dl:first-of-type dd > span:first-child")].filter((e) => e.checkVisibility()).map((e) => e.innerText)`,
  );
const planShown = () =>
  page.until(
    `document.querySelector("section[aria-labelledby=overview]")?.checkVisibility()`,
    "the plan",
  );
/** The checklist as the page shows it: route -> status. A route used before comes twice, past last. */
const statuses = () =>
  page.evaluate(
    `Object.fromEntries([...document.querySelectorAll("[data-route]")].filter((e) => e.checkVisibility()).reverse().map((e) => [e.dataset.route, e.dataset.status]))`,
  );
const buttons = () =>
  page.evaluate(
    `[...document.querySelectorAll("button[aria-label]")].filter((e) => e.checkVisibility()).map((e) => e.getAttribute("aria-label"))`,
  );
const entry = (route) => `[data-route="${route}"]`;
const textOf = (selector) =>
  page.evaluate(
    `[...document.querySelectorAll(${JSON.stringify(selector)})].find((e) => e.checkVisibility())?.innerText ?? ""`,
  );
const noSidewaysScroll = async (where) =>
  assert.equal(
    await page.evaluate("document.documentElement.scrollWidth <= innerWidth"),
    true,
    `${where} scrolls sideways`,
  );
const load = async (name) => {
  await page.goto(`${SITE}/demo`);
  await page.click(name);
  await page.click("This is right, make my plan");
  await planShown();
};
const save = async () => {
  await page.click("Save this case", "main");
  await page.see("which applications are in progress and since when");
  await page.click("Save this case", "[role=dialog]");
  await page.see("Kept until");
};
/** The browser reports refused requests in its console. Here they are the point. */
const expected = (error) => /Failed to load resource/.test(error);

try {
  await order("empty");
  await page.size(1360, 900);

  at("1-4 Start a fictional case, confirm it, get a plan, save it");
  await load("Load this case");
  assert.deepEqual(await figures(), ["32 days", "₹2,300", "5"]);
  await save();

  at("5 The checklist: one thing to do now, the rest waits");
  await page.click("Checklist");
  assert.deepEqual(await statuses(), {
    loss_report_online: "ready",
    birth_record_express: "upcoming",
    citizen_card_interview: "upcoming",
    bank_booklet_reissue: "upcoming",
    address_letter_from_bank: "upcoming",
    travel_permit_replacement: "upcoming",
  });
  await page.shot("60-checklist");

  at("6 What to prepare for a later step");
  await page.click("What to prepare", entry("citizen_card_interview"));
  const prepare = await textOf(`${entry("citizen_card_interview")} [data-preparation]`);
  assert.match(prepare, /Proof of birth/);
  assert.match(prepare, /From step 2/);
  assert.match(prepare, /1 still to get/);
  await page.click("Other ways to get it", entry("citizen_card_interview"));
  await page.see("It needs the document that it is meant to replace");

  at("7 Start an application. Only what is ready can be started");
  assert.deepEqual(
    (await buttons()).filter((name) => name.startsWith("I have applied")),
    ["I have applied: Report the loss online"],
  );
  await page.click("I have applied: Report the loss online");
  await page.see("How much longer will it take?");
  await page.click("Applied, update my plan");
  await page.see("Done: Applied");

  at("8 Applied is not received: nothing that needs it can start");
  const running = await statuses();
  assert.equal(running.loss_report_online, "in_progress");
  assert.equal(running.birth_record_express, "upcoming");
  assert.equal(
    (await buttons()).some((name) => name.startsWith("I have applied")),
    false,
  );
  assert.match(
    await textOf(entry("loss_report_online")),
    /Expected in 1 day.*by an estimate\. Not a promise/s,
  );
  await page.shot("61-in-progress");

  at("9 Update the progress: the office says five days, then nobody knows");
  await page.click("Update progress: Report the loss online");
  await page.click("I was told");
  await page.see("Say how many days are left");
  await page.type("Days left", "5");
  await page.shot("62-update-progress", false);
  await page.click("Save and update my plan");
  await page.see("as you reported");
  assert.deepEqual(await figures(), ["36 days", "₹2,300", "5"]);
  await page.click("Update progress: Report the loss online");
  await page.click("Nobody can say");
  await page.click("Save and update my plan");
  await page.see("Nobody knows how much longer it takes");
  assert.deepEqual(await figures(), ["At least 31 days", "₹2,300", "5"]);
  await page.click("Timeline");
  await page.see("At least 31 days from today");
  await page.see("Not before day");
  await page.shot("63-timeline-open");
  await page.click("Graph");
  await page.see("Applied for, not here yet");
  await page.click("Checklist");

  at("10 Replan while it is in progress: the application stays");
  await page.click("Alternatives");
  await page.click("Lowest cost");
  await page.click("Make a new plan");
  await page.see("Done: New preference");
  await page.click("Checklist");
  const cheaper = await statuses();
  assert.equal(cheaper.loss_report_online, "in_progress");
  await page.click("Alternatives");
  await page.click("Fastest recovery");
  await page.click("Make a new plan");
  await page.see("Done: New preference: Fastest");

  at("12-13 It arrives, and the next step can start");
  await page.click("Checklist");
  await page.click("I have received it: Examplia loss report");
  await page.click("Recovered, update my plan");
  await page.see("Done: Recovered");
  const after = await statuses();
  assert.equal(after.loss_report_online, "completed");
  assert.equal(after.birth_record_express, "ready");
  assert.deepEqual(await figures(), ["31 days", "₹2,300", "5"]);

  at("11 A fee that is paid and a visit that is made are not counted again");
  await page.click("I have applied: Collect a birth record at the express counter");
  await page.click("Yes", "[role=dialog]");
  await page.type("How much", "500");
  await page.type("Office visits made", "1");
  await page.click("Applied, update my plan");
  await page.see("Fee paid: ₹500");
  assert.deepEqual(await figures(), ["31 days", "₹1,800", "4"]);
  await page.shot("64-paid-once");

  at("   Close the browser in the middle of it, and come back");
  await page.close();
  page = await openBrowser(shots, profile);
  await page.size(1360, 900);
  await page.goto(`${SITE}/cases`);
  await page.see("1 application in progress");
  await page.shot("65-my-cases");
  await page.click("Continue");
  await planShown();
  assert.deepEqual(await figures(), ["31 days", "₹1,800", "4"]);
  await page.see("Fee paid: ₹500");

  at("14-15 The office refuses it, and another way takes over");
  await page.click("Office refused: Collect a birth record at the express counter");
  await page.see("Leave empty to use what you reported");
  await page.click("Refused, plan again");
  await page.see("Your plan has changed");
  await page.click("Checklist");
  const refused = await statuses();
  assert.equal(refused.birth_record_express, "refused");
  assert.equal(refused.birth_record_by_post, "ready");
  assert.match(
    await textOf(entry("birth_record_express")),
    /₹500.*1 visit/s, // What it cost comes from the report.
  );
  await page.see("Already behind you");
  await page.shot("66-refused");

  at("   A wrong click is undone, and giving up is remembered");
  await page.click("I have applied: Order a birth record by post");
  await page.click("Applied, update my plan");
  await page.see("Done: Applied");
  await page.click("Stop or undo: Order a birth record by post");
  await page.click("I never applied");
  await page.click("Update my plan");
  await page.see("Done: Not applied after all");
  assert.equal((await statuses()).birth_record_by_post, "ready");
  await page.click("I have applied: Order a birth record by post");
  await page.click("Applied, update my plan");
  await page.see("Done: Applied");
  await page.click("Stop or undo: Order a birth record by post");
  await page.click("I have given this application up");
  await page.click("Update my plan");
  await page.see("Done: Stopped");
  await page.see("Refused or stopped (2)");
  assert.equal((await buttons()).includes("I have applied: Order a birth record by post"), true);
  // It stays in progress for the rest of this walkthrough.
  await page.click("I have applied: Order a birth record by post");
  await page.click("Yes", "[role=dialog]");
  await page.click("Applied, update my plan");
  await page.see("Done: Applied");
  const final = await figures();

  at("16 Every plan so far is in the history");
  await page.click("History");
  await page.see("Applied: Report the loss online");
  await page.see("Progress: Report the loss online");
  await page.see("Stopped: Order a birth record by post");
  await page.see("Not applied after all");
  await page.see("At least 31 days");
  await page.shot("67-history");
  await page.click("View plan 2");
  await page.see("This is history. Do not follow it");
  await page.see("In progress");
  await page.click("Back to the history");

  at("17 Print it, and save it as a PDF");
  await page.click("Print or save as PDF");
  await page.see("Printed on");
  const id = await page.evaluate(
    `JSON.parse(sessionStorage.getItem("deadlock.session.v1")).session.saved.id`,
  );
  const paper = await textOf("[data-printable]");
  for (const text of [
    "Recovery plan",
    "The rules are fictional",
    "What you want to recover",
    "In progress",
    "Upcoming",
    "Completed",
    "Refused or stopped",
    "What to prepare",
    "Fictional rule",
    "What this rests on",
    "Offices make the final decision",
  ]) {
    assert.ok(paper.includes(text), text);
  }
  const { cookies } = await page.send("Network.getCookies");
  const key = cookies.find((cookie) => cookie.name === "deadlock_key").value;
  // The pages visited before are still there, but hidden, and they never reach the paper.
  const printed = await page.evaluate(
    `document.querySelector("[data-printable]").outerHTML + location.href + document.title`,
  );
  for (const secret of [id, key]) assert.equal(printed.includes(secret), false);
  await page.evaluate("window.print = () => { window.printed = true; }");
  await page.click("Print or save as PDF", "main");
  assert.equal(await page.evaluate("window.printed"), true);
  await page.send("Emulation.setEmulatedMedia", { media: "print" });
  const visible = (selector) =>
    page.evaluate(
      `[...document.querySelectorAll(${JSON.stringify(selector)})].some((e) => e.checkVisibility())`,
    );
  for (const selector of ["body > header", "body > footer", "main button"]) {
    assert.equal(await visible(selector), false, `${selector} on paper`);
  }
  await page.shot("68-print");
  await page.send("Emulation.setEmulatedMedia", { media: "" });
  const { data } = await page.send("Page.printToPDF", { preferCSSPageSize: true });
  const pdf = Buffer.from(data, "base64");
  assert.equal(pdf.subarray(0, 5).toString(), "%PDF-");
  assert.ok(pdf.length > 20_000);
  writeFileSync(join(shots, "plan.pdf"), pdf);
  await page.click("Back to my plan");
  await planShown();

  at("18-20 Close the browser, come back, and the progress is intact");
  await page.close();
  page = await openBrowser(shots, profile);
  await page.size(1360, 900);
  await page.goto(`${SITE}/cases`);
  await page.click("Continue");
  await planShown();
  assert.deepEqual(await figures(), final);
  await page.click("Checklist");
  const resumed = await statuses();
  assert.equal(resumed.birth_record_by_post, "in_progress");
  assert.equal(resumed.loss_report_online, "completed");

  at("21 Another browser can neither open nor print it");
  stranger = await openBrowser(shots);
  await stranger.goto(`${SITE}/plan/print`);
  await stranger.see("You have no plan yet");
  const reply = await stranger.evaluate(
    `fetch("/api/v1/sessions/${id}").then((r) => r.status)`,
  );
  assert.equal(reply, 401);

  at("22 Two tabs: progress from elsewhere is not overwritten");
  const other = await page.evaluate(`(async () => {
    const at = "/api/v1/sessions/${id}";
    const saved = await (await fetch(at)).json();
    return (await fetch(at + "/events", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        event: { type: "item_recovered", item: "EX_BIRTH_RECORD", route: "birth_record_by_post" },
        based_on: saved.plan.version,
        request_id: crypto.randomUUID(),
      }),
    })).status;
  })()`);
  assert.equal(other, 200);
  await page.click("Update progress: Order a birth record by post");
  await page.click("Nobody can say");
  await page.click("Save and update my plan");
  await page.see("Your last change was not saved");
  await page.click("Load the newest version");
  await page.until(
    `[...document.querySelectorAll('[data-route=birth_record_by_post]')].some((e) => e.dataset.status === "completed")`,
    "the newest state",
  );

  at("23 Without the database nothing is lost, and nothing pretends to be saved");
  await order("database-off");
  await page.click("I have applied: Replace the citizen card after an interview");
  await page.click("Applied, update my plan");
  await page.see("cannot be reached right now");
  await page.see("Your current plan is unchanged");
  await order("database-on");
  await page.click("Applied, update my plan");
  await page.see("Done: Applied");
  const once = await page.evaluate(
    `fetch("/api/v1/sessions/${id}").then((r) => r.json()).then((r) => r.case.in_progress.length)`,
  );
  assert.equal(once, 1);

  at("24 A second case, without saving it: steps of one day");
  await page.click("Start another case");
  await page.see("What happened?");
  await load("Load Several documents on one day");
  await page.click("Checklist");
  await page.see("result at once");
  const [first] = (await buttons()).filter((name) => name.startsWith("I have applied"));
  await page.click(first);
  await page.click("Applied, update my plan");
  await page.see("Done: Applied");
  await page.see("Expected today");
  await page.evaluate("location.reload()");
  await planShown();
  await page.see("In progress"); // This tab remembers it. Nothing is on the server.
  assert.equal((await order("count")).recovery_sessions, 1);

  at("25 A genuine deadlock: nothing to start, and what to ask");
  await load("Load A genuine deadlock");
  await page.click("Checklist");
  await page.see("Genuine deadlock");
  await page.see("accepts other evidence");
  await page.see("Not part of your plan");
  assert.equal(
    (await buttons()).some((name) => name.startsWith("I have applied")),
    false,
  );
  await page.shot("69-deadlock-guidance");
  await page.click("Print or save as PDF");
  await page.see("This is not a plan");
  await page.see("Blocked: not part of the plan");

  at("   Every demonstration has a checklist that matches its plan, also on paper");
  const { scenarios } = await (await fetch(`${API}/api/v1/scenarios`)).json();
  assert.equal(scenarios.length, 10);
  for (const scenario of scenarios) {
    await load(scenario.id === "flood" ? "Load this case" : `Load ${scenario.title}`);
    const { result, checklist } = await page.evaluate(
      `JSON.parse(sessionStorage.getItem("deadlock.session.v1")).session.response`,
    );
    const steps = result.plan?.steps.length ?? 0;
    await page.click("Checklist");
    assert.equal(Object.keys(await statuses()).length, steps, scenario.id);
    const blocked = await page.evaluate(
      `[...document.querySelectorAll("[data-blocked]")].filter((e) => e.checkVisibility()).length`,
    );
    assert.equal(blocked, checklist.blocked.length, scenario.id);
    if (scenario.id === "two_deadlocks") assert.ok(steps > 0 && blocked > 0); // Partial.
    await page.goto(`${SITE}/plan/print`);
    await page.see("Printed on");
    await page.see("The rules are fictional");
    assert.equal(await page.has("This is not a plan"), steps === 0, scenario.id);
  }

  at("26 Real rules that nobody has verified: leads, never steps");
  await page.goto(`${SITE}/demo`);
  await page.click("Load", "section[aria-labelledby=real-rules]");
  await page.click("This is right, make my plan");
  await planShown();
  await page.click("Checklist");
  assert.deepEqual(await statuses(), {});
  await page.see("No verified rule yet");
  await page.click("Ways we looked at");
  await page.see("Unverified lead");
  const links = await page.evaluate(
    `[...document.querySelectorAll("[data-blocked] a")].filter((e) => e.checkVisibility()).map((e) => [e.protocol, e.target, e.rel])`,
  );
  assert.ok(links.length > 0);
  for (const link of links) {
    assert.deepEqual(link, ["https:", "_blank", "noreferrer noopener"]);
  }
  await page.shot("70-leads");
  await page.click("Print or save as PDF");
  await page.see("This is not a plan");
  await page.see("Real rules, coverage not complete");
  await page.see("Belongs to an unverified lead");
  await page.shot("71-print-leads");

  at("27 On a phone, and with the keyboard");
  await page.size(360, 780);
  await noSidewaysScroll("The page to print");
  await load("Load this case");
  await page.click("Checklist");
  await noSidewaysScroll("The checklist");
  await page.click("I have applied: Report the loss online");
  await page.see("How much longer will it take?");
  await noSidewaysScroll("The form");
  await page.shot("72-phone-form", false);
  await page.press("Escape");
  await page.until(
    `document.activeElement?.getAttribute("aria-label") === "I have applied: Report the loss online"`,
    "the focus to return",
  );
  await page.press("Enter");
  await page.see("How much longer will it take?");
  await page.click("Applied, update my plan");
  await page.see("Done: Applied");
  await page.click("Actions");
  await noSidewaysScroll("The actions");
  await page.shot("73-phone-actions");

  assert.deepEqual(page.errors.filter((error) => !expected(error)), []);
  console.log("Recovery management works.");
} catch (error) {
  console.error(`Failed at: ${step}`);
  await page.shot("failed-progress").catch(() => {});
  throw error;
} finally {
  await order("database-on").catch(() => {});
  await stranger?.close();
  await page.close();
  rmSync(profile, { recursive: true, force: true, maxRetries: 10, retryDelay: 200 });
}
