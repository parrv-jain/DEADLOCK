# DEADLOCK

When a flood, fire or theft takes all your documents at once, replacing one often requires another you also lost. DEADLOCK works out what can be recovered first, plans the best route, explains deadlocks, and replans when an office refuses an application.

Hackathon theme: **Worst Day Ever**. Initial coverage: Delhi (NCT), plus national rules.

**Status:** the [rule format](rules/README.md) and the [planning engine](backend/app/engine/README.md), with deadlock detection and route optimisation, work, the [API](backend/app/api/README.md) with replanning, and the web app. No real rule has been verified yet, so complete plans exist only for the fictional demonstrations. AI extraction is not built; the checklist does not need it. See [DEVELOPMENT_PLAN.md](DEVELOPMENT_PLAN.md).

## How it works

AI only turns a description into facts, which the user confirms. A deterministic AND/OR graph and the OR-Tools CP-SAT solver decide the plan, using only rules with an official source and a verification date.

**Never enter Aadhaar numbers, other ID numbers, biometrics or document scans.**

## Setup (Windows)

1. Install Python 3.12 and Node.js 24:
   ```powershell
   winget install --id Python.Python.3.12 --exact --scope user
   ```
2. Get PostgreSQL 17 as a zip (no admin rights needed) from [EDB binaries](https://www.enterprisedb.com/download-postgresql-binaries). Extract it so that `C:\dev\tools\pg17\pgsql\bin` exists.
3. From the project folder:
   ```powershell
   powershell -ExecutionPolicy Bypass -File scripts\setup.ps1
   ```
   Add `-PgHome <folder>` if PostgreSQL is elsewhere. Already running PostgreSQL as a service? Create a `deadlock` database and copy `backend\.env.example` to `backend\.env` with your password and an empty `PG_HOME` before running setup.

## Run

```powershell
powershell -ExecutionPolicy Bypass -File scripts\dev.ps1
```

App: http://localhost:3000. API docs: http://localhost:8000/docs.

## Run without a database (Git Bash)

Neither a database nor an API key is needed. After setup, use two terminals.

Terminal 1, backend:

```bash
cd /c/dev/deadlock/backend
.venv/Scripts/python.exe -m uvicorn app.main:app --reload --port 8000
```

Terminal 2, frontend:

```bash
cd /c/dev/deadlock/frontend
npm install
npm run dev
```

Open http://localhost:3000. For the faster production version, replace the last command with `npm run build` and then `npm run start`.

| Page | Purpose |
|---|---|
| `/` | What DEADLOCK does |
| `/demo` | Fictional cases to load with one click |
| `/start` | The checklist, ending in a confirmation |
| `/plan` | Actions, timeline, graph, alternatives, history, replanning |
| `/rules` | Every rule with its source and verification status |

The browser calls the API directly. If the backend is not at `http://127.0.0.1:8000`, copy [frontend/.env.example](frontend/.env.example) to `frontend/.env.local`, set `NEXT_PUBLIC_API_URL`, and restart or rebuild. The backend must list the address of the frontend in `CORS_ORIGINS`; ports 3000 on `localhost` and `127.0.0.1` are allowed by default.

## Demonstration

1. On `/demo`, load **Flood in Examplia** and confirm the answers. The plan takes 32 days.
2. Look at the timeline, the graph and the alternatives.
3. Under Actions, choose **Office refused** on the birth record. A postal route replaces it: 45 days, but cheaper.
4. Refuse the citizen card interview. Four goals are on hold because something is missing. This is not a deadlock.
5. Under "What if", let the town hall refuse statements from neighbours. Now three documents are in a genuine deadlock.
6. Choose **I have this** beside the bank booklet. Everything can be recovered again.

## API example

Swagger UI: http://localhost:8000/docs. This runs a complete example with synthetic data (plan, refusal, new evidence, comparison):

```bash
cd /c/dev/deadlock/backend
.venv/Scripts/python.exe -m app.walkthrough
```

Settings are in [backend/.env.example](backend/.env.example).

## Try the engine

From `backend`, in Git Bash. The data is synthetic.

```bash
.venv/Scripts/python.exe -m app.demo --tour                               # guided selection
.venv/Scripts/python.exe -m app.demo                                      # list scenarios
.venv/Scripts/python.exe -m app.demo cycle_with_exit --have EVIDENCE_A    # what if I still have this?
.venv/Scripts/python.exe -m app.demo refusal_with_alternative --refuse c_fast
.venv/Scripts/python.exe -m app.demo --plan-tour                          # recovery plans
.venv/Scripts/python.exe -m app.demo plan_choices --plan balanced         # or fastest, cheapest, fewest_visits
.venv/Scripts/python.exe -m app.demo --official --goal PAN_CARD           # real rules, all still drafts
```

Add `--json` for the full result.

## Check before committing

```powershell
powershell -ExecutionPolicy Bypass -File scripts\check.ps1
```

The browser test walks through the demonstration above with the Chrome or Edge already installed. Start backend and frontend first, then:

```bash
cd /c/dev/deadlock/frontend
npm run test:e2e     # screenshots in e2e/screenshots
```

## Limitations

- All 19 real rules are unverified drafts. Your own case therefore shows leads to check, not a plan.
- Times are calendar days and mostly estimates. Weekends, holidays and appointments are not modelled.
- Answers stay in the browser tab until it is closed. There are no accounts and nothing is stored on the server.
- An application cannot be marked as in progress yet.

## Branches

`feature/ai-rules`, `feature/backend` and `feature/frontend` merge into `develop` by pull request. `develop` merges into `main` after integration testing.

## Team

Parrv Jain, Harshit Karwasra, Tanmay Jindal
