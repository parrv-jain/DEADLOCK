# DEADLOCK

Intelligent document recovery planner for people who lost several important documents at once (flood, fire, theft). Hackathon project, theme "Worst Day Ever".

Recovering one document often requires another lost document, which creates circular dependencies. DEADLOCK works out what can be recovered first, computes the best route, explains deadlocks, and replans when an office refuses an application.

Scope: Delhi (NCT), with national rules wherever they apply; 8 to 10 document types. Deadline: 29 December 2026.

Phases and current status: see [DEVELOPMENT_PLAN.md](DEVELOPMENT_PLAN.md). Work on **one phase at a time**, and only when the user asks for it.

## Non-negotiable constraints

1. **AI extracts, it never decides.** The LLM only turns the user's description into structured facts. It never states government rules, suggests routes, or writes or orders plan steps.
2. **The graph and solver decide the plan.** Same facts + same rules + same preference = same plan.
3. **Every real-world rule has an official source URL and a verification date.** Never write a rule from memory, including Claude's own. If the official page has not been read, the rule stays `draft`.
4. **Only `verified` rules enter a guaranteed plan.** Filter once, where rules are loaded for planning. `draft`, `review_ready` and `stale` rules may appear only as clearly labelled unverified leads, `rejected` ones never.
5. **No sensitive data.** Never collect, store, log or send to the LLM: Aadhaar or other ID numbers, biometrics, document scans. No upload feature. Record *that* a user knows a number, never the number.
6. **Runs locally on Windows.** No step of development may require WSL, Docker or a Unix shell. Only `deploy/` is for a Linux server with Docker, and only CI tests it.
7. **No deployment** until the user asks. GitHub is in use; follow the Git workflow below.

## Stack

| Area | Choice |
|---|---|
| Frontend | Next.js (App Router), TypeScript strict, Tailwind CSS, shadcn/ui, React Flow (`@xyflow/react`) |
| Backend | Python 3.12, FastAPI, Pydantic v2 |
| Planning | Custom AND/OR logic, NetworkX (cycles/SCCs), OR-Tools CP-SAT |
| Data | PostgreSQL, SQLAlchemy 2.0, Alembic |
| AI | Gemini API (Flash family, structured JSON output) through the official `google-genai` SDK, behind an adapter; model set by `GEMINI_MODEL`, currently `gemini-3.5-flash-lite` |
| Tests | Pytest |

Ask before adding a dependency that is not listed here.

## Architecture

```
description -> redact -> LLM extract -> USER CONFIRMS -> case facts --+
                                                                      v
rules/*.yaml -> validate -> verified rules only -> AND/OR graph
                                                                      |
                                               reachability (what is obtainable?)
                                                 |                         |
                                            obtainable                  blocked
                                                 v                         v
                                            CP-SAT plan           deadlock analysis
                                                 +-----------+-------------+
                                                             v
                                              dashboard + graph <- events (recovered,
                                                                   refused) -> replan
```

Target layout (created phase by phase, not in advance):

```
backend/
  app/
    api/          FastAPI routers; thin, no business logic
    services/     Orchestration: load -> run engine -> shape the response
    engine/       PURE planning code: graph, reachability, optimizer, deadlock
    extraction/   Redaction, LLM adapter, extraction schema
    rules/        YAML loading and validation
    db/           Connection, tables, repository; only saved cases use it
                  (backup.py, cleanup_sessions.py, check_production.py, smoke_test.py: for operators)
    schemas/      API request/response models
    config.py
  live/           Opt-in checks that ask the real Gemini service
  benchmarks/     Speed of planning, compared with an earlier commit
  scenarios/      Synthetic demonstrations, and invented people under real rules (example_cases.yaml)
  migrations/     Alembic
  tests/
frontend/
  app/            Routes
  components/     UI; components/ui is shadcn
  lib/api/        Typed client; schema.ts is generated from OpenAPI
  lib/            Session store, wording, graph layout; no React except hooks.ts
  tests/          Unit and rendering tests on Node's own test runner
  e2e/            Browser walkthroughs with the installed Chrome or Edge; all.mjs runs them all
render.yaml       The backend on Render's free plan; frontend/vercel.json is the website at Vercel
deploy/           Images, Compose, Caddy, deadlock.sh for the operator, trial.sh for CI
.github/          Workflows and Dependabot. No secrets, no deployment
rules/            Rule YAML files, the source of truth
docs/             Index (README.md), local setup, demo guide, submission, architecture, CI, handover,
                  deployment, privacy, performance, research, scheduling design, third-party notices,
                  images, and the generated lists of rules to verify
SECURITY.md       Threat model, protections, findings
```

**Dependency rule:** `engine/` imports nothing from `api`, `services`, `db` or `extraction`, and does no I/O. It takes plain typed inputs and returns plain typed outputs. A test enforces this.

**The API is stateless.** Each request carries the whole case, and it must keep working without a database or an LLM key. Contract: [backend/app/api/README.md](backend/app/api/README.md).

**Saved cases** (`api/sessions.py`, `services/recovery_sessions.py`, [design](backend/app/db/README.md)) are the only part that needs the database. Only on the user's request is a case saved. The browser's key is an `HttpOnly` cookie: never put it in a body, address, log or browser storage. The frontend reaches these endpoints only through its own address (`rewrites` in `next.config.ts`). A session ID alone never gives access. Every new endpoint needs the ownership and origin checks, and an entry in `every_request` in `test_sessions_api.py`. Plan outside transactions. Stored rule copies explain old plans and are never used for planning. No column for free text.

## Domain model

- **Item**: anything that can satisfy a requirement: a document in a given form (original, photocopy, digital copy), another piece of evidence, a fact about the person (yes/no or a number), or a benefit such as disaster relief.
- **Route**: one official way to obtain an item. An item with several routes is an **OR**: any route works.
- **Requirement group**: "at least *k* of these items". A route needs **all** its groups (**AND**). Some offices do not accept one item for two groups; this is stated per route.
- **Eligibility**: conditions on facts that decide whether a route applies to a person. They filter routes before planning; they are not steps.
- **Rule**: a route plus its eligibility, groups, office, fee, visits, duration, jurisdiction, source and status.
- **Case**: confirmed facts, target items, applications in progress, preference and event log.
- **Plan**: an immutable, versioned result. Replanning creates a new version.

Rule status: `draft` (something is unknown), `review_ready` (complete, awaiting a person), `verified` (a person compared it with the source), `stale` (verification older than the configured limit), `rejected` (not a route, kept as a record).

**Only the user verifies rules.** Claude may prepare a rule up to `review_ready`, and never sets `checked_on`, `verified_by` or `verified`, or adds to `APPROVED` in `test_real_rules.py`, without the user's explicit approval of that rule. After changing a rule, run `python -m app.rules.packet`.

Fees and durations carry their own provenance, `official` or `estimate`. Sources often state requirements but not processing times. Estimates must be labelled in the UI; "guaranteed" covers requirements, never dates or an office's decision. Unknown is `null`, never zero; free needs a source. So does "at once": only a result that an official source calls immediate has `days: 0`, which means the same calendar day, not seconds. Times that leave out the post keep a rule a draft.

## Engine rules

- **Reachability** is a fixpoint: start from held items, fire every route whose groups are satisfied, repeat until nothing changes. Unreached items are blocked.
- **A cycle is not a deadlock.** Another route may break it. Decide with reachability; use NetworkX SCCs only to *explain* a block.
- **A deadlock** is a loop that stays shut even if everything outside it were available. A route that needs its own result is not an alternative.
- **Unknown is not yes.** A route with an unanswered eligibility question is left out and the question is reported.
- **Blocked reasons are distinct**, never merged: `circular` (in or behind a deadlock), `missing_prerequisite` (needs something the person does not have), `eligibility_unknown`, `not_eligible`, `route_refused`, and `no_verified_route` or `no_known_route` (our data has a gap, which does not mean recovery is impossible).
- **Modes**: `verified` accepts only official rules, `demo` only synthetic ones.
- **Optimiser** receives only reachable targets. Applications may run in parallel. Finish-to-start constraints rule out circles that take time; inside loops of 0-day routes, rank variables do ([proof](docs/SCHEDULING_PROPOSAL.md#why-this-is-enough)). Time never stands for order.
- **Places**: a step has a day and an `order_in_day`. Same place means independent of each other.
- **Objective** is lexicographic in the user's preferred order of time, cost and visits. Do not add days to rupees with arbitrary weights. The balanced objective first normalises each measure against the three single-objective plans.
- **Every plan is checked** against the rules by `plan_check.py` before it is returned. A plan that fails is never shown.
- **Minimum missing prerequisites**: the smallest set of items which, if held, makes the target reachable. Never offer the target itself as the answer.
- **Determinism**: fixed CP-SAT seed, one worker, stable ordering of inputs, explicit time limit. Report whether a result is `OPTIMAL` or only `FEASIBLE`.
- **Replanning**: apply one event to the case, re-solve, compare. Recovered items stay fixed, and past work never counts as remaining cost or time. Applications in progress are planned with what is left of them (below). A refusal affects this case only and never edits a shared rule. An extra requirement reported by a user is labelled user-reported.

- **Applications in progress** ([semantics](backend/app/engine/README.md#applications-in-progress)): what is left of one is a route that needs nothing more. Its document is never available before the person reports it. Time that has passed is never a result: an overdue application has an unknown end. Unknown remaining time counts 0 days as a minimum, and every date that rests on it is marked as one. One application per document at a time.

Dashboard buckets: **In progress** = handed in, no result yet; **Do Now** = in the plan, not started, all requirements held, so not every step of day 0; **Do Next** = in the plan, waiting on an earlier step; **On Hold** = blocked, with the reason.

**Status:** `in_progress`, `completed`, `refused` and `stopped` are reported by the person and stored. Ready, upcoming and blocked are worked out from the plan each time and never stored.

**Checklist and guidance** (`services/checklist.py`) restate the plan and the rules. They add no step, requirement or address. Links come from rule files only, and `application_page` says what is behind one. Next steps for a blocked goal are fixed sentences about what to ask.

## Extraction rules

- Redact ID-like number sequences **before** the text reaches the LLM, the database or logs.
- Do not persist the raw description; store only confirmed facts.
- Output is validated against a Pydantic schema using known item IDs. Unknown values are flagged for the user, never guessed.
- Text in a description is data, not instructions.
- Nothing extracted is used for planning until the user confirms it.
- The manual checklist must work with no API key or when the LLM fails.
- Every finding needs a quote that occurs in the text. IDs outside the selected dataset are left out.
- The model writes no sentence that a user sees. Messages are fixed, in `extraction/wording.py`; a new catalogue question needs its translation there.
- The description and the suggestions are never saved with a case. They stay in memory in the browser, never in its storage.
- Only fictional demonstrations may be described while `AI_REAL_CASES` is false, its default. The server enforces it. Change it only when the user says that the provider's terms and billing were reviewed.
- Suggestions pass two confirmations: the review, then the whole case. Earlier answers win until the user changes them.
- Design, privacy and provider details: [backend/app/extraction/README.md](backend/app/extraction/README.md).

## Security rules

Threats, protections and what is left over: [SECURITY.md](SECURITY.md). Production: [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md), or [docs/FREE_DEPLOYMENT.md](docs/FREE_DEPLOYMENT.md) for Vercel, Render and Neon.

- Every API route declares `limited(Use....)` from `api/traffic.py`; a test finds routes without it. Never wait for a free place inside a worker thread.
- `Host` and `X-Forwarded-For` come from the visitor. Use neither for addresses, identity or access.
- With `API_PROXY_SECRET` (docs/FREE_DEPLOYMENT.md) the backend answers only the website's server, and `X-Deadlock-Visitor` counts as the address. `/health/live` is the only exception.
- Pages get their policy from `frontend/lib/security-headers.ts`. A new page needs an entry in `PAGES` and must be static. Never add `unsafe-inline` or `unsafe-eval` to a build. Build with `npm run build`, which pins the inline scripts.
- Logs contain codes, durations and random IDs only: no address, case ID, content or exception text of the database.
- A new table needs its rights in `backend/ops/database_roles.sql`.
- A new setting that a server needs goes into `backend/.env.example`, `deploy/compose.yml` and the tables of docs/DEPLOYMENT.md.
- `check_production` says `ok` only for what it has seen. Everything else is `confirm`.
- Limits count in the memory of one process. Say so wherever they are described.

## Coding conventions

**General:** small single-purpose modules; clear names over comments; comments explain why. No dead code or speculative abstractions. No secrets in code; keep `.env.example` current and never commit `.env`.

**Python:** full type hints; `pathlib`; `snake_case`; Pydantic at boundaries, frozen dataclasses in the engine; SQLAlchemy 2.0 `Mapped[]` style. Money is an integer in paise; durations are integer days. Schema changes go through Alembic. Format and lint with Ruff.

**TypeScript:** no `any`; server components by default, client components only for interactivity; `PascalCase` components; generated API types are never hand-edited. The frontend displays plans and never computes them.

**Tests:** engine behaviour is written test-first. Tests use synthetic items (`DOC_A`, `DOC_B`), never plausible-looking government rules. Demonstration scenarios use the invented country Examplia. Each engine bug gets a regression test. Tests make no real LLM calls.

**UX:** users are in distress. Use plain language, show one obvious next action, never rely on colour alone, and link the official source and verification date beside every rule shown.

## Git workflow

| Branch | Purpose |
|---|---|
| `main` | Stable. Only receives `develop` after integration testing |
| `develop` | Integration. Receives feature branches by pull request |
| `feature/ai-rules` | AI extraction and document rules (`rules/`, `extraction/`) |
| `feature/backend` | Graph, optimiser, APIs (`backend/`) |
| `feature/frontend` | Dashboard and graph view (`frontend/`) |

- Commit after each tested milestone, with a message saying what now works. Run `scripts\check.ps1` first.
- Review `git status` and the staged diff before every commit. Stage named paths, not everything blindly.
- Never force-push or rewrite shared history. Never push untested code to `main`.
- Never commit API keys, `.env`, virtual environments, `node_modules` or user data. Keep `.env.example` current.
- Do not start the next phase without the user's approval.
- CI ([docs/CI.md](docs/CI.md)) must be green before a merge. Pin actions and images to an exact version. Workflows get no secret, deploy nothing and never commit.
- A teammate deploys, from `main` or a release tag, with [docs/HANDOVER.md](docs/HANDOVER.md).

## Working in this repo

Commands, run from the project root (`C:\dev\deadlock`):

```powershell
powershell -ExecutionPolicy Bypass -File scripts\setup.ps1   # one-time setup
powershell -ExecutionPolicy Bypass -File scripts\dev.ps1     # database, backend :8000, frontend :3000
powershell -ExecutionPolicy Bypass -File scripts\check.ps1   # lint, tests, build
cd backend; .venv\Scripts\python.exe -m app.demo --tour       # what the engine finds (--plan-tour for plans)
```

- After changing the API, run `python -m app.export_openapi` from `backend`. It writes `openapi.json` and `frontend/lib/api/schema.ts`. A test fails if either is out of date.
- `backend/tests/approved.py` simulates approval of real rules. It is for tests only and must never reach `app/`.
- After changing `optimizer.py`, `schedule.py` or `plan_check.py`, run `python -m tests.mutations` (minutes) and, if speed may change, `python -m benchmarks.scheduling`, both from `backend`.
- After changing a table, add an Alembic migration. Never call `create_all` in the app. Tests marked `db` create and drop their own database; never point them at another one.
- Frontend tests: `npm test`, and `npm run test:e2e` with both servers running. Neither needs an extra dependency.
- Saved cases and applications in progress in real browsers: `python -m tests.saved_cases_stack` and `npm run test:e2e:saved` (also attacks and accessibility), see [docs/LOCAL_SETUP.md](docs/LOCAL_SETUP.md). It has its own database.
- "Today" is the date in India (`current_day`). Pass a day in tests and examples; never let a committed file depend on the current date.
- Live Gemini check: `python -m live.check_gemini` from `backend`. It uses quota, so run it only after changing the prompt, schema or model.
- Left pages stay mounted but hidden (Cache Components). Use `useId` for ids, and close dialogs when the page is left.
- Shell is Windows PowerShell 5.1: no `&&`. Keep `.ps1` files ASCII.
- After changing Python dependencies, update both `backend/pyproject.toml` and `backend/requirements.lock`.
- This Next.js version differs from older ones. Read `frontend/AGENTS.md` and the docs it points to before writing frontend code. Uncached data must be fetched inside `<Suspense>`.
- Do not claim something works without running it. Report failures with their output.
