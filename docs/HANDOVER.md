# Handover: putting DEADLOCK online

> **The [live site](https://deadlock-lac-six.vercel.app/) runs on free hosting at Vercel, Render and Neon.** For that, see [FREE_DEPLOYMENT.md](FREE_DEPLOYMENT.md). This page is about the other way, one Linux server of your own.

For the teammate who deploys it. You need experience with a Linux server and Docker, but no knowledge of this code. Read this first, then follow [DEPLOYMENT.md](DEPLOYMENT.md).

## In short

- DEADLOCK plans how to recover several lost documents when one needs another. A person enters what was lost, and gets an ordered plan, or an explanation of what blocks it.
- **Your part is the actual cloud deployment.** The code, tests, images and scripts are ready. For this way nothing has been set up: there is no server, domain or certificate.
- **Deploy the tag `v1.0.0-rc.2`**, or a newer release tag if there is one. It is a release candidate: complete and tested, but nobody has run it on a server of our own. The free hosting came after this tag. What you find there decides whether it becomes `v1.0.0`.
- **You need a Linux server.** The computer on which this was developed runs Windows without Docker, so the server scripts do not work there. See [Working on the development computer](#working-on-the-development-computer).
- You never have to combine feature branches. They all reach `develop` and then `main` through pull requests.
- **The public site is mainly for fictional demonstrations.** Two real rules have been verified by a person, both for Aadhaar. For everything else, real cases show unverified leads, never a plan.
- Descriptions of real people for the AI service are switched off. Leave it that way.

## Facts

| | |
|---|---|
| Repository | https://github.com/parrv-jain/DEADLOCK |
| Branches | `main` stable, `develop` integration, `feature/*` work in progress |
| Website | Next.js 16, React 19, TypeScript, Node.js 24 |
| Backend | Python 3.12, FastAPI, OR-Tools, NetworkX |
| Database | PostgreSQL 17, only for saved cases |
| AI | Gemini, optional |
| Server | Docker Compose with Caddy, on one Linux server |
| How it fits together | [ARCHITECTURE.md](ARCHITECTURE.md) |

**What works:** demonstrations, planning, explaining deadlocks, replanning after a refusal, applications in progress, checklist, print and PDF, saved cases without an account, descriptions in English, Hindi and Hinglish for demonstrations.

**What was tested, and where:** [CI.md](CI.md) lists the automatic checks. They include the whole path of an installation with containers, on a temporary machine under `localhost`. **What nobody has tested:** a public domain, a public certificate, a firewall, real visitors, backups at a second place.

## From beginning to end

1. [ ] Get access to the repository with your own account
2. [ ] Rent a Linux server (2 processors, 4 GB of memory, encrypted disk) and a domain name
3. [ ] Point the domain to the server. In the provider's firewall, open 80, 443 and your own way in, nothing else
4. [ ] Install Docker Engine 27 or newer, and Git
5. [ ] On the server, clone the repository and check out `v1.0.0-rc.2`
6. [ ] `cd deploy && ./deadlock.sh init`, then set `SITE_ADDRESS` in `.env`
7. [ ] Make a key pair for backups on your own computer, and set `BACKUP_RECIPIENT`
8. [ ] Optional: set `GEMINI_API_KEY`, with a key made only for this server
9. [ ] `./deadlock.sh start`
10. [ ] `./deadlock.sh check`: nothing to fix, and look at every `confirm` line yourself
11. [ ] `./deadlock.sh smoke`
12. [ ] Set up the daily backup, its copy elsewhere, and a message when it or the site fails
13. [ ] Restore one backup from that copy
14. [ ] Go through [Before the first visitor](DEPLOYMENT.md#before-the-first-visitor)
15. [ ] Give the address to the team

## Working on the development computer

That is the Windows computer with `C:\dev\deadlock`. It has neither Docker nor WSL.

**To put the app online from there**, use it only as a keyboard for the server. Open a terminal, sign in with `ssh <user>@<server>`, and run every command of [DEPLOYMENT.md](DEPLOYMENT.md) in that session. The server gets the code from GitHub, and nothing is copied from this computer.

**To show the app on that computer only**, for a presentation, end the development servers and use two terminals (Git Bash). It is then at http://localhost:3000, for nobody else:

```bash
# 1. Backend. PostgreSQL has to run for saved cases: see docs/LOCAL_SETUP.md
cd /c/dev/deadlock/backend && .venv/Scripts/python.exe -m uvicorn app.main:app --port 8000
# 2. Website
cd /c/dev/deadlock/frontend && npm run build && npm run start
```

**Do not make that computer itself a public server**, for example with a tunnel or an open port in the router. There it has no HTTPS and no proxy, and the backend uses the administrator of the database. Nothing of this was tested for visitors.

Leave these alone there:

- `backend/.env`: the owner's own password and Gemini key. Do not copy, send or show it. The server makes its own passwords, and needs its own Gemini key
- `C:\dev\tools\pg17`: the development database
- Git and `gh` are signed in with the owner's account. Do not push with it

## Settings

You set these in `deploy/.env`. The script makes the passwords. All others have safe defaults: [table](DEPLOYMENT.md#3-settings).

- [ ] `SITE_ADDRESS`: required
- [ ] `OWNER_PASSWORD`, `APP_PASSWORD`: made by `init`. Keep a copy in a password manager
- [ ] `BACKUP_RECIPIENT`: public key for backups
- [ ] `GEMINI_API_KEY`: optional

**No secret is in the repository**, and none may get there. Never send `.env` by chat or mail. You get no password from the developers: a server makes its own.

## Database and migrations

`start` and `update` create the database, run the migrations and set the role of the backend. You run nothing by hand. The tables are at revision `0003`. Two roles exist: `deadlock_owner` for migrations and backups, `deadlock_app` for the running backend. Never give the backend the first one.

## Rules for running it

- **One backend process.** Limits for visitors count in its memory. A second one would double every limit.
- Set up HTTPS, firewall and backups **before** the address becomes public, not after.
- Never publish the ports 3000, 5432 or 8000.
- Do not run `docker compose down -v`. It destroys all saved cases.

## Who does what afterwards

| Task | How often | Who |
|---|---|---|
| Backup | Daily, automatic once you set it up | Operator |
| Copy elsewhere, deleted after 7 days | Daily | Operator |
| Trial restore from the copy | Every few months | Operator |
| Delete expired cases | Daily, built in | Backend |
| Updates of the server and Docker | Weekly | Operator |
| Updates of the app | With each release | Developers release, operator runs `update` |
| Findings about dependencies | Weekly check in CI | Developers |

## Try it on your own computer first

- Windows, for development: [local setup](LOCAL_SETUP.md).
- Linux with Docker, as on a server: steps 5 to 11 with `SITE_ADDRESS=localhost` and `BACKUP_FOLDER` in your home folder. Your browser warns about the certificate, because Caddy made it itself. For the smoke test:

  ```bash
  docker compose cp proxy:/data/caddy/pki/authorities/local/root.crt /tmp/ca.crt && chmod 644 /tmp/ca.crt
  ./deadlock.sh smoke --ca /tmp/ca.crt
  ```

## Automatic checks

GitHub Actions tests every pull request into `develop` and `main`. It does not deploy, and has no access to your server. Deploy only a commit whose checks are green. Details: [CI.md](CI.md).

## Known limits

- Only 2 of 35 real rules are verified: 25 are drafts and 8 await review
- There are no accounts. A saved case opens only in the browser that saved it, and nobody can restore a lost key
- One server, one backend process. If the server is down, the site is down
- Caddy and the app limit single visitors. They do not stop a flood from many addresses
- The security review was done by the team itself, not by an outside person ([SECURITY.md](../SECURITY.md))
- Before anybody enters a real case, a privacy notice with the operator's name is needed ([PRIVACY.md](PRIVACY.md#before-real-people-use-it))

Problems while installing: [When something goes wrong](DEPLOYMENT.md#when-something-goes-wrong). Then ask the developers, and send the output of `./deadlock.sh status` and `./deadlock.sh check`. Neither contains a password.
