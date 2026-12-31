<div align="center">

# DEADLOCK

### Lost your documents. Not your way forward.

An intelligent document recovery planner. It detects circular dependencies, finds the best recovery route, and plans again when an office says no.

**[Open the live demo](https://deadlock-lac-six.vercel.app/)** &nbsp;·&nbsp; [Demo guide](docs/DEMO_GUIDE.md) &nbsp;·&nbsp; [Architecture](docs/ARCHITECTURE.md) &nbsp;·&nbsp; [All documentation](docs/README.md)

[![CI](https://github.com/parrv-jain/DEADLOCK/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/parrv-jain/DEADLOCK/actions/workflows/ci.yml)
[![Security](https://github.com/parrv-jain/DEADLOCK/actions/workflows/security.yml/badge.svg?branch=main)](https://github.com/parrv-jain/DEADLOCK/actions/workflows/security.yml)

*Hackathon theme: **Worst Day Ever***

</div>

![The start page: three documents that each wait for the next, and the piece of evidence that opens the loop](docs/images/landing.png)

> **The first visit can take about a minute.** The planning service runs on a free plan and sleeps when nobody uses it. The page says so and continues by itself.

## The problem

A flood, a fire or a theft can take every document you own on the same day. Then you find out that they can depend on each other. A simplified example with invented rules:

- To replace the identity card, you need proof of address.
- For proof of address, you need the bank booklet.
- For the bank booklet, you need the identity card.

Each office follows its own rules, and none of them sees the whole circle. The person who has just lost everything has to work it out alone.

## What DEADLOCK does

You say what you lost, what you still have and what you need. DEADLOCK works out what can be recovered first, in which order, at what cost, and what to do when something is refused.

| | |
|---|---|
| **Tells a loop from a deadlock** | A circle can still have a way out. DEADLOCK calls it a deadlock only if nothing outside the circle could open it |
| **Finds the smallest key** | For a blocked goal, it searches for the fewest extra items that would open a way |
| **Proves its plans** | A constraint solver finds the fastest, cheapest or least travelled plan, and says whether it is proven best |
| **Plans again after a refusal** | One event in, a new plan out, with before and after side by side. Finished work stays finished |
| **Keeps AI in its place** | Gemini reads a story and suggests answers. It never states a rule and never makes a plan |
| **Says what it does not know** | Only rules that a person has compared with an official source enter a real plan. A gap in our data is never called impossible |

## See it work

All pictures show the live site with **fictional** cases from the invented country Examplia.

### 1. Say what happened

| Step by step, without AI | Or in your own words, in a demonstration |
|---|---|
| ![Onboarding: choose what happened, in five steps](docs/images/onboarding.png) | ![A fictional story typed in for the AI to read](docs/images/ai-description.png) |

Gemini's suggestions come back with the words they rest on. Nothing counts until the person has checked it.

![Suggestions from the description, each with its quote and the note: suggested, please check](docs/images/ai-review.png)

### 2. Get one clear plan

![Dashboard: everything can be recovered in 32 days, with one recommended next step](docs/images/dashboard.png)

### 3. See why the order is what it is

![Dependency graph with routes, requirements, conditions and goals](docs/images/dependency-graph.png)

### 4. Understand a deadlock, and what unlocks it

![Two documents that need each other, and the smallest addition that would open a way](docs/images/deadlock-and-unlock.png)

![The same deadlock in the graph, in solid red](docs/images/deadlock-graph.png)

### 5. Compare the alternatives

![Fastest, cheapest and fewest visits compared, each proven best](docs/images/alternative-plans.png)

### 6. An office refuses? Plan again

![Before and after a refusal: 13 days more, 450 rupees less, one visit less](docs/images/replanning.png)

## How it works

```mermaid
flowchart LR
    S[Story in own words] -->|numbers removed| G[[Gemini:<br/>suggests facts]]
    G --> U
    M[Checklist] --> U{Person<br/>confirms}
    U --> C[Case]
    Y[Rules with<br/>official sources] --> V{Verified<br/>by a person?}
    V -->|yes| E
    V -->|no| L[Shown only as<br/>unverified leads]
    C --> E[AND/OR graph<br/>and reachability]
    E -->|reachable| O[CP-SAT<br/>optimiser]
    E -->|blocked| K[Deadlock analysis<br/>and smallest unlock]
    O --> H{Independent<br/>check}
    H --> P[Plan]
    P -->|refused, found,<br/>progress| C
```

**AI helps to understand. A deterministic engine decides.** The same facts, rules and preference give the same plan.

### Documents as an AND/OR graph

A document can have several official routes, and any one is enough (**OR**). A route needs all its requirement groups (**AND**). A group needs at least *k* of its items, for example "one of these three proofs of address". Conditions such as age decide which routes apply to a person at all. This is modelled as it is, never flattened into a simple list of arrows: [graph.py](backend/app/engine/graph.py).

### Deadlock detection

1. **Reachability.** Start with what the person holds. Use every route whose groups are satisfied. Repeat until nothing changes. Whatever is left is blocked: [reachability.py](backend/app/engine/reachability.py).
2. **Is it a real deadlock?** NetworkX finds the circles (strongly connected components). A circle is a deadlock only if it stays shut even when everything outside it is available: [deadlock.py](backend/app/engine/deadlock.py).
3. **Minimum unlock.** Try every single missing item, then every pair, then every set of three, and stop at the first size that works. The document itself is never the answer. The search has a limit, and the result says when it was reached.

A blocked goal gets one of seven distinct reasons. "You are in a deadlock", "you lack something", "a question is open" and "our data has a gap" need different answers.

### Optimisation with OR-Tools CP-SAT

The solver chooses the routes and the days. Independent applications run in parallel, and a shared document is paid for once. The person's preference comes first and the other measures break ties; days are never added to rupees with invented weights. The model, line by line, is at the top of [optimizer.py](backend/app/engine/optimizer.py).

A second program, [plan_check.py](backend/app/engine/plan_check.py), then checks every plan against the rules. It shares no code with the solver. A plan that fails is not shown.

### Dynamic replanning

A refusal, a document that turned up, a changed answer or progress in an application is one event. It changes this case, never a rule. The engine plans again, and [compare.py](backend/app/engine/compare.py) says what changed and why. A refused route is not used again in that case, and time or money already spent is not counted twice.

### Gemini, with limits

Descriptions in English, Hindi and Hinglish work in the demonstrations. What looks like an ID number is removed before the text leaves the server. The answer must fit a fixed format, name known documents and quote the text. Everything else is dropped. The checklist does the same job without AI. Details: [extraction/README.md](backend/app/extraction/README.md).

### Saved cases, without an account

Saving is optional. The browser gets a random key in an `HttpOnly` cookie, and the database stores only its hash. People can close the browser, come back, continue, and look at every earlier plan. A case is deleted 30 days after its last use. Details: [db/README.md](backend/app/db/README.md).

## Architecture

```mermaid
flowchart LR
    B([Browser]) -->|HTTPS| W[Vercel<br/>Next.js website]
    W -->|HTTPS and a shared secret| A[Render<br/>FastAPI, engine, rules]
    A -->|TLS, only saved cases| D[(Neon<br/>PostgreSQL)]
    A -.->|only fictional stories| G[[Google Gemini]]
```

The browser talks only to the website. Render refuses everybody else, so no secret reaches a browser. The backend runs from [render.yaml](render.yaml), the website from [vercel.json](frontend/vercel.json). Planning needs neither the database nor AI, so it goes on working if one of them is down.

More: [architecture with diagrams](docs/ARCHITECTURE.md), [free hosting step by step](docs/FREE_DEPLOYMENT.md), [one Linux server instead](docs/DEPLOYMENT.md).

| Area | Technology |
|---|---|
| Website | Next.js 16, React 19, TypeScript, Tailwind CSS, shadcn/ui, React Flow |
| Backend | Python 3.12, FastAPI, Pydantic |
| Planning | Own AND/OR logic, NetworkX, OR-Tools CP-SAT |
| Data | PostgreSQL 17, SQLAlchemy, Alembic; rules in YAML |
| AI | Google Gemini (`gemini-3.5-flash-lite`) with structured output |
| Hosting | Vercel, Render, Neon |
| Quality | Pytest, Node test runner, Ruff, ESLint, GitHub Actions, Gitleaks |

```
backend/app/engine/       Planning: graph, reachability, deadlocks, optimiser, independent check
backend/app/services/     Orchestration between the API and the engine
backend/app/extraction/   Removal of numbers, Gemini, checks of its answer
backend/app/db/           Saved cases
backend/tests/            Tests of the engine, API, database and security
frontend/                 Website and browser walkthroughs
rules/                    Real rules with their official sources
docs/                     Documentation, starting at docs/README.md
```

## Run it locally

You need Windows, Python 3.12, Node.js 24, and PostgreSQL 17 for saved cases. In PowerShell:

```powershell
git clone https://github.com/parrv-jain/DEADLOCK.git C:\dev\deadlock
cd C:\dev\deadlock
powershell -ExecutionPolicy Bypass -File scripts\setup.ps1   # once
powershell -ExecutionPolicy Bypass -File scripts\dev.ps1     # website on http://localhost:3000
```

Details, running without a database, the optional Gemini key and all test commands: [docs/LOCAL_SETUP.md](docs/LOCAL_SETUP.md).

## Tested

Results of 31 December 2026:

| What | Result |
|---|---|
| Backend: engine, API, security, extraction | 1,008 passed |
| Backend with a real PostgreSQL 17 | 193 passed |
| Website: unit and rendering tests | 156 passed |
| Seven walkthroughs in a real browser, with attacks and accessibility checks | Passed in [GitHub Actions](https://github.com/parrv-jain/DEADLOCK/actions/workflows/ci.yml) |
| Smoke test of the live site | 6 of 6 checks passed |

Random plans are compared with a slow and simple reference that tries everything. No test asks the real Gemini service. What each CI job checks: [docs/CI.md](docs/CI.md). Measured speed, and how large a problem may be: [docs/PERFORMANCE.md](docs/PERFORMANCE.md).

## Privacy and security

- **Never enter an Aadhaar number, another ID number, biometrics or a scan.** There is no field for them and no upload.
- No account, no name, no tracking. Nothing is stored until a person chooses **Save this case**.
- Descriptions go to Google only for fictional demonstrations. The server enforces that.
- A strict content security policy, checks of the origin, limits for each visitor, and logs without personal data.
- Dependencies and the whole Git history are checked for vulnerabilities and secrets with every pull request.

The team did the security review itself; nobody from outside has examined the app. Threats, findings and what is left over: [SECURITY.md](SECURITY.md). What is stored, where and for how long: [docs/PRIVACY.md](docs/PRIVACY.md).

## Limits you should know

- **Two of 35 real rules are verified:** downloading the e-Aadhaar, and ordering the Aadhaar PVC card. 8 await review and 25 have open questions. Real cases get leads to check for the rest, never a plan. Complete plans exist for the fictional demonstrations.
- Real rules cover Delhi (NCT) and national procedures only. Passports are missing.
- Times are calendar days and mostly estimates. Holidays and appointments are not modelled.
- The app contacts no office. It knows only what the person reports.
- A saved case opens only in the browser that saved it. If the cookie is lost, nobody can open the case again.
- From about 60 connected routes, a plan is still checked but may not be proven best.
- Free hosting sleeps, has no backups of its own beyond a few hours, and is not meant for real cases yet: that needs a privacy notice with a named operator.
- DEADLOCK gives guidance, not legal advice. Each office makes its own decision.

How the rules were researched, with every official source: [docs/RULE_RESEARCH.md](docs/RULE_RESEARCH.md) and the [Rules page](https://deadlock-lac-six.vercel.app/rules).

## Documentation

| I want to | Read |
|---|---|
| see the product in five minutes | [Demo guide](docs/DEMO_GUIDE.md) |
| understand the algorithms | [Architecture](docs/ARCHITECTURE.md), [Planning engine](backend/app/engine/README.md) |
| check the real rules | [Rule research](docs/RULE_RESEARCH.md), [Rule format](rules/README.md) |
| run or deploy it | [Local setup](docs/LOCAL_SETUP.md), [Free hosting](docs/FREE_DEPLOYMENT.md) |
| judge security and privacy | [Security](SECURITY.md), [Privacy](docs/PRIVACY.md) |
| find anything else | [All documentation](docs/README.md) |

## Team

**Parrv Jain, Harshit Karwasra, Tanmay Jindal**

Who did what, and how AI tools were used to build DEADLOCK: [CONTRIBUTIONS.md](CONTRIBUTIONS.md).

Built with open-source software and the Atkinson Hyperlegible typefaces: [third-party notices](docs/THIRD_PARTY.md).
