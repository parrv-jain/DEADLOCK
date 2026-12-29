# DEADLOCK

When a flood, fire or theft takes all your documents at once, replacing one often requires another you also lost. DEADLOCK works out what can be recovered first, plans the best route, explains deadlocks, and replans when an office refuses an application.

Hackathon theme: **Worst Day Ever**. Initial coverage: Delhi (NCT), plus national rules.

**Status:** setup and the [rule format](rules/README.md) are done. Planning features are not built yet, and no real rule has been verified yet. See [DEVELOPMENT_PLAN.md](DEVELOPMENT_PLAN.md).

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

## Check before committing

```powershell
powershell -ExecutionPolicy Bypass -File scripts\check.ps1
```

## Branches

`feature/ai-rules`, `feature/backend` and `feature/frontend` merge into `develop` by pull request. `develop` merges into `main` after integration testing.

## Team

Parrv Jain, Harshit Karwasra, Tanmay Jindal
