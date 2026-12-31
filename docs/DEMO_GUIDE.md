# Demo guide

A demonstration of 3 to 5 minutes that always gives the same result, and the code to show with it. For the people who present or record it, and for judges who want to try it themselves.

Everything here uses the **fictional** case "Flood in Examplia". Do not enter a real person's situation.

## Before you start

- [ ] Open https://deadlock-lac-six.vercel.app/demo **five minutes earlier** and wait until the cases appear. The planning service sleeps after 15 minutes without a visitor and needs about a minute.
- [ ] Load any case, make a plan and save it once, then delete it. This wakes the database too.
- [ ] Use a new browser window, about 1360 pixels wide, with zoom at 100%. Close other tabs and notifications.
- [ ] Open the source files of the [code walkthrough](#code-walkthrough) in the editor. Close `.env` files, terminals and dashboards of the hosts: they can show secrets.

## The demonstration

| Time | Do | Say | You should see |
|---|---|---|---|
| 0:00 | Start page. Select **Add the statement** | "A flood takes all your papers. Each one needs another that is gone too. That is a deadlock. One more piece of evidence can open it." | The loop turns from locked to open |
| 0:25 | **Explore a demo**, then **Describe it in your own words**. Choose an example text, for instance Hinglish, and **Analyse My Situation** | "Gemini reads the story. It only suggests, and it has to quote the words. A person checks everything. It never makes the plan." | "Check what we understood", with a quote beside each suggestion |
| 0:55 | **Demo** in the menu, **Load this case**, then **This is right, make my plan** | "Now the engine plans. No AI from here on." | 32 days, ₹2,300, 5 visits, "Proven best" |
| 1:15 | Tab **Graph** | "Any one route is enough, but a route needs all of its requirements. There is a loop here, and it is not a deadlock, because one way leads in." | The dependency graph and the note about loops |
| 1:30 | Tab **Alternatives** | "The same goals, planned for time, cost or visits. The solver proves each one." | Fastest 32 days; cheapest 45 days, ₹1,850, 4 visits |
| 1:45 | Tab **Actions**. On the birth record choose **Office refused**, then **Refused, plan again** | "An office says no. One event, a new plan, and what changed." | 45 days, ₹1,850, 4 visits. Out: express counter. New: by post |
| 2:05 | **Got it**. Refuse the citizen card in the same way, then **Got it** | "Now something is missing. That is not a deadlock, and we say so." | "Something is missing" |
| 2:20 | Under **What if**, choose **The town hall refuses statements from neighbours**, then **Got it** | "Now the last way in is closed. This one is genuine." | "Genuine deadlock", 1 of 5 goals within reach |
| 2:35 | Under On hold, choose **I have this** beside the bank booklet | "The engine finds the smallest thing that would help. The booklet turns up, and everything opens." | "Everything can be recovered": 33 days, ₹1,650, 2 visits |
| 2:50 | **Save this case** and confirm. Open **My cases** | "Saved without an account. The browser holds a key, the server only its hash." | The case in the list |
| 3:05 | **Rules** in the menu | "Real rules need an official source and a person who checked it. 2 of 35 have that today. The others are shown as leads, never as a plan." | Rules with status and sources |
| 3:20 | The editor | [Code walkthrough](#code-walkthrough) | |
| 4:40 | Start page | "Lost your documents. Not your way forward." | |

**For 3 minutes:** leave out the graph, the alternatives and My cases, and show only files 2, 3 and 4 of the code walkthrough.

The figures are the same every time, except for the AI: its suggestions can differ a little. That is why the case is loaded again afterwards.

## Code walkthrough

About 80 seconds. Show files 1 to 7 in this order. The sentence is the point to make.

| | File and function | Point |
|---|---|---|
| 1 | [aadhaar.yaml](../rules/aadhaar.yaml) and [`why_excluded`](../backend/app/engine/eligibility.py#L40) | A rule is data with a source, a date and the name of the person who checked it. Anything unverified is left out here |
| 2 | [`reach`](../backend/app/engine/reachability.py#L31) and [`requirements_met`](../backend/app/engine/reachability.py#L22) | Start with what is held, use every open route, repeat until nothing changes. All groups (AND), at least *k* of each |
| 3 | [`find_deadlocks`](../backend/app/engine/deadlock.py#L69) | A loop is a deadlock only if it stays shut with everything outside it available |
| 4 | [`find_unlock_options`](../backend/app/engine/deadlock.py#L97) | Every single item, then pairs, then sets of three. The first size that works is the smallest |
| 5 | [`select_routes`](../backend/app/engine/optimizer.py#L77) and [`_add_route`](../backend/app/engine/optimizer.py#L218) | The CP-SAT model. Its constraints are written out at the top of the file. One worker and a fixed seed: same input, same plan |
| 6 | [`check_plan`](../backend/app/engine/plan_check.py#L65) | A second program checks every plan and trusts nothing from the solver |
| 7 | [`Assistant.extract`](../backend/app/services/extraction.py#L86) | The order counts: fictional cases only, numbers removed, then Gemini, then its answer is checked |

If there is time, or a judge asks:

| Question | Show |
|---|---|
| How does replanning work? | [`apply_event`](../backend/app/services/events.py#L41), [`_replan`](../backend/app/services/planning.py#L104), [`compare_plans`](../backend/app/engine/compare.py#L105) |
| How does it all come together? | [`make_plan`](../backend/app/engine/planner.py#L65), [`analyse`](../backend/app/engine/analysis.py#L54) |
| How is the graph built and drawn? | [`build_graph`](../backend/app/engine/graph.py#L56), [`layoutGraph`](../frontend/lib/graph-layout.ts#L13), [`GraphPanel`](../frontend/components/graph/graph-panel.tsx#L166) |
| How do you know that plans are right? | [test_random_plans.py](../backend/tests/test_random_plans.py): random cases against a simple reference that tries everything |
| How are numbers removed before Gemini? | [`redact`](../backend/app/extraction/redaction.py#L41) |
| How is the backend protected? | [`OnlyThroughWebsite`](../backend/app/api/website.py#L22), [`passOn`](../frontend/lib/api/hosted.ts#L49) |

## If something goes wrong

| Problem | Do |
|---|---|
| "The planning service is starting" stays | Wait up to three minutes. It continues by itself |
| Saving fails | Try once more: the database may have been asleep. Planning does not need it |
| AI does not answer | Say that the checklist does the same without AI, and load the case |
| No internet | Run it on the computer: [LOCAL_SETUP.md](LOCAL_SETUP.md). Without a database everything but saving works |

For a video, record each part on its own and keep the live site awake in between.

## More to show

- **An application under way.** Choose **I have applied** on a card under Do Now. The plan counts only what is left. Say that nobody knows how long it takes, and the plan says "at least".
- **Checklist and paper.** The **Checklist** tab shows what to bring to each office. **Print or save as PDF** puts it on paper.
- **Several documents on one day.** Four steps in order on the first day, a card after 3 days, and its digital copy on the day it arrives. Let the phone shop refuse, and everything moves by 4 days.
- **History.** Every plan of a saved case, and what changed.
- **A genuine deadlock.** The smallest one: two documents that need each other.

All pictures of this guide's screens are in [images/](images).
