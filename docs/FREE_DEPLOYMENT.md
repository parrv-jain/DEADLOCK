# Free deployment: Vercel, Render and Neon

How to put DEADLOCK online for Rs 0, from a Windows computer with the project in `C:\dev\deadlock`. Allow about an hour. The other way, one Linux server with everything on it, is in [DEPLOYMENT.md](DEPLOYMENT.md).

**The live site runs this way since 31 December 2026:** https://deadlock-lac-six.vercel.app/ with the backend `https://deadlock-api-07zb.onrender.com`. Its smoke test passed all 6 checks, and the backend answers 403 to everybody but the website. What was tried before that is [at the end](#what-was-tested).

```
browser ──https──> Vercel: website ──https + secret──> Render: backend ──TLS──> Neon: PostgreSQL
                   Next.js, /api/v1/...                FastAPI, rules, solver    saved cases
                                                               └──> Gemini (only fictional cases)
```

The browser only ever talks to the website. The website's server passes `/api/v1/...` on to Render and adds a secret. Render answers nobody else. So the cookie of saved cases stays `HttpOnly`, `Secure` and on one site, and no secret reaches the browser.

Do the steps in this order: **Neon, Render, Vercel, test.** You need:

- accounts at [neon.com](https://neon.com), [render.com](https://render.com) and [vercel.com](https://vercel.com). Sign in to Render and Vercel with the GitHub account that owns the repository. Choose only what is called Free or Hobby. If a page asks for a card, stop and check which plan is selected
- a Gemini API key from [aistudio.google.com/apikey](https://aistudio.google.com/apikey), in a project without billing. Better a new one than the one on your computer
- a password manager for three secrets: the owner's address of the database, the server's address of the database, and the proxy secret

Never put a secret into a file of the repository, a chat or a screenshot.

## 1. Create the Neon database

In the Neon console, **New project**:

| Setting | Value |
|---|---|
| Plan | Free |
| Project name | `deadlock` |
| Postgres version | **17** (not the preselected newest one: 17 is what was tested) |
| Region | AWS, Singapore (`ap-southeast-1`), the same place as Render. If it is not offered, take the nearest, and choose Render's and Vercel's region to match |

Then get the owner's address: **Connect** at the top, and in the window:

| Setting | Value |
|---|---|
| Database | `neondb` |
| Role | `neondb_owner` |
| **Connection pooling** | **Off**. It is on at first. The address must not contain `-pooler` |

Copy the address with **Copy snippet**. It looks like `postgresql://neondb_owner:{PASSWORD}@ep-....aws.neon.tech/neondb?sslmode=require&channel_binding=require`. Keep the part after the `?`: it demands encryption, and proof that the server is the real one.

Why not the pooled address: it refuses the time limits that the app sets for each connection. The backend is one process with at most 8 connections, and Neon's smallest computer allows about 100.

## 2. Roles and migrations

Two roles, so that a break-in at the backend cannot change tables or old plans:

| Role | Used by | May |
|---|---|---|
| `neondb_owner` | You, on this computer, for migrations | Everything in this database |
| `deadlock_app` | Render | Read and write saved cases. Not change tables or history |

In PowerShell on your computer:

```powershell
cd C:\dev\deadlock
git checkout main
git pull
powershell -ExecutionPolicy Bypass -File scripts\cloud-database.ps1
```

Paste the owner's address when it asks. Nothing appears while you paste. The script creates the tables (`alembic upgrade head`), creates `deadlock_app` with a new random password, tries it, and **puts the address for Render on the clipboard**. Save that address in your password manager now. It prints no password, writes none to a file, and does not touch your local database. Nothing from your computer is uploaded.

It ends with `Done.` Running it again gives `deadlock_app` a new password, which Render then needs too.

<details><summary>The same by hand</summary>

```powershell
cd C:\dev\deadlock\backend
$env:DATABASE_URL = Read-Host "Owner's direct address"
.venv\Scripts\python.exe -m alembic upgrade head
$env:APP_PASSWORD = Read-Host "New password for deadlock_app, 40 or more random letters and digits"
C:\dev\tools\pg17\pgsql\bin\psql.exe $env:DATABASE_URL -f ops/app_role.sql
Remove-Item Env:DATABASE_URL, Env:APP_PASSWORD
```

The address for Render is the owner's address with `deadlock_app` and that password instead of the owner's.
</details>

**Later migrations:** run the same script again *before* the new version goes online, and put the new address into Render. Or, to keep the password, only the first three lines of "by hand", then `Remove-Item Env:DATABASE_URL`. The backend never migrates by itself: it has no right to.

## 3. Create the Render web service

In the Render dashboard: **New > Blueprint**, connect GitHub, allow access only to `parrv-jain/DEADLOCK`, and choose it. Render reads [render.yaml](../render.yaml).

| Setting | Value |
|---|---|
| Blueprint name | `deadlock` |
| Branch | `main` |
| Blueprint path | `render.yaml` |

It then asks for three values, described in [step 5](#5-render-environment-variables). Then **Deploy Blueprint**. The first build takes several minutes.

At the end, note the address at the top of the service, for example `https://deadlock-api.onrender.com`. If the name was taken, Render has added something to it. `<address>/health/live` must show `{"status":"ok"}`, and `<address>/api/v1/health` must **refuse** with "This address answers only the DEADLOCK website."

## 4. Render settings, if you create it by hand

Only if the Blueprint is not available: **New > Web Service**, connect the repository, and set:

| Setting | Value |
|---|---|
| Name | `deadlock-api` |
| Language | **Docker** |
| Branch | `main` |
| Region | Singapore |
| Root Directory | *(empty)* |
| Instance Type | **Free** |
| Dockerfile Path | `./deploy/backend.Dockerfile` |
| Docker Build Context Directory | `.` |
| Docker Command | *(empty)* |
| Pre-Deploy Command | *(empty)* |
| Health Check Path | `/health/live` |
| Auto-Deploy | After CI Checks Pass |

There is no build or start command: the Dockerfile has both. Its last stage starts **one** worker on `0.0.0.0` and the port that Render gives in `PORT`. Never set `PORT` yourself, and never add instances or workers: the limits for visitors count in the memory of one process.

The health check is `/health/live` on purpose. `/health/ready` asks the database each time, which would keep Neon awake and use up its free hours.

## 5. Render environment variables

**You enter these** (service > **Environment**):

| Name | Value |
|---|---|
| `DATABASE_URL` | The address that the script put on the clipboard: `postgresql://deadlock_app:{APP_PASSWORD}@ep-....aws.neon.tech/neondb?sslmode=require&channel_binding=require`. **Never the owner's** |
| `CORS_ORIGINS` | The website, exactly as browsers show it, without a slash at the end: `https://{PROJECT}.vercel.app`. You learn it in step 6. Until then, enter the name that you plan |
| `GEMINI_API_KEY` | `{GEMINI_KEY}` |

**Made by Render** with the Blueprint:

| Name | Value |
|---|---|
| `API_PROXY_SECRET` | A random secret. Copy it for step 8. By hand: let your password manager make one of 40 or more letters and digits |

**Set by the Blueprint.** By hand, enter them all:

| Name | Value | Why |
|---|---|---|
| `TRUSTED_PROXY_HOPS` | `0` | The website reports a visitor's address. No header of a visitor is believed. The backend does not start with another value |
| `GEMINI_MODEL` | `gemini-3.5-flash-lite` | |
| `AI_REAL_CASES` | `false` | **Do not change.** Only fictional cases may be described |
| `MAX_CONCURRENT_PLANS` | `1` | A tenth of a processor |
| `DATABASE_POOL_SIZE` | `2` | Connections kept open |
| `DATABASE_MAX_OVERFLOW` | `6` | More when busy: 8 at most |
| `DATABASE_POOL_TIMEOUT_SECONDS` | `10` | |
| `DATABASE_CONNECT_TIMEOUT_SECONDS` | `10` | Neon sleeps after 5 minutes and needs a moment |
| `CLEANUP_EVERY_HOURS` | `24` | See [Daily clean-up](#daily-clean-up) |
| `SESSION_RETENTION_DAYS` | `30` | |

Everything else keeps its tested default.

## 6. Create the Vercel project

In the Vercel dashboard: **Add New > Project**, connect GitHub, allow access only to this repository, and **Import** it. Set everything in steps 6 to 8 *before* you press **Deploy**.

| Setting | Value |
|---|---|
| Vercel Team | Your own Hobby account |
| Project Name | `deadlock-recovery`, or another free name. It becomes the address |

After the first deployment, look at **Settings > Domains**. If the address differs from `CORS_ORIGINS` at Render, correct it **there**. Saving answers 403 until both are the same.

## 7. Vercel root directory and build settings

| Setting | Value |
|---|---|
| Framework Preset | Next.js |
| **Root Directory** | **`frontend`** |
| Build Command | `npm run build` (from [vercel.json](../frontend/vercel.json)). **Never `next build` alone**: browsers would refuse the scripts, and pages stay blank |
| Install Command | `npm ci` (from `vercel.json`) |
| Output Directory | *(default)* |
| Node.js Version | 24.x |
| Function region | Singapore, `sin1` (from `vercel.json`) |
| Production Branch | `main` |

`vercel.json` also says that only `main` is deployed. Previews of other branches would have another address, which the backend refuses, and would hold the secret.

Leave **Vercel Analytics** and **Speed Insights** off. The app promises no tracking, and its security policy blocks foreign scripts.

## 8. Vercel environment variables

Tick only **Production** for each.

| Name | Value | Seen by browsers |
|---|---|---|
| `NEXT_PUBLIC_API_URL` | `same-origin` | Yes, harmless |
| `NEXT_PUBLIC_API_MAY_SLEEP` | `true` | Yes, harmless |
| `API_PROXY_URL` | `https://{SERVICE}.onrender.com`, from step 3, without a path | No |
| `API_PROXY_SECRET` | `{PROXY_SECRET}`, the same as at Render. Mark it **Sensitive** | No |
| `NEXT_ENABLE_ADAPTER` | `0` | No |

Never give a secret a name that starts with `NEXT_PUBLIC_`. The database address and the Gemini key do **not** belong here at all.

`NEXT_ENABLE_ADAPTER=0` keeps Vercel from reading the page headers before the build has finished them. If it did, the build would stop with "an adapter has read the headers already" instead of publishing blank pages.

The build also stops, and names the setting, if one of the first four is missing or leads to `localhost`. After changing a variable, redeploy: **Deployments > ... > Redeploy**.

## 9. Secure communication between Vercel and Render

Nothing more to set up once `API_PROXY_SECRET` is the same at both places. What it does:

- The website's server adds `X-Deadlock-Proxy` (the secret) and `X-Deadlock-Visitor` (the address that Vercel saw) to each request. It passes on only five headers of the visitor, and replaces anything that a visitor invents.
- The backend compares the secret in constant time. Without it, every address but `/health/live` answers 403.
- Limits count for each visitor, not for Vercel as a whole.
- Checks of the origin and the cookie work as before, now with the address in `CORS_ORIGINS`.

**To change the secret:** make a new one, set it at Render, set it at Vercel, redeploy Vercel. In between, the site says that the service cannot be reached. Do it at once if the secret may have leaked.

## 10. Test the deployed application

1. Open `https://{PROJECT}.vercel.app/demo`. The first time, "The planning service is starting" may stay for about a minute, sometimes longer. Then the demonstrations appear by themselves.
2. Then, from your computer:

   ```powershell
   cd C:\dev\deadlock\backend
   .venv\Scripts\python.exe -m app.smoke_test https://{PROJECT}.vercel.app
   ```

   It must say `6 of 6 checks passed.` It checks the protections of the pages, plans a fictional case and plans it again after a refusal, and saves, opens and deletes a case. It leaves nothing behind.
3. Nobody gets past the website. This must print `403`:

   ```powershell
   curl.exe -s -o NUL -w "%{http_code}`n" https://{SERVICE}.onrender.com/api/v1/health
   ```

4. The settings of the database, with the address of `deadlock_app`:

   ```powershell
   $env:DATABASE_URL = Read-Host "Address of deadlock_app"
   .venv\Scripts\python.exe -m app.check_production | Select-String "database|role|tables|Neon"
   Remove-Item Env:DATABASE_URL
   ```

   Expected: `ok` for the tables, both lines about the role and the encryption, and `confirm` about Neon's logs. Run like this, the command judges only the database. The other lines describe your computer.
5. In the browser: load a demonstration, make a plan, save it, close the browser, open **My cases**, continue, report a refusal, delete the case.
6. Describe a fictional demonstration in words. Then start a real case: describing it must not be offered.
7. Leave the site alone for 20 minutes and open it again. It must wait, then work.

## What free hosting means here

| | |
|---|---|
| **Render sleeps** after 15 minutes without a visitor | The next one waits. Render says about one minute. The page says so, waits for up to three, and continues by itself. Nothing is sent twice. **Before a presentation, open the site five minutes earlier** |
| Render: 750 hours a month, 512 MB, may restart at any time | Enough for one service. Limits for visitors, also the daily one for AI, start again with each start |
| Neon: 1 GB, 100 hours of computing a month, sleeps after 5 minutes | Saving can take a moment longer. If the hours are used up, planning still works, saving does not |
| Neon keeps only 6 hours of history | **There is no other backup.** To make one: [below](#backup) |
| Vercel Hobby is for personal, not commercial use | A hackathon project fits. Check their terms if that changes |
| Vercel deploys only commits whose author owns the Hobby account | Connect the same GitHub account. If a teammate's commit is blocked, merge it yourself |

Do not keep Render awake with a service that calls it all the time: it uses up the free hours.

### Daily clean-up

Free plans have no scheduled tasks, and none is needed. The backend deletes expired cases each time it starts, and every 24 hours while it runs. If nobody visits for weeks, expired cases stay in the database until the next visit, but **nobody can open them**: every access checks the time. To delete them now:

```powershell
cd C:\dev\deadlock\backend
$env:DATABASE_URL = Read-Host "Address of deadlock_app"
.venv\Scripts\python.exe -m app.cleanup_sessions
Remove-Item Env:DATABASE_URL
```

### Backup

```powershell
cd C:\dev\deadlock\backend
$env:DATABASE_URL = Read-Host "Owner's direct address"
C:\dev\tools\pg17\pgsql\bin\pg_dump.exe --format=custom --file=deadlock-cloud.dump $env:DATABASE_URL
Remove-Item Env:DATABASE_URL
```

The file contains saved cases and is not encrypted. Keep it out of shared folders and delete it after 7 days ([PRIVACY.md](PRIVACY.md)).

### Privacy

- The three companies process saved cases or requests outside India. Before anybody enters a **real** case, a privacy notice must name the operator and them ([PRIVACY.md](PRIVACY.md#before-real-people-use-it)).
- The backend logs no address and no content. Vercel, Render and Neon keep logs of their own, which can contain visitors' addresses.
- Neon decides what its PostgreSQL logs. If the database refuses a row, its content could appear there. The app checks everything before it saves, so this should not happen.

## Updates and going back

Merging into `main` deploys both parts: Render after the checks on GitHub, Vercel at once. If a version has a new migration, run step 2 **before** the merge.

To go back: at Vercel, **Deployments**, an earlier one, **Instant Rollback**. At Render, **Events**, an earlier deploy, **Rollback**. Tables stay as they are.

## When something goes wrong

| Seen | Reason and answer |
|---|---|
| "The planning service is starting" for more than three minutes | Look at **Logs** at Render. If it runs, `API_PROXY_URL` at Vercel is wrong |
| "This address answers only the DEADLOCK website" on the website | `API_PROXY_SECRET` differs. Copy it again, without spaces, and redeploy Vercel |
| Everything works except saving, with 403 | `CORS_ORIGINS` is not exactly the address of the website |
| "Saved cases cannot be reached" | `DATABASE_URL` at Render. In the log, `DatabaseUnavailable`. Run test 4 with the same address |
| Render: `use Neon's direct address` | The address contains `-pooler`. Switch pooling off in Neon's Connect window |
| Render: `TRUSTED_PROXY_HOPS must be 0` | Set it to `0` |
| Neon: `insecure password` | A password of your own was too simple. Use the script |
| Vercel: "Settings of this project at Vercel" | The build names the variable that is missing or wrong |
| Vercel: "an adapter has read the headers already" | `NEXT_ENABLE_ADAPTER` must be `0` |
| Pages are blank | The build command is not `npm run build` |
| Render: `Ran out of memory` | Must not happen with these settings. Check that `MAX_CONCURRENT_PLANS` is `1` |

## What was tested

Before the first deployment, without any account, on 31 December 2026:

| Tried | How |
|---|---|
| Save, resume, change, replan, delete, expiry, and a backend that stops and starts again | A real browser on the production build, with the secret between website and backend. Runs again with every pull request |
| The backend refuses everybody without the secret, and limits count for each visitor | Automatic tests |
| The image that Render builds, with a tenth of a processor and 512 MB | GitHub Actions, on a temporary machine ([trial.sh](../deploy/trial.sh)). It started in 17 seconds, made a plan and used 117 MB |
| The build for Vercel | Vercel's own builder (`@vercel/next` 43.0.2) on this computer. The security policy of all pages was complete, and the secret was in no file |
| `cloud-database.ps1` | A temporary local PostgreSQL 17 that demands encryption and channel binding, and whose owner is no administrator, as at Neon |

**On the live site,** 31 December 2026: the smoke test, all demonstrations of the [demo guide](DEMO_GUIDE.md) and one AI description worked in a real browser. After a pause, Render first answered 502 until it was awake, and the first request to a sleeping database can time out once. Run the smoke test again if that happens. **Not tested:** backups, many visitors at once, and used-up free hours.
