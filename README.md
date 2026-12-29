# DEADLOCK

When a flood, fire or theft takes all your documents at once, replacing one often requires another you also lost. DEADLOCK works out what can be recovered first, plans the best route, explains deadlocks, and replans when an office refuses an application.

Hackathon theme: **Worst Day Ever**. Initial coverage: Delhi (NCT), plus national rules.

**Status:** the [rule format](rules/README.md) and the [planning engine](backend/app/engine/README.md), with deadlock detection and route optimisation, work, and so does the [API](backend/app/api/README.md) with replanning. The UI is not built yet, and no real rule has been verified yet. See [DEVELOPMENT_PLAN.md](DEVELOPMENT_PLAN.md).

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

## Run the API alone

It needs no database, `.env` file or API key. In Git Bash:

```bash
cd /c/dev/deadlock/backend
.venv/Scripts/python.exe -m uvicorn app.main:app --reload --port 8000
```

Swagger UI: http://localhost:8000/docs. In a second terminal, run a complete example with synthetic data (plan, refusal, new evidence, comparison):

```bash
cd /c/dev/deadlock/backend
.venv/Scripts/python.exe -m app.walkthrough
```

Settings are in [backend/.env.example](backend/.env.example). For a deployed frontend, add its address to `CORS_ORIGINS`.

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

## Branches

`feature/ai-rules`, `feature/backend` and `feature/frontend` merge into `develop` by pull request. `develop` merges into `main` after integration testing.

## Team

Parrv Jain, Harshit Karwasra, Tanmay Jindal
