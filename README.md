# DEADLOCK

When a flood, fire or theft takes all your documents at once, replacing one often requires another you also lost. DEADLOCK works out what can be recovered first, plans the best route, explains deadlocks, and replans when an office refuses an application.

Hackathon theme: **Worst Day Ever**. Initial coverage: Delhi (NCT), plus national rules.

**Status:** the [rule format](rules/README.md) and the [planning engine](backend/app/engine/README.md), with deadlock detection and route optimisation, work, the [API](backend/app/api/README.md) with replanning, the web app, and [storage](backend/app/db/README.md) that the web app does not use yet. No real rule has been verified yet, so complete plans exist only for the fictional demonstrations. In the demonstrations, a description in English, Hindi or Hinglish can [fill in the checklist](backend/app/extraction/README.md), if a Gemini key is set. Real cases are entered manually. See [DEVELOPMENT_PLAN.md](DEVELOPMENT_PLAN.md).

## How it works

AI helps understand your situation. Recovery plans are generated using the deterministic recovery engine, not invented by AI. The user checks every suggestion, then confirms the whole case before anything is planned. A deterministic AND/OR graph and the OR-Tools CP-SAT solver decide the plan, using only rules with an official source and a verification date.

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

The same in Git Bash, step by step. PostgreSQL:

```bash
/c/dev/tools/pg17/pgsql/bin/pg_isready.exe -h localhost    # already running?
/c/dev/tools/pg17/pgsql/bin/pg_ctl.exe start -w -D C:/dev/tools/pg17/data -l C:/dev/tools/pg17/postgres.log -o "-c listen_addresses=localhost -c log_error_verbosity=terse"
cd /c/dev/deadlock/backend
.venv/Scripts/python.exe -m alembic upgrade head           # create or update the tables
.venv/Scripts/python.exe -m app.storage_walkthrough        # save, replan and delete a fictional session
```

Then start the backend and the frontend as below. More commands, the tables, privacy and tests: [backend/app/db/README.md](backend/app/db/README.md).

## Run without a database (Git Bash)

Neither a database nor an API key is needed. After setup, use two terminals, for example in VS Code: Terminal > New Terminal, then choose Git Bash.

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
| `/demo` | Fictional cases to load with one click, and invented people under the real rules |
| `/start` | The checklist or, in a demonstration, a description. Both end in a confirmation |
| `/plan` | Actions, timeline, graph, alternatives, history, replanning |
| `/rules` | Every rule with its sources, status, contradictions and open questions. Filters by document, area and status |

The browser calls the API directly. If the backend is not at `http://127.0.0.1:8000`, copy [frontend/.env.example](frontend/.env.example) to `frontend/.env.local`, set `NEXT_PUBLIC_API_URL`, and restart or rebuild. The backend must list the address of the frontend in `CORS_ORIGINS`; ports 3000 on `localhost` and `127.0.0.1` are allowed by default.

## AI help (optional)

1. Create a key in [Google AI Studio](https://aistudio.google.com/apikey).
2. In `backend/.env`, set `GEMINI_API_KEY` and `GEMINI_MODEL=gemini-3.5-flash-lite`. The file is ignored by Git. Never put the key into a `NEXT_PUBLIC_` variable or into chat.
3. Restart the backend. On `/demo`, **Describe it in your own words** now appears.

Check the key and the model with invented stories. This sends 8 requests to Google:

```bash
cd /c/dev/deadlock/backend
.venv/Scripts/python.exe -m live.check_gemini
```

Descriptions go to Google. Without billing on the key's project, Google may use them to improve its products and asks not to submit personal information. Therefore only the fictional demonstrations can be described, with invented stories, until the terms and billing have been reviewed (`AI_REAL_CASES=false`). See [Privacy](backend/app/extraction/README.md#privacy).

## Demonstration

1. On `/demo`, load **Flood in Examplia** and confirm the answers. The plan takes 32 days.
2. Look at the timeline, the graph and the alternatives.
3. Under Actions, choose **Office refused** on the birth record. A postal route replaces it: 45 days, but cheaper.
4. Refuse the citizen card interview. Four goals are on hold because something is missing. This is not a deadlock.
5. Under "What if", let the town hall refuse statements from neighbours. Now three documents are in a genuine deadlock.
6. Choose **I have this** beside the bank booklet. Everything can be recovered again.

**Several documents on one day** shows results that come at once: four steps in order on the first day, a card after 3 days, and its digital copy on the day it arrives. Let the phone shop refuse, and everything moves by 4 days.

To start from a description instead, choose **Describe it in your own words** on `/demo`, pick an example text, and select **Analyse My Situation**. Correct the suggestions, use them, and confirm the case.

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
.venv/Scripts/python.exe -m app.demo --official --goal PAN_CARD           # real rules, none verified yet
```

Add `--json` for the full result.

## Check before committing

```powershell
powershell -ExecutionPolicy Bypass -File scripts\check.ps1
```

Tests with a database create their own and drop it afterwards. They never open yours. Without PostgreSQL, run the others from `backend`: `.venv/Scripts/python.exe -m pytest -m "not db"`.

The browser tests walk through both demonstrations above and the example cases with real rules, with the Chrome or Edge already installed. Start backend and frontend first, then:

```bash
cd /c/dev/deadlock/frontend
npm run test:e2e     # screenshots in e2e/screenshots
```

They use a recorded AI answer. To ask the real service, which sends one request and can answer differently each time:

```bash
AI_LIVE=1 node e2e/describe.mjs
```

### Real rules as if they were approved

**Test only.** This backend treats the rules that await review as verified, in memory, to check that planning works with them. It says nothing about whether they are correct.

```bash
cd /c/dev/deadlock/backend
.venv/Scripts/python.exe -m uvicorn --factory tests.approved:server --port 8000   # instead of the normal one
cd ../frontend && TEST_APPROVAL=1 node e2e/real-rules.mjs
```

## Real rules

- [docs/VERIFICATION_PACKET.md](docs/VERIFICATION_PACKET.md): the 12 proposed rules and what a person has to check in each
- [docs/OPEN_RULES.md](docs/OPEN_RULES.md): all other rules, with their open questions
- [docs/RULE_RESEARCH.md](docs/RULE_RESEARCH.md): how the rules were researched, what is missing, and what to ask each office
- [docs/SCHEDULING_PROPOSAL.md](docs/SCHEDULING_PROPOSAL.md): how results that come on the same day are planned, with proof and measurements
- [rules/README.md](rules/README.md): the file format, and how to verify a rule

## Limitations

- No real rule is verified yet: 10 of 35 await review by a person, 25 have open questions. Your own case therefore shows leads to check, not a plan.
- "Same day" is a statement about the calendar. The app does not check whether several steps fit into one day.
- Times are calendar days and mostly estimates. Weekends, holidays and appointments are not modelled.
- Answers stay in the browser tab until it is closed. There are no accounts. The backend can already [store cases and plans](backend/app/db/README.md), but no page or endpoint uses that yet, so nothing you enter is stored on the server.
- An application cannot be marked as in progress yet.
- AI can misunderstand a text, and removing ID numbers before sending does not catch everything. Languages other than English, Hindi and Hinglish are not tested.

## Branches

`feature/ai-rules`, `feature/backend` and `feature/frontend` merge into `develop` by pull request. `develop` merges into `main` after integration testing.

## Team

Parrv Jain, Harshit Karwasra, Tanmay Jindal
