/**
 * From a description to a plan that is refused and made again, in a real browser.
 *
 * The AI's answer is the recorded example, so no AI service is needed. With AI_LIVE=1 the real
 * one answers instead: that takes a key in backend/.env and sends one request. Its answer varies,
 * so a failure in steps 4 to 7 can also mean that it understood the story differently.
 */
import assert from "node:assert/strict";
import { mkdirSync, readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";

import { openBrowser } from "./browser.mjs";

const SITE = process.env.SITE_URL ?? "http://localhost:3000";
const LIVE = process.env.AI_LIVE === "1";
const shots = fileURLToPath(new URL("screenshots", import.meta.url));
mkdirSync(shots, { recursive: true });
const recorded = JSON.parse(
  readFileSync(
    new URL("../../backend/app/api/response_examples.json", import.meta.url),
    "utf8",
  ),
).extract;
// The text belongs to the recorded answer: see DESCRIPTION in backend/app/api/examples.py.
const STORY =
  "A flood destroyed my citizen card and my birth record. My neighbour signed a statement for me. I need a new citizen card as soon as possible.";
const status = (available) => ({
  enabled: true,
  configured: available,
  available,
  real_cases: false,
  manual_entry: true,
  provider: "Google Gemini",
  max_description_characters: 2000,
  languages: ["en", "hi", "hinglish"],
});
const failure = (code, message) => ({ error: { code, message, details: [] } });

const page = await openBrowser(shots);
let step = "start";
const at = (name) => {
  step = name;
  console.log(`- ${name}`);
};
const noSidewaysScroll = async () =>
  assert.equal(
    await page.evaluate("document.documentElement.scrollWidth <= innerWidth"),
    true,
    "The page scrolls sideways",
  );
const stored = () => page.evaluate("JSON.stringify({ ...sessionStorage, ...localStorage })");
const planned = () =>
  page.evaluate(
    `performance.getEntriesByType("resource").filter((e) => /\\/api\\/v1\\/(plan|analyse|replan)$/.test(e.name)).length`,
  );
const storyField = () =>
  page.evaluate(
    `[...document.querySelectorAll("textarea")].find((e) => e.checkVisibility())?.value`,
  );

try {
  await page.size(1360, 900);
  if (!LIVE) await page.answer("/ai/status", status(true));

  at("1 Landing page, then the demonstration in own words");
  await page.goto(`${SITE}/`);
  await page.see("find your way back");
  // Works only once the page is interactive.
  await page.click("Add the statement");
  await page.see("The loop is open");
  await page.click("Try Interactive Demo");
  await page.click("Describe it in your own words");
  await page.see("How do you want to start?");
  await page.see("fictional");
  await page.see("not invented by AI");
  await page.see("external AI service");
  await page.see("Write an invented story only");
  await page.shot("ai-01-describe");

  at("2 Examples and the warning about numbers");
  for (const [language, words] of [
    ["हिन्दी", "बाढ़"],
    ["Hinglish", "Baadh"],
    ["English", "The flood"],
  ]) {
    await page.click(`Use the example in ${language}`);
    assert.ok((await storyField()).startsWith(words));
  }
  await page.type("An invented situation", "My number is 1234 5678 9012");
  await page.see("Please delete it");
  await page.type("An invented situation", STORY);
  assert.equal(await page.has("Please delete it"), false);

  if (!LIVE) {
    at("3 A failure keeps the text");
    await page.answer(
      "/extract",
      failure("ai_timeout", "The AI service took too long to answer."),
      504,
    );
    await page.click("Analyse My Situation");
    await page.see("took too long to answer");
    assert.equal(await storyField(), STORY);
    await page.shot("ai-02-failure");
    await page.answer("/extract", recorded);
    await page.click("Try again");
  } else {
    at("3 Ask the real AI service");
    await page.click("Analyse My Situation");
  }

  at("4 The preview, with nothing planned");
  // The website itself waits 45 seconds for the AI service.
  await page.see("Check what we understood", LIVE ? 50 : undefined);
  await page.see("not answers yet");
  await page.see("My neighbour signed a statement");
  await page.until(
    `document.activeElement?.innerText === "Check what we understood"`,
    "focus on the new heading",
  );
  assert.equal(await planned(), 0);
  assert.doesNotMatch(await stored(), /neighbour|destroyed/i);
  await page.shot("ai-03-preview");
  await page.size(390, 844);
  await noSidewaysScroll();
  await page.shot("ai-mobile-preview");
  await page.size(1360, 900);

  at("5 Correct a suggestion, add a goal, answer a question");
  await page.choose("Add something else you still have", "Examplia loss report");
  await page.see("Your answer");
  await page.click("Examplia birth record");
  await page.click("Examplia bank booklet");
  await page.click("Yes");
  await page.shot("ai-04-corrected");
  await page.click("Use these details");

  at("6 The whole case once more");
  await page.see("Is this right?");
  await page.see("Demonstration: Flood in Examplia");
  await page.see("Signed statement from a neighbour");
  await page.see("Examplia loss report");
  assert.equal(await planned(), 0, "A plan was asked for before the confirmation");
  assert.doesNotMatch(await stored(), /signed a statement for me|destroyed/i);
  await page.shot("ai-05-confirm");

  at("7 The plan, graph, timeline and alternatives");
  await page.click("This is right, make my plan");
  await page.see("Do now");
  await page.see("Everything can be recovered");
  assert.equal(await planned(), 1);
  await page.shot("ai-06-plan");
  await page.click("Graph");
  await page.until(
    `document.querySelectorAll(".react-flow__node").length > 3`,
    "graph nodes",
  );
  await page.click("Timeline");
  await page.see("from start to finish");
  await page.click("Alternatives");
  await page.see("What matters most");
  await page.click("Actions");

  at("8 An office refuses, and the plan is made again");
  await page.click("Office refused: ");
  await page.see("The office refused");
  await page.click("Refused, plan again");
  await page.see("Done: Refused:");
  await page.shot("ai-07-replanned");
  await page.click("Got it");

  at("9 The own case never mixes with the demonstration");
  await page.click("Start over");
  await page.click("Delete and start over");
  await page.see("How do you want to start?");
  assert.equal(await page.has("Demonstration:"), false);
  await page.see("only open for the demonstration");
  await page.see("Where do you apply?");
  assert.equal(await storyField(), undefined, "A real case can be described");
  await page.shot("ai-08-own-case");

  at("10 Phone size");
  await page.size(390, 844);
  await noSidewaysScroll();
  await page.goto(`${SITE}/demo`);
  await page.click("Describe it in your own words");
  await page.see("An invented situation");
  assert.equal(await storyField(), "", "The last text is still there");
  await noSidewaysScroll();
  await page.shot("ai-mobile-describe");

  if (!LIVE) {
    at("11 Without AI everything can be entered manually");
    await page.answer("/ai/status", status(false));
    await page.goto(`${SITE}/start`);
    await page.see("AI help is not available right now");
    await noSidewaysScroll();
    // The demonstration fixes the kind of loss. The own case asks for it.
    await page.click("Use my own case instead");
    await page.click("Theft");
    await page.shot("ai-mobile-unavailable");
    await page.click("Continue");
    await page.see("What do you still have?");
    await page.goto(`${SITE}/demo`);
    await page.see("Load this case");
    assert.equal(await page.has("Describe it in your own words"), false);
    await page.click("Load this case");
    await page.click("This is right, make my plan");
    await page.see("Do now");
  }

  at("12 No script errors");
  assert.deepEqual(page.errors, []);
  console.log(LIVE ? "Passed with the real AI service." : "Passed.");
} catch (error) {
  await page.shot("ai-failure").catch(() => {});
  console.error(`Failed at “${step}”: ${error.message}`);
  if (page.errors.length) console.error("Script errors:", page.errors);
  process.exitCode = 1;
} finally {
  await page.close();
}
