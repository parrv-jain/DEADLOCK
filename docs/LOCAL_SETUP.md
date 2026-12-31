# Local setup

How to run, try and test DEADLOCK on a Windows computer. For developers, and for judges who want to run it themselves. No step needs WSL or Docker. What to look at then: [DEMO_GUIDE.md](DEMO_GUIDE.md).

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

Then start the backend and the frontend as below. Restart the backend after an update of the tables. More commands, the tables, privacy and tests: [backend/app/db/README.md](../backend/app/db/README.md).

## Run without a database (Git Bash)

Neither a database nor an API key is needed. Only saving cases needs the database; without it, the app says so and everything else works. After setup, use two terminals, for example in VS Code: Terminal > New Terminal, then choose Git Bash.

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
| `/plan` | Actions, checklist, timeline, graph, alternatives, history. Report an application, its progress and its result |
| `/plan/print` | The plan on paper. The browser's print dialog also saves it as a PDF |
| `/cases` | Cases saved in this browser: continue, delete, start another |
| `/rules` | Every rule with its sources, status, contradictions and open questions. Filters by document, area and status |

The browser calls the API directly, except for saved cases: those go through the website, because their key is a cookie. (With `NEXT_PUBLIC_API_URL=same-origin`, everything goes through it.) If the backend is not at `http://127.0.0.1:8000`, copy [frontend/.env.example](../frontend/.env.example) to `frontend/.env.local`, set `NEXT_PUBLIC_API_URL`, and restart or rebuild. If the website itself reaches the backend under another address, also set `API_PROXY_URL`. The backend must list the address of the frontend in `CORS_ORIGINS`; ports 3000 on `localhost` and `127.0.0.1` are allowed by default.

## AI help (optional)

1. Create a key in [Google AI Studio](https://aistudio.google.com/apikey).
2. In `backend/.env`, set `GEMINI_API_KEY` and `GEMINI_MODEL=gemini-3.5-flash-lite`. The file is ignored by Git. Never put the key into a `NEXT_PUBLIC_` variable or into chat.
3. Restart the backend. On `/demo`, **Describe it in your own words** now appears.

Check the key and the model with invented stories. This sends 8 requests to Google:

```bash
cd /c/dev/deadlock/backend
.venv/Scripts/python.exe -m live.check_gemini
```

Descriptions go to Google. Without billing on the key's project, Google may use them to improve its products and asks not to submit personal information. Therefore only the fictional demonstrations can be described, with invented stories, until the terms and billing have been reviewed (`AI_REAL_CASES=false`). See [Privacy](../backend/app/extraction/README.md#privacy).

## API example

Swagger UI: http://localhost:8000/docs. This runs a complete example with synthetic data (plan, refusal, new evidence, comparison):

```bash
cd /c/dev/deadlock/backend
.venv/Scripts/python.exe -m app.walkthrough
```

Settings are in [backend/.env.example](../backend/.env.example).

## Try the engine

From `backend`, in Git Bash. The data is synthetic.

```bash
.venv/Scripts/python.exe -m app.demo --tour                               # guided selection
.venv/Scripts/python.exe -m app.demo                                      # list scenarios
.venv/Scripts/python.exe -m app.demo cycle_with_exit --have EVIDENCE_A    # what if I still have this?
.venv/Scripts/python.exe -m app.demo refusal_with_alternative --refuse c_fast
.venv/Scripts/python.exe -m app.demo --plan-tour                          # recovery plans
.venv/Scripts/python.exe -m app.demo plan_choices --plan balanced         # or fastest, cheapest, fewest_visits
.venv/Scripts/python.exe -m app.demo --official --goal PAN_CARD           # real rules; none for PAN is verified yet
```

Add `--json` for the full result.

## Check before committing

```powershell
powershell -ExecutionPolicy Bypass -File scripts\check.ps1
```

Tests with a database create their own and drop it afterwards. They never open yours. Without PostgreSQL, run the others from `backend`: `.venv/Scripts/python.exe -m pytest -m "not db"`.

The browser tests walk through the demonstrations and the example cases with real rules, with the Chrome or Edge already installed. Start backend and frontend first, then:

```bash
cd /c/dev/deadlock/frontend
npm run test:e2e     # screenshots in e2e/screenshots
```

They use a recorded AI answer. To ask the real service, which sends one request and can answer differently each time:

```bash
AI_LIVE=1 node e2e/describe.mjs
```

### Saved cases and applications in real browsers

Three walkthroughs: saved cases; applications in progress, the checklist and the PDF; attacks and accessibility. They restart the backend, cut off the database and let a month pass. So they have a stack of their own, with a database that exists only for the test. Yours is not opened. They take about five minutes. Three terminals:

```bash
# 1. Test backend on port 8100. Ctrl+C also deletes its database.
cd /c/dev/deadlock/backend
.venv/Scripts/python.exe -m tests.saved_cases_stack

# 2. Frontend for that backend
cd /c/dev/deadlock/frontend
NEXT_PUBLIC_API_URL=http://127.0.0.1:8100 npm run build
npx next start -p 3100

# 3. The walkthroughs, one after the other
cd /c/dev/deadlock/frontend
npm run test:e2e:saved
```

Afterwards run `npm run build` once more, so that the frontend uses your own backend again.

All seven walkthroughs with one command, on any system. It builds the website, starts a test backend with a database of its own, and ends both again:

```bash
cd /c/dev/deadlock/frontend
npm run test:e2e:all                   # about ten minutes
node e2e/all.mjs saved security        # only some
```

### Real rules as if they were approved

**Test only.** This backend treats the rules that await review as verified, in memory, to check that planning works with them. It says nothing about whether they are correct.

```bash
cd /c/dev/deadlock/backend
.venv/Scripts/python.exe -m uvicorn --factory tests.approved:server --port 8000   # instead of the normal one
cd ../frontend && TEST_APPROVAL=1 node e2e/real-rules.mjs
```

### Speed

```bash
cd /c/dev/deadlock/backend
.venv/Scripts/python.exe -m benchmarks.application   # the whole app over HTTP, two minutes
.venv/Scripts/python.exe -m benchmarks.sizes         # larger and larger problems, about 15 minutes
```

Results and limits: [docs/PERFORMANCE.md](PERFORMANCE.md).
