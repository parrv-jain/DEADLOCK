/**
 * Walks through the whole demonstration in a real browser, against the running backend and
 * frontend. Start both first; see README.md. Screenshots go to e2e/screenshots.
 */
import assert from "node:assert/strict";
import { mkdirSync } from "node:fs";
import { fileURLToPath } from "node:url";

import { openBrowser } from "./browser.mjs";

const SITE = process.env.SITE_URL ?? "http://localhost:3000";
const shots = fileURLToPath(new URL("screenshots", import.meta.url));
mkdirSync(shots, { recursive: true });

const page = await openBrowser(shots);
let step = "start";
const at = (name) => {
  step = name;
  console.log(`- ${name}`);
};
/** The figures under the headline, for example "32 days, ₹2,300, 5". */
const figures = () =>
  page.evaluate(
    `[...document.querySelectorAll("section[aria-labelledby=overview] dl:first-of-type dd > span:first-child")].map((e) => e.innerText).join(", ")`,
  );
const changed = async (label) => {
  await page.see(`Done: ${label}`);
};
const noSidewaysScroll = async () =>
  assert.equal(
    await page.evaluate("document.documentElement.scrollWidth <= innerWidth"),
    true,
    "The page scrolls sideways",
  );

try {
  await page.size(1360, 900);

  at("1 Landing page");
  await page.goto(`${SITE}/`);
  await page.see("find your way back");
  await page.shot("01-landing");
  await page.click("Add the statement");
  await page.see("The loop is open");

  at("2 Load the flood demonstration");
  await page.click("Try Interactive Demo");
  await page.see("Load this case");
  await page.shot("02-demo");
  await page.click("Load this case");

  at("3 Check the answers");
  await page.see("Is this right?");
  await page.see("fictional");
  await page.shot("03-confirm");

  await page.click("Use my own case instead");
  await page.see("What happened?");
  assert.equal(await page.has("fictional"), false);
  await page.goto(`${SITE}/demo`);
  await page.click("Load this case");
  await page.see("Is this right?");

  at("4 Make the plan");
  await page.click("This is right, make my plan");
  await page.see("Do now");
  assert.equal(await figures(), "32 days, ₹2,300, 5");
  await page.shot("04-plan");
  await page.click("View requirements: Collect a birth record");
  await page.see("What you need");
  await page.shot("05-requirements", false);
  await page.press("Escape");
  await page.until(`!document.querySelector("[role=dialog]")`, "dialog to close");
  await page.click("View source: Collect a birth record");
  await page.see("Where this rule comes from");
  await page.click("Close");

  at("5 Dependency graph");
  await page.click("Graph");
  await page.until(
    `document.querySelectorAll(".react-flow__node").length > 5`,
    "graph nodes",
  );
  assert.equal(
    await page.evaluate(
      `getComputedStyle(document.querySelector(".react-flow")).backgroundColor`,
    ),
    "rgba(0, 0, 0, 0)",
    "The graph does not use the light theme",
  );
  await page.shot("06-graph-plan");
  await page.evaluate(`(() => {
    const select = document.querySelector("section[aria-labelledby=graph] select");
    Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype, "value").set.call(select, "all");
    select.dispatchEvent(new Event("change", { bubbles: true }));
  })()`);
  await page.until(
    `document.querySelectorAll(".react-flow__node").length > 30`,
    "the whole graph",
  );
  const overlaps = await page.evaluate(`(() => {
    const boxes = [...document.querySelectorAll(".react-flow__node")].map((e) => e.getBoundingClientRect());
    return boxes.flatMap((a, i) => boxes.slice(i + 1).filter((b) =>
      a.left < b.right - 1 && b.left < a.right - 1 && a.top < b.bottom - 1 && b.top < a.bottom - 1)).length;
  })()`);
  assert.equal(overlaps, 0, "Graph nodes overlap");
  await page.evaluate(
    `document.querySelector(".react-flow__node").focus({ preventScroll: true })`,
  );
  await page.press("Enter");
  await page.until(
    `Boolean(document.querySelector("[aria-label=Details]"))`,
    "details from the keyboard",
  );
  await page.shot("07-graph-all");

  at("6 Timeline");
  await page.click("Timeline");
  await page.see("from start to finish");
  await page.shot("08-timeline");

  at("7 Alternatives");
  await page.click("Alternatives");
  await page.see("plans to choose from");
  await page.shot("09-alternatives");

  at("8 The office refuses the express route");
  await page.click("Actions");
  await page.click("Office refused: Collect a birth record");
  await page.see("The office refused");
  await page.shot("10-refuse", false);
  await page.click("Refused, plan again");

  at("9 The new plan uses the other route");
  await changed("Refused: Collect a birth record");
  await page.see("New: Order a birth record by post");
  assert.equal(await figures(), "45 days, ₹1,850, 4");
  await page.shot("11-replanned");
  await page.click("Got it");

  at("10 A failed request keeps the plan");
  await page.click("Office refused: Replace the citizen card");
  await page.see("The office refused");
  await page.offline(true);
  await page.click("Refused, plan again");
  await page.see("cannot be reached");
  await page.offline(false);
  assert.equal(await figures(), "45 days, ₹1,850, 4");

  at("11 Refuse the citizen card: partial, but not a deadlock");
  await page.click("Refused, plan again");
  await changed("Refused: Replace the citizen card");
  await page.see("Something is missing");
  assert.equal(await page.has("Genuine deadlock"), false);
  await page.click("Got it");
  await page.shot("12-partial");

  at("12 Refuse the witness route: genuine deadlock");
  await page.click("The town hall refuses statements from neighbours");
  await changed("The town hall refuses statements");
  await page.see("Genuine deadlock: Examplia address letter");
  await page.see("Genuine deadlock");
  await page.see("Stuck in the same loop");
  await page.see("Waiting for a deadlock");
  await page.click("Got it");
  await page.shot("13-deadlock");
  await page.click("Graph");
  await page.until(
    `document.querySelectorAll(".react-flow__node").length > 30`,
    "the whole graph",
  );
  await page.shot("14-graph-deadlock");

  at("13 Another piece of evidence makes it possible again");
  await page.click("Actions");
  await page.click("I have this: Examplia bank booklet");
  await changed("Now available: Examplia bank booklet");
  await page.shot("15-unlocked");
  await page.click("Got it");
  await page.see("Everything can be recovered");
  assert.equal(await page.has("Genuine deadlock"), false);

  at("14 Mark a step as recovered, and keep the plan after a reload");
  await page.click("Mark as recovered: Examplia loss report");
  await page.click("Recovered, update my plan");
  await changed("Recovered: Examplia loss report");
  await page.click("Got it");
  const kept = await figures();
  await page.goto(`${SITE}/plan`);
  await page.see("Do now");
  assert.equal(await figures(), kept);
  await page.click("History");
  await page.see("How your plan changed");
  await page.shot("16-history");
  await page.click("Alternatives");
  await page.click("Lowest cost");
  await page.click("Make a new plan");
  await changed("New preference: Lowest cost");
  await page.click("I found or received something");
  await page.see("What do you have now?");
  await page.press("Escape");
  await page.until(`!document.querySelector("[role=dialog]")`, "dialog to close");

  at("15 Phone size");
  await page.size(390, 844);
  for (const [path, name, text] of [
    ["", "landing", "find your way back"],
    ["demo", "demo", "Load this case"],
    ["plan", "plan", "Do now"],
    ["rules", "rules", "real routes is verified"],
  ]) {
    await page.goto(`${SITE}/${path}`);
    await page.see(text);
    await noSidewaysScroll();
    await page.shot(`mobile-${name}`);
  }
  await page.goto(`${SITE}/plan`);
  await page.see("Do now");
  await page.click("Timeline");
  await page.see("from start to finish");
  await noSidewaysScroll();
  await page.shot("mobile-timeline");
  await page.click("Graph");
  await page.until(
    `document.querySelectorAll(".react-flow__node").length > 5`,
    "graph nodes",
  );
  await noSidewaysScroll();
  await page.shot("mobile-graph");
  await page.size(1360, 900);

  at("16 Start over, then the real rules by hand");
  await page.click("Start over");
  await page.click("Delete and start over");
  await page.see("What happened?");
  assert.equal(await page.has("Demonstration:"), false);
  // Already chosen where only demonstrations may be described, or without AI.
  await page.click("Enter Details Manually");
  await page.click("Continue");
  await page.see("Choose what happened");
  await page.click("Theft");
  await page.shot("17-wizard-happened");
  await page.click("Continue");
  await page.see("What do you still have?");
  await page.shot("18-wizard-have");
  await page.click("Continue");
  await page.see("What do you need to recover?");
  await page.click("Continue");
  await page.see("Choose at least one document");
  await page.evaluate(
    `[...document.querySelectorAll("main input[type=checkbox]")].filter((e) => e.checkVisibility() && !e.disabled).slice(0, 2).forEach((e) => e.click())`,
  );
  await page.shot("19-wizard-goals");
  await page.click("Continue");
  await page.see("What matters most to you?");
  await page.click("Balanced");
  await page.click("Continue");
  await page.see("Is this right?");
  await page.click("This is right, make my plan");
  await page.see("Your recovery plan");
  await page.see("On hold");
  await page.see("Unverified leads");
  assert.equal(await page.has("Do now"), false);
  await page.shot("20-real-rules");

  at("17 Rules page and unknown address");
  await page.goto(`${SITE}/rules`);
  await page.see("real routes is verified yet");
  await page.shot("21-rules");
  await page.goto(`${SITE}/nowhere`);
  await page.see("This page does not exist");

  at("18 Every demonstration can be loaded and planned");
  await page.goto(`${SITE}/demo`);
  await page.see("Load this case");
  const titles = await page.evaluate(
    `[...document.querySelectorAll("section[aria-labelledby=others] button")].map((e) => e.getAttribute("aria-label")).filter((name) => name?.startsWith("Load "))`,
  );
  assert.ok(titles.length > 1);
  for (const title of titles) {
    await page.goto(`${SITE}/demo`);
    await page.click(title);
    await page.click("This is right, make my plan");
    await page.see("Your recovery plan");
    await page.see(title.slice(5));
  }

  at("19 No script errors");
  assert.deepEqual(
    // Opening an unknown address is reported by the browser as an error of its own.
    page.errors.filter((error) => !error.includes("404")),
    [],
  );
  console.log("Passed.");
} catch (error) {
  await page.shot("failure").catch(() => {});
  console.error(`Failed at “${step}”: ${error.message}`);
  if (page.errors.length) console.error("Script errors:", page.errors);
  process.exitCode = 1;
} finally {
  await page.close();
}
