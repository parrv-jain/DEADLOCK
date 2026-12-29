/**
 * Results that come on the same day, in a real browser: order, marks, totals, replanning.
 * Uses the fictional demonstration "Several documents on one day". Start both servers first.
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
const figures = () =>
  page.evaluate(
    `[...document.querySelectorAll("section[aria-labelledby=overview] dl:first-of-type dd > span:first-child")].map((e) => e.innerText).join(", ")`,
  );
/** Each row of the timeline: its text, and the mark as drawn on the screen. */
const rows = () =>
  page.evaluate(`[...document.querySelectorAll("section[aria-labelledby=timeline] ol > li")].map((li) => {
    const mark = li.querySelector("[data-mark]");
    const box = mark.getBoundingClientRect();
    const track = mark.parentElement.getBoundingClientRect();
    return {
      text: li.innerText.replace(/\\s+/g, " ").trim(),
      mark: mark.dataset.mark,
      from: (box.left + (mark.dataset.mark === "days" ? 0 : box.width / 2) - track.left) / track.width,
      width: box.width / track.width,
      pixels: box.width,
      color: getComputedStyle(mark).backgroundColor,
      inside: box.left >= track.left - 4 && box.right <= track.right + 4,
    };
  })`);
const everyMarkIsVisible = (found) => {
  for (const row of found) {
    assert.ok(row.pixels >= 6, `Too small to see: ${row.text}`);
    assert.notEqual(row.color, "rgba(0, 0, 0, 0)", `No colour: ${row.text}`);
    assert.ok(row.inside, `Outside the timeline: ${row.text}`);
  }
};
const noSidewaysScroll = async () =>
  assert.equal(
    await page.evaluate("document.documentElement.scrollWidth <= innerWidth"),
    true,
    "The page scrolls sideways",
  );

try {
  await page.size(1360, 900);

  at("1 Load the fictional case");
  await page.goto(`${SITE}/demo`);
  await page.click("Load Several documents on one day");
  await page.see("Is this right?");
  await page.click("This is right, make my plan");
  await page.see("Do now");
  assert.equal(await figures(), "3 days, ₹1,000, 3");

  at("2 Only the first step can be done now");
  assert.equal(await page.has("Mark as recovered"), true);
  assert.equal(
    await page.evaluate(
      `[...document.querySelectorAll("button")].filter((b) => b.innerText.trim() === "Mark as recovered" && b.checkVisibility()).length`,
    ),
    1,
  );
  await page.see("First: step 1, then this on the same day");
  await page.see("First: steps 3 and 4, then this on the same day");
  await page.shot("same-day-01-actions");

  at("3 The timeline shows order and marks");
  await page.click("Timeline");
  await page.see("3 days from start to finish");
  await page.see("Result at once");
  const drawn = await rows();
  everyMarkIsVisible(drawn);
  assert.deepEqual(
    drawn.map(({ mark }) => mark),
    ["at-once", "at-once", "at-once", "at-once", "days", "at-once"],
  );
  assert.match(drawn[0].text, /^1 Examplia phone number Right away, result at once Needs no other step/);
  assert.match(drawn[1].text, /Same day, result at once After: Examplia phone number/);
  assert.match(drawn[2].text, /At the same time as step 4/);
  assert.match(drawn[3].text, /At the same time as step 3/);
  assert.match(drawn[4].text, /Same day to day 3, 3 days/);
  assert.match(drawn[5].text, /Day 3, result at once/);
  // Drawn to scale: the card takes the whole width, the last mark stands at its end.
  assert.ok(drawn[4].width > 0.97, `The card is ${drawn[4].width} wide`);
  assert.ok(drawn[0].from < 0.05 && drawn[5].from > 0.95);
  assert.equal(await page.has("0 days"), false);
  await page.shot("same-day-02-timeline");

  at("4 The graph shows the same steps");
  await page.click("Graph");
  await page.until(`document.querySelectorAll(".react-flow__node").length > 5`, "graph nodes");
  const graph = await page.evaluate(
    `document.querySelector(".react-flow").innerText.replace(/\\s+/g, " ")`,
  );
  for (const title of [
    "Get your number back at a phone shop",
    "Open your digital identity with a code",
    "Download your birth record",
    "Download your proof of address",
    "Replace the citizen card at the express counter",
    "Add the new card to your phone",
  ]) {
    assert.ok(graph.includes(title), `Not in the graph: ${title}`);
  }
  assert.equal(graph.includes("with your digital birth record"), false, "The circle is shown as part of the plan");
  await page.shot("same-day-03-graph");

  at("5 Alternatives");
  await page.click("Alternatives");
  await page.see("2 plans to choose from");
  await page.see("13 days slower, Rs 800 cheaper and 3 visits fewer");

  at("6 Mark an immediate step as recovered");
  await page.click("Actions");
  await page.click("Mark as recovered: Examplia phone number");
  await page.click("Recovered, update my plan");
  await page.see("Done: Recovered: Examplia phone number");
  await page.see("day 0 as before, but earlier that day");
  assert.equal(await figures(), "3 days, ₹900, 2");
  await page.see("₹100, 1 visit");
  await page.shot("same-day-04-recovered");
  await page.click("Got it");
  await page.see("Mark as recovered");
  assert.equal(
    await page.evaluate(`Boolean(document.querySelector('[aria-label="Mark as recovered: Examplia digital identity"]'))`),
    true,
    "The next step is not offered",
  );

  at("7 A refusal of the only way in is a deadlock, although nothing in it takes time");
  await page.click("Office refused: Open your digital identity with a code");
  await page.click("Refused, plan again");
  await page.see("Genuine deadlock");
  await page.shot("same-day-05-deadlock");

  at("8 A plan that takes no days at all, on a phone");
  await page.goto(`${SITE}/demo`);
  await page.click("Load Several documents on one day");
  await page.see("Is this right?");
  await page.click("This is right, make my plan");
  await page.see("Do now");
  await page.click("Only the downloads are needed now");
  await page.see("Done: Only the downloads are needed now");
  await page.click("Got it");
  assert.equal(await figures(), "Same day, ₹100, 1");
  await page.size(390, 844);
  await noSidewaysScroll();
  await page.shot("same-day-06-phone-actions");
  await page.click("Timeline");
  await page.see("All on the same day, from start to finish");
  const short = await rows();
  assert.equal(short.length, 4);
  everyMarkIsVisible(short);
  await noSidewaysScroll();
  await page.shot("same-day-07-phone-timeline");

  at("9 The phone shop refuses: everything moves to day 4");
  await page.size(1360, 900);
  await page.click("Actions");
  await page.click("Office refused: Get your number back at a phone shop");
  await page.click("Refused, plan again");
  await page.see("New: Order a new SIM card by post");
  assert.equal(await figures(), "4 days, ₹0, 0");
  await page.click("Got it");
  await page.click("Timeline");
  const later = await rows();
  everyMarkIsVisible(later);
  assert.deepEqual(later.map(({ mark }) => mark), ["days", "at-once", "at-once", "at-once"]);
  await page.shot("same-day-08-refused");

  at("10 No script errors");
  assert.deepEqual(page.errors, []);
  console.log("Passed.");
} catch (error) {
  await page.shot("failure").catch(() => {});
  console.error(`Failed at “${step}”: ${error.message}`);
  if (page.errors.length) console.error("Script errors:", page.errors);
  process.exitCode = 1;
} finally {
  await page.close();
}
