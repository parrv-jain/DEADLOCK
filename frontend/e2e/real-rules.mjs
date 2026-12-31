/**
 * The real rules in a real browser, with invented people.
 *
 * By default against the normal backend, where only the rules that the owner approved enter a plan.
 *
 * With TEST_APPROVAL=1 against `uvicorn --factory tests.approved:server`, which treats the rules
 * that await review as approved. That is TEST ONLY: it shows that planning works with real rules,
 * and says nothing about whether they are right. The script checks which backend it talks to.
 */
import assert from "node:assert/strict";
import { mkdirSync } from "node:fs";
import { fileURLToPath } from "node:url";

import { openBrowser } from "./browser.mjs";

const SITE = process.env.SITE_URL ?? "http://localhost:3000";
const APPROVED = process.env.TEST_APPROVAL === "1";
const shots = fileURLToPath(new URL("screenshots", import.meta.url));
mkdirSync(shots, { recursive: true });

const page = await openBrowser(shots);
let step = "start";
const at = (name) => {
  step = name;
  console.log(`- ${name}`);
};
const EXAMPLES = `[...document.querySelectorAll("section[aria-labelledby=real-rules] button")]`;
const open = async (title) => {
  await page.goto(`${SITE}/demo`);
  await page.see("Invented people, real rules");
  await page.until(`${EXAMPLES}.length > 0`, "the example cases");
  await page.click(`Load ${title}`);
  await page.see("Is this right?");
  assert.equal(await page.has("Demonstration:"), false, "Real rules look fictional");
  await page.click("This is right, make my plan");
  await page.see("Your recovery plan");
};
const rulesAreThere = () =>
  page.until(`document.querySelectorAll("main details").length > 0`, "the rules");
const noSidewaysScroll = async () =>
  assert.equal(
    await page.evaluate("document.documentElement.scrollWidth <= innerWidth"),
    true,
    "The page scrolls sideways",
  );
const nothingWasRead = async () =>
  assert.equal(
    await page.evaluate(
      `performance.getEntriesByType("resource").filter((e) => /\\/extract$/.test(e.name)).length`,
    ),
    0,
    "A description was sent",
  );

async function withoutApproval() {
  at("2 Approved rules make a plan, all others stay leads");
  await page.goto(`${SITE}/demo`);
  await page.until(`${EXAMPLES}.length > 0`, "the example cases");
  await page.shot("real-01-examples");
  const titles = await page.evaluate(
    `${EXAMPLES}.map((e) => e.getAttribute("aria-label").slice(5))`,
  );
  assert.ok(titles.length >= 7);
  for (const title of titles) {
    await open(title);
    await page.see("On hold");
    // Two rules are approved, and only this person has all that they need.
    const planned = title === "Fire, but scans survived online";
    assert.equal(await page.has("Do now"), planned, `${title}: wrong plan`);
    if (planned) {
      await page.see("Part of it can be recovered");
      await page.see("Download the e-Aadhaar");
      await page.see("Order an Aadhaar PVC card");
      await page.shot("real-05-partial-plan");
    }
    await nothingWasRead();
  }
  await open("Flood, with only a phone left");
  await page.see("Unverified leads");
  await page.see("Nobody has confirmed these");
  await page.shot("real-02-leads");

  at("3 The rules page filters, and keeps the ruled out routes apart");
  await page.goto(`${SITE}/rules`);
  await page.see("real routes verified so far");
  await page.see("Looks like a way, but is not");
  await page.see("DEADLOCK is not a government service");
  await page.shot("real-03-rules");
  await page.choose("Status", "Awaiting human review");
  await page.until(
    `document.querySelectorAll("main details").length === 8`,
    "the 8 rules that await review",
  );
  assert.equal(await page.has("Looks like a way, but is not"), false);
  await page.choose("Document", "Aadhaar printout from a centre");
  await page.click("Get your Aadhaar printed at a centre, with a fingerprint or iris scan");
  await page.see("Points the reviewer should confirm");
  await page.see("Not checked by a person yet");
  await page.shot("real-04-rule");
  await page.choose("Document", "Driving licence");
  await page.see("No route matches");
}

async function withTestApproval() {
  at("2 A flood victim with only a phone gets part of a plan");
  await open("Flood, with only a phone left");
  await page.see("Do now");
  await page.see("On hold");
  await page.see("Order an Aadhaar PVC card");
  await page.shot("approved-01-partial");
  await page.click("Timeline");
  await page.see("from start to finish");
  await page.see("result at once"); // UIDAI calls the e-Aadhaar download instant.
  await page.shot("approved-02-timeline");

  at("3 The office refuses, and the plan changes");
  await open("Bag stolen on the metro");
  await page.see("Do now");
  await page.click("Alternatives");
  await page.see("One plan is best on everything we compared");
  await page.shot("approved-03-alternatives");
  await page.click("Actions");
  await page.click("Office refused: Find a lost Aadhaar number by calling 1947");
  await page.click("Refused, plan again");
  await page.see("Done: Refused");
  await page.see("Get your Aadhaar printed at a centre");
  await page.shot("approved-04-replanned");
  await nothingWasRead();
}

try {
  await page.size(1360, 900);
  at("1 Which rules does this backend use?");
  await page.goto(`${SITE}/rules`);
  await rulesAreThere();
  assert.equal(
    await page.has("TEST ONLY"),
    APPROVED,
    "This backend is not the one that the script expects. See the top of this file.",
  );
  await (APPROVED ? withTestApproval() : withoutApproval());

  at("4 Phone size");
  await page.size(390, 844);
  for (const [path, name, text] of [
    ["rules", "rules", "DEADLOCK is not a government service"],
    ["demo", "examples", "Flood, with only a phone left"],
    ["plan", "plan", "Your recovery plan"],
  ]) {
    await page.goto(`${SITE}/${path}`);
    await page.see(text);
    await noSidewaysScroll();
    await page.shot(`${APPROVED ? "approved" : "real"}-mobile-${name}`);
  }

  at("5 No script errors");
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
