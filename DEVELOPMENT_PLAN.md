# DEADLOCK: Development Plan

Rules and architecture are in [CLAUDE.md](CLAUDE.md). Each phase ends in something runnable and tested, and the next starts only on the user's instruction.

**Status:** Phases 0 to 3 complete. The stateless API (Phase 5), the web app (Phases 6 and 7), replanning (Phase 8) and AI extraction (Phase 9) work and are merged into `develop`. Verified rules (Phase 4): the research and a final review are done. Of 35 real rules, 2 are verified, 8 await verification by a person and 25 are drafts. Persistence (Phase 5): people can save a case, come back to it, replan it and look at earlier plans, without an account. Applications in progress, the checklist, the printed plan and guidance for blocked goals (Phase 8) work too. Hardening (Phase 11), automatic checks and the preparation of a server (Phase 12) are done. Phase 13 made the release candidate `v1.0.0-rc.1`, and Phase 14 makes `v1.0.0-rc.2` with the redesigned pages and the first verified rules. The app is [online](https://deadlock-lac-six.vercel.app/) at Vercel, Render and Neon (Phase 15). Phase 16 prepares the submission. Descriptions are limited to the fictional demonstrations until the AI provider's terms and billing have been reviewed. Next: presentation, video, the team's [contribution note](CONTRIBUTIONS.md), and the rules that still [await approval](docs/APPROVAL_PACKET.md).

**Priority now:** a complete, fully working application. Optional refinements come after that.

**Deadline: 29 December 2026.** The submission needs a GitHub repository, a live demo link and a demonstration video.

**Phase numbers:** the numbers in this file count. The Gemini integration was requested as "Phase 6" in conversation; it is Phase 9 here. Phase 6 is still the core UI.

## Order of work

The engine comes before the UI and the AI: it is the riskiest and most distinctive part, and it can be tested without either. Rule research can run in parallel from Phase 1, once the YAML format is fixed.

| Phase | Outcome | Depends on | Priority |
|---|---|---|---|
| 0. Setup | Both apps start on Windows | - | Must |
| 1. Rule model | Validated rule format and loader | 0 | Must |
| 2. Graph and deadlocks | Correct obtainable/blocked results | 1 | Must |
| 3. Optimiser | Best route through the graph | 2 | Must |
| 4. Verified rules | Real rules with official sources | 1 | Must |
| 5. Persistence and API | Cases and plans over HTTP | 3 | Must |
| 6. Core UI | Checklist, dashboard | 5 | Must |
| 7. Graph view | Interactive visualisation | 6 | Must |
| 8. Replanning | Recovered/refused changes the plan | 6 | Must |
| 9. AI extraction | Description to checklist | 6 | Must |
| 10. Demo polish | Reliable demo | all | Must |
| 11. Hardening | Fit for a public server, apart from the server itself | 5, 6, 9 | Must |
| 12. CI/CD | Automatic checks, and everything a server needs | 11 | Must |
| 13. Release | `main` and a tag that can be deployed | 12 | Must |

If time runs short, cut in this order: plan diff animation, route comparison, user-reported requirements, number of documents covered. Never cut source verification, user confirmation or the blocked reasons.

## Phase 0: Setup

- [x] Project moved to `C:\dev\deadlock` with its own Git repository
- [x] Python 3.12 and PostgreSQL 17 installed without admin rights
- [x] FastAPI skeleton with `/health`, config, Ruff, Pytest
- [x] Next.js skeleton with Tailwind and shadcn/ui
- [x] Database connection and Alembic baseline
- [x] `.gitignore`, `.env.example`, PowerShell scripts, README
- [x] GitHub repository with all five branches pushed: https://github.com/parrv-jain/DEADLOCK

**Done when:** one documented command starts both apps, the frontend shows backend health, and tests pass.

## Phase 1: Rule model

- [x] Pydantic models for items, routes, requirement groups and sources
- [x] Eligibility by age and yes/no facts; disaster relief as a goal that is not a document
- [x] YAML format and loader, with errors naming the file and field
- [x] Validation: unknown item IDs, impossible *k*, `verified` without source URL or date
- [x] `verified` also refused while a value is unknown or a question is open
- [x] Staleness check with a configurable limit, and one filter for plannable rules
- [x] Synthetic fixtures for engine tests, kept apart from official rules by the loader
- [x] Draft catalogue: 19 routes for 8 documents, police reports and disaster relief

Format and verification steps: [rules/README.md](rules/README.md). Scenarios: [backend/tests/fixtures/rules/README.md](backend/tests/fixtures/rules/README.md).

**Done when:** invalid rules are rejected with useful messages, and no rule can be `verified` without a source and date.

## Phase 2: Graph and deadlock detection

- [x] Build the AND/OR graph for a case, filtering by jurisdiction, eligibility and status
- [x] Reachability fixpoint, including *k*-of-*n* groups
- [x] Seven distinct blocked reasons
- [x] Cycle explanation using SCCs, with genuine deadlocks decided by reachability
- [x] Minimum missing prerequisites, by exact search limited to 3 items and 2,000 combinations; a goal that needs more is reported as "not found within the limit"
- [x] Serialisable analysis and graph, ready for the API and React Flow
- [x] Demo command: `python -m app.demo --tour`

How it works: [backend/app/engine/README.md](backend/app/engine/README.md).

Required tests: chain; alternative routes; *k*-of-*n*; pure two-item deadlock; cycle broken by another route; nested cycles; missing prerequisite; draft rule ignored; one item barred from filling two groups; several equally small prerequisite sets.

**Done when:** all tests pass, with small random graphs cross-checked against brute force.

## Phase 3: Optimiser

- [x] CP-SAT model: route choice, requirement satisfaction, start and finish times
- [x] Lexicographic objective over time, cost and visits, plus a balanced one with normalised weights
- [x] Deterministic settings, time limit, `OPTIMAL`/`FEASIBLE` status
- [x] Do Now, Do Next, On Hold assignment
- [x] Per-step explanation built from rule data, not from an LLM
- [x] Up to three different plans with calculated trade-offs
- [x] Labelled partial plans, with the reasons for blocked goals
- [x] Independent check of every plan before it is returned
- [x] Demo command: `python -m app.demo --plan-tour`
- [x] Results that come at once take 0 days, with an explicit order within the day and no circles: [design and proof](docs/SCHEDULING_PROPOSAL.md)
- [x] Random cases against a separate reference, deliberate mistakes in the code, and a benchmark against the version before

How it works: [backend/app/engine/README.md](backend/app/engine/README.md#plans).

First version counts visits per application. Combining errands at one office is a later improvement.

**Done when:** results match brute force on small cases, different preferences give different routes where they should, and repeated runs are identical.

## Phase 4: Verified rules

Candidate documents: Aadhaar, PAN, voter ID, driving licence, passport, birth certificate, bank passbook, ration card, and the police lost-document report. Start with 5 or 6 well-verified ones, for Delhi (NCT), using national rules where they apply. The target is 8 to 10.

- [x] Audit of the 19 drafts from Phase 1
- [x] Research on official pages, with quotes, contradictions and open questions: [report](docs/RULE_RESEARCH.md)
- [x] Statuses for rules that await review or were ruled out, with checks that evidence is complete
- [x] [Verification packet](docs/VERIFICATION_PACKET.md), generated from the rules
- [x] Rules page with evidence and filters, and example cases under the real rules
- [x] Final review of the 12 proposed rules: 2 can be approved (A), 8 need an official answer first (B), 2 driving licence rules are drafts again (C)
- [ ] The project owner decides on the 2 rules with grade A (not approved as of 29 December 2026)
- [ ] Official answers for the 8 rules with grade B: [questions to ask](docs/RULE_RESEARCH.md#questions-to-ask)
- [ ] The Transport Department settles the police report, address proof, time and visits for the driving licence
- [ ] Open questions of the other drafts, where an office can answer them

Known gaps: passport routes, banks other than SBI, boards other than CBSE, the Delhi Cantonment area, a current disaster relief scheme.

For each rule:

1. Find the official government page, not a blog or agent site.
2. Record the URL, the relevant wording, jurisdiction and date checked.
3. Encode requirements as written. Leave ambiguous rules as `draft`.
4. Mark fees and durations `official` or `estimate`.
5. Have a team member compare the YAML with the source before marking it `verified`.

**Done when:** every rule used in the demo is verified by a person, and the demo scenario is confirmed against those real rules. If the rules turn out to contain no true deadlock, change the scenario, not the rules.

## Phase 5: Persistence and API

The API comes first and keeps nothing, so the application works without a database. Persistence can follow without changing the planner.

- [x] Endpoints: health, documents, rules, scenarios, analyse, plan, replan
- [x] Structured errors, CORS, and limits on request size, solving time and parallel solving
- [x] Synthetic demonstration scenarios, with a flood story in the invented country Examplia
- [x] OpenAPI specification with examples, kept up to date by a test
- [x] Walkthrough against a running server: `python -m app.walkthrough`
- [x] TypeScript types generated from `backend/openapi.json` (with Phase 6)

Persistence:

- [x] Tables for sessions, case revisions, plans, alternatives, actions and events, with an Alembic migration
- [x] Plans store the exact rules they used, as a hashed copy of the YAML rules. This replaces the planned tables for items, rules and sources: rules are only read as a whole, and the files stay the source
- [x] A loaded plan says whether its case, rules and verifications are still current
- [x] Access only with a secret key
- [x] Tests on a disposable PostgreSQL database

Returning to a case, without an account:

- [x] One key per browser in an `HttpOnly` cookie, reached through the website's own address
- [x] Protected endpoints: list, save, open, edit, plan, record events, history, delete
- [x] Protection against other websites, strangers, lost updates and requests that are sent twice
- [x] My cases, save, continue, replan and delete in the web app
- [x] Expiry after 30 days without use, and a command that deletes expired cases
- [x] Walkthrough in real browsers with restarts, no database, two tabs and expiry
- [ ] With deployment: HTTPS, limits per address at the proxy, a daily run of the clean-up, backups that expire

Contract: [backend/app/api/README.md](backend/app/api/README.md). Database: [backend/app/db/README.md](backend/app/db/README.md).

**Done when:** the full flow without AI works from the API docs page, covered by integration tests.

## Phase 6: Core UI

- [x] Manual checklist: lost, still held, copies available, documents needed
- [x] Confirmation screen
- [x] Preference: fastest, cheapest, fewest visits or balanced
- [x] Do Now / Do Next / On Hold dashboard with office, fee, sources and dates
- [x] Deadlock panel: the loop, the reason, and what would break it
- [x] Loading, empty and error states; mobile layout
- [x] Landing page, demonstrations, timeline, comparison of alternatives, rules page
- [ ] Tried by someone unfamiliar with the project

**Done when:** someone unfamiliar with the project can get from checklist to first action unaided.

## Phase 7: Graph view

- [x] API graph mapped to React Flow nodes and edges with automatic layout
- [x] Clear distinction between AND groups and OR alternatives
- [x] State shown by icon and text as well as colour
- [x] Highlight the chosen route and any deadlock loop
- [x] Node details with requirements and source

**Done when:** the demo case is readable without manual rearranging.

## Phase 8: Dynamic replanning

- [x] Events: route refused, item recovered, item found, answer corrected, goals or preferences changed
- [x] Completed work preserved, and kept apart from remaining cost and time
- [x] Refused routes are never used again
- [x] Comparison of both plans with a plain summary of what changed and why
- [x] Applications in progress: handed in, progress, stopped, result. Planned with the time, fee and visits that are left
- [x] Unknown and overdue times stay unknown, and dates that rest on them are marked as a minimum
- [x] Personal checklist, with what to bring for each step, official pages and what to confirm first
- [x] Guidance for goals that are blocked, with unverified leads kept apart from instructions
- [x] Plan on paper or as a PDF, through the browser
- [x] Walkthrough in real browsers: applications, checklist, PDF, two tabs, second browser, no database
- [ ] Extra requirements reported by a user
- [x] Replanning in the UI
- [x] Stored event log and plan versions, in the backend
- [x] Stored history in the UI, with earlier plans and comparisons

**Done when:** a refusal yields a valid alternative or an explained deadlock, without altering shared rules or losing progress.

## Phase 9: AI extraction

- [x] Redaction of ID-like numbers, tested with spaced and hyphenated forms
- [x] LLM adapter configured by environment variables
- [x] Structured extraction with schema validation, and a quote from the text for every finding
- [x] Extracted facts pre-fill the existing checklist, with uncertain ones flagged
- [x] Description as a second way through the wizard, with a review before the usual confirmation
- [x] Fallback to the manual checklist on failure, timeout or missing key
- [x] Sample descriptions: vague, contradictory, containing numbers, containing instructions to the model
- [x] Same facts from English, Hindi and Hinglish, checked with the real model
- [x] Real cases are kept away from the AI service: enforced by the server, off by default
- [ ] Open, before `AI_REAL_CASES=true`: a key with billing, and Google's terms on age and consumer use settled (see [extraction/README.md](backend/app/extraction/README.md#privacy))

**Done when:** no unconfirmed fact can reach the engine and no test number appears in LLM requests, logs or the database.

## Phase 10: Demo polish

- [x] Seeded demo: disaster, deadlock, route found, refusal, replan
- [x] A path that needs no AI service. Once built, the app asks no other website for anything
- [ ] Rehearsed by the people who present it
- [x] Disclaimer: guidance, not legal advice; offices make the final decision
- [x] Automatic accessibility checks, and setup from a clean clone
- [ ] Tried with a screen reader by a person

**Done when:** the demo runs start to finish twice in a row from a fresh database.

## Phase 11: Security, privacy and performance hardening

Added on 29 December 2026, after Phase 8 and before the rest of Phase 10.

- [x] Audit and threat model, with findings by severity: [SECURITY.md](SECURITY.md)
- [x] Protection headers for pages and API, tested on the production build
- [x] Limits for each address and for all together. One visitor cannot occupy the server
- [x] Health, readiness, and a request log without personal data
- [x] Clean-up by the server itself or as a daily command
- [x] Backup, trial restore, and a database role with few rights
- [x] Attacks and automatic accessibility checks in a real browser
- [x] Measurements, and an honest limit for the size of problems: [docs/PERFORMANCE.md](docs/PERFORMANCE.md)
- [x] Requirements for a public server: [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md)
- [ ] At deployment: HTTPS, proxy, database role, clean-up, encrypted backups, privacy notice
- [x] Alerts for vulnerable dependencies on GitHub

**Done when:** `python -m app.check_production` finds nothing to fix on the server, and the list "Before the first visitor" is ticked off.

## Phase 12: CI/CD and deployment preparation

Added on 30 December 2026. A teammate does the actual deployment; this phase prepares it.

- [x] GitHub Actions for backend, PostgreSQL, API contract, frontend, all walkthroughs, containers: [docs/CI.md](docs/CI.md)
- [x] Audits of dependencies, search for secrets in all commits, alerts
- [x] Images, Compose, reverse proxy and one script for the operator: [deploy/](deploy)
- [x] Configuration check that keeps apart what it saw and what a person has to confirm, and a smoke test from outside
- [x] Architecture, deployment guide and handover: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md), [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md), [docs/HANDOVER.md](docs/HANDOVER.md)
- [ ] Protection of `main` and `develop` on GitHub: possible once the repository is public

**Done when:** all checks are green on GitHub, and someone who does not know the code can install the app with the handover alone.

## Phase 13: Final integration and release

- [x] Final integration tests
- [x] Version, and a handover that fits the computer the teammate works on
- `develop` into `main`, the tag `v1.0.0-rc.1` and the prerelease: [procedure](docs/CI.md#release-by-hand). Whether they are done is recorded on GitHub, not here
- [ ] Deployment by the teammate, from the tag
- [ ] Findings from the server corrected, then `v1.0.0`
- [ ] Later, if the owners want it: repository public, branches protected

**Done when:** the tag exists, and the teammate has everything needed to deploy it.

## Phase 14: Final improvements for the hackathon

Work of 31 December 2026 on `feature/final-improvements`, on top of the release candidate, which stays as it is.

- [x] Pages redesigned: start page, onboarding, description, dashboard, demonstrations, saved cases, rules
- [x] A gap in our data looks different from a deadlock, and unverified leads stand apart from plans
- [x] Demonstrations grouped by what they show, with names instead of technical identifiers
- [x] A short packet for the person who approves rules: [docs/APPROVAL_PACKET.md](docs/APPROVAL_PACKET.md)
- [x] First two rules approved: downloading the e-Aadhaar and ordering the Aadhaar PVC card
- `develop` into `main`, the tag `v1.0.0-rc.2` and the prerelease. Whether they are done is recorded on GitHub, not here
- [ ] The other rules, one by one, when a person has settled their open points

**Done when:** the new tag exists.

## Phase 15: Free hosting

Work of 31 December 2026 on `feature/cloud-deployment`. No page or rule changes.

- [x] The backend can be public and still answer only the website, with a shared secret
- [x] Neon: addresses as Neon shows them, encryption, few connections, a script for tables and roles
- [x] Pages wait for a backend that was asleep, and say so
- [x] [render.yaml](render.yaml), [vercel.json](frontend/vercel.json) and the guide [docs/FREE_DEPLOYMENT.md](docs/FREE_DEPLOYMENT.md)
- [x] The deployment itself, by a person, with the guide. The public address passes the smoke test

**Done when:** the public address passes the smoke test.

## Phase 16: Submission

Work of 31 December 2026 on `feature/submission-preparation`. No change of the app, its settings or its hosting.

- [x] README for judges, with pictures of the live site and diagrams
- [x] [Index](docs/README.md), [demo guide](docs/DEMO_GUIDE.md), [submission checklist](docs/SUBMISSION.md), [third-party notices](docs/THIRD_PARTY.md)
- [x] Search for secrets in all branches, tags and commits: none found
- [x] Draft of the [contribution note](CONTRIBUTIONS.md)
- [ ] The team confirms and approves the contribution note
- [ ] License, presentation, video, final tag

**Done when:** every box in [docs/SUBMISSION.md](docs/SUBMISSION.md) is ticked.

## Main risks

| Risk | Response |
|---|---|
| Official sources are vague, conflicting or change | Draft status, recorded dates, visible sources, small scope |
| Rule research takes longer than coding | Start after Phase 1, in parallel |
| "Guaranteed" read as a promise | Say "based on verified rules"; label estimates |
| Gap in our data shown as an impossible recovery | Separate `no_verified_route` reason |
| LLM unavailable in the demo | Manual checklist is a full alternative |

## Parallel work

After Phase 1 fixes the rule format, three streams can run at once:

| Branch | Phases |
|---|---|
| `feature/ai-rules` | 4, 9 |
| `feature/backend` | 2, 3, 5, 8 (engine and API) |
| `feature/frontend` | 6, 7, 8 (UI) |

The graph, optimiser, deadlock detection and replanning come first. With this deadline, use the cut list above early.

## Decisions

- Region: Delhi (NCT), plus national rules.
- LLM: Gemini Flash family with structured JSON output; `gemini-3.5-flash-lite`, chosen in Phase 9.
- GitHub: repository `DEADLOCK`, public for the submission.
- Deployment: after the app works locally, on the user's instruction. It is needed for the live demo link, so leave time for it and the video.

## Open decisions

1. Who owns which feature branch?
2. Do the hackathon rules require public development?
3. Which license?
