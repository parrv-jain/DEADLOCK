# Deployment

How to run DEADLOCK on one public Linux server. For the person who does it. Start with [HANDOVER.md](HANDOVER.md) for the background. For free hosting at Vercel, Render and Neon, read [FREE_DEPLOYMENT.md](FREE_DEPLOYMENT.md) instead.

**This way is not in use.** The [live site](https://deadlock-lac-six.vercel.app/) runs on [free hosting](FREE_DEPLOYMENT.md). No server of our own exists, with a domain, public certificate or scheduled job. The containers, the proxy and every `deadlock.sh` command below run in GitHub Actions on a machine that is thrown away, with `localhost` as the address and a certificate of Caddy's own ([trial.sh](../deploy/trial.sh)). Never tried: a public domain, its certificate, a firewall, visitors from the internet, and a copy of backups elsewhere.

Windows is for development ([local setup](LOCAL_SETUP.md)). Everything here is for Linux. From a Windows computer, sign in to the server with `ssh` and run the commands there.

## What runs

```
internet ──443──> proxy (Caddy) ──/api/──> backend ──> database (PostgreSQL 17)
                                ──/─────> frontend
```

Four containers on one server. Only the proxy has ports, 80 and 443. The database is in a network of its own that has no way to the internet. The backend uses a database role that cannot change old plans or tables. A fifth container, `tools`, runs only while you give a command, and is the only one with the rights of the owner.

**Always one backend.** Its limits count in its own memory. For more visitors take more processors and raise `MAX_CONCURRENT_PLANS`; never add a second process.

## 1. Before you start

- A Linux server with 2 processors, 4 GB of memory (building the website needs most of it) and 20 GB of disk, encrypted if the provider offers it
- [Docker Engine](https://docs.docker.com/engine/install/) 27 or newer with the Compose plugin, and Git
- A domain name whose DNS entries (A, and AAAA if the server has IPv6) lead to the server. Caddy gets the certificate by itself, which needs ports 80 and 443 to be open
- Read access to the repository, for example a [deploy key](https://docs.github.com/en/authentication/connecting-to-github-with-ssh/managing-deploy-keys)

Close every other port except the one for signing in. **Use the provider's firewall:** ports that Docker publishes pass by `ufw`.

## 2. Get the release

Use a release tag, now `v1.0.0-rc.2`. Never a feature branch.

```bash
sudo install -d -o "$USER" /srv/deadlock
git clone git@github.com:parrv-jain/DEADLOCK.git /srv/deadlock
cd /srv/deadlock
git checkout v1.0.0-rc.2
cd deploy
```

## 3. Settings

```bash
./deadlock.sh init      # makes deploy/.env with two new passwords, readable only by you
nano .env               # set SITE_ADDRESS, for example deadlock.example.org
```

`deploy/.env` is ignored by Git and never enters an image. Keep a copy in a password manager: without `OWNER_PASSWORD`, nobody can migrate or back up.

| Variable | Kind | Meaning |
|---|---|---|
| `SITE_ADDRESS` | **Required**, public | Name of the website, without `https://` |
| `OWNER_PASSWORD` | **Required, secret** | Owner of the database: migrations, backups |
| `APP_PASSWORD` | **Required, secret** | Role of the backend |
| `BACKUP_RECIPIENT` | Recommended, public | Public key that encrypts backups, see [Backups](#11-backups) |
| `GEMINI_API_KEY` | Optional, **secret** | Without it, everything is entered by hand |
| `GEMINI_MODEL` | Optional | `gemini-3.5-flash-lite` |
| `BACKUP_FOLDER`, `BACKUP_DAYS` | Optional | `/var/backups/deadlock`, 7 |
| `DATABASE_NAME` | Optional | Changed only after a restore |
| `SESSION_RETENTION_DAYS`, `SESSIONS_PER_BROWSER`, `CLEANUP_EVERY_HOURS` | Optional | 30, 20, 24 |
| `READS_PER_MINUTE`, `PLANS_PER_MINUTE`, `CHANGES_PER_HOUR` | Optional | For each address: 300, 60, 300 |
| `MAX_CONCURRENT_PLANS`, `SOLVER_TIME_LIMIT_SECONDS` | Optional | 2, 10. Not more plans than processors |

[compose.yml](../deploy/compose.yml) derives the rest. You do not set these yourself:

| Setting of the app | Value on a server | What it does |
|---|---|---|
| `DATABASE_URL` | Built from `APP_PASSWORD` | |
| `CORS_ORIGINS` | `https://` and `SITE_ADDRESS` | There is no separate "production mode". An https address switches on `Secure` cookies and HTTPS headers, and hides the pages for developers |
| `TRUSTED_PROXY_HOPS` | 1 | Limits use the address that Caddy saw |
| `API_PROXY_SECRET` | Not set | Only for hosting where the backend has a public address of its own: [FREE_DEPLOYMENT.md](FREE_DEPLOYMENT.md). Never together with `TRUSTED_PROXY_HOPS` |
| `AI_REAL_CASES` | `false`, fixed | Real people must not be described until the provider's terms were reviewed |
| `NEXT_PUBLIC_API_URL` | `same-origin`, when building | Visible to everybody, like every `NEXT_PUBLIC_` value. Never put a secret into one |
| `API_PROXY_URL` | `http://backend:8000`, when building | |

Settings only for development: `PG_HOME`. All settings of the app with their defaults: [backend/.env.example](../backend/.env.example). To change one that is not in the first table, add it to `backend.environment` in `compose.yml`.

## 4. Start

```bash
./deadlock.sh start
```

This one command, in order:

1. builds the images `deadlock-backend`, `deadlock-frontend` and `deadlock-tools`, named after the commit
2. starts PostgreSQL, which creates the database `deadlock` and its owner on the first start
3. runs the migrations as the owner: `alembic upgrade head`
4. creates the role `deadlock_app`, or gives it the password from `.env`, and sets its rights ([app_role.sql](../backend/ops/app_role.sql))
5. starts backend, website and proxy, and waits until all are healthy
6. runs the configuration check

It can be repeated. A second start changes nothing that is already right.

## 5. Check

```bash
./deadlock.sh check      # the configuration, from inside
./deadlock.sh status     # containers, database, AI
./deadlock.sh smoke      # the website, from outside. Saves a fictional case and deletes it again
```

`check` marks each line. `ok`: verified by the program. `MUST FIX`: do not go public. `advice`: could be better. **`confirm`: the program cannot see this, so you have to.** It never says that a firewall or a backup exists.

Then go through [Before the first visitor](#before-the-first-visitor).

## 6. HTTPS

Caddy gets a certificate for `SITE_ADDRESS`, renews it, and sends HTTP to HTTPS. If that fails, look at `./deadlock.sh logs proxy`. Usual reasons: the DNS entry does not lead here yet, or port 80 is closed.

The proxy also limits bodies to 64 KB and slow requests, replaces an invented `X-Forwarded-For`, and leaves addresses out of its log. It cannot stop a flood from many addresses. If that matters, use a provider with protection against it. A second proxy in front, such as a CDN, adds an address: then set `TRUSTED_PROXY_HOPS` to 2, let only that service reach the server, and tell Caddy to trust it.

## 7. Health

| Question | How |
|---|---|
| Does the public site plan? | `https://<address>/api/v1/health` answers 200. Point your monitoring here |
| Can cases be saved? | `./deadlock.sh status`: `"database":"ok"` |
| Is a container ill? | `./deadlock.sh status`. Docker restarts a container that ended, not one that is only `unhealthy` |

`/health`, `/health/live` and `/health/ready` are not public. Planning works without database and AI, so do not take the site down because of them.

## 8. Logs

```bash
./deadlock.sh logs              # all
./deadlock.sh logs backend
```

One line for each request: time, route, status, duration, a random ID. No address, case or key. Docker keeps at most 50 MB for each container. That is a limit of size, not of time; delete logs that you copy elsewhere after 14 days. Look for many 429 and 503, for `storage`, and for `not done` from the clean-up.

## 9. Daily clean-up

The backend deletes expired cases when it starts and every 24 hours (`CLEANUP_EVERY_HOURS`). Nothing to set up. To do it now: `./deadlock.sh clean`, or `./deadlock.sh clean --dry-run` to count only.

## 10. Update and rollback

```bash
cd /srv/deadlock && git fetch --tags && git checkout <new release tag> && cd deploy
./deadlock.sh update       # builds, makes a backup, migrates, starts, checks
./deadlock.sh smoke
```

The site is away for some seconds. If something is wrong:

```bash
./deadlock.sh rollback     # the images of the version before
cd /srv/deadlock && git checkout <previous release tag>
```

A rollback changes the program, **not the tables**. If the new version had a migration, the old one may answer `needs_migration`: planning works, saving does not. Then either restore the backup that `update` made, or, only if the migration says that no data is lost, run it backwards *before* the rollback:

```bash
RELEASE=$(tail -n 1 .releases) docker compose --profile tools run --rm tools python -m alembic downgrade <revision>
```

Old images stay until you delete them. Keep the last two; `docker images deadlock-backend` lists them.

## 11. Backups

Make a pair of keys once, **on your own computer**, with [age](https://github.com/FiloSottile/age):

```bash
age-keygen -o deadlock-backup-key.txt     # prints the public key: age1...
```

Put the public key into `BACKUP_RECIPIENT`. Keep the file with the private key away from the server, in two places. Without it, no backup can be opened.

```bash
./deadlock.sh backup
```

This writes a dump, restores it on trial into a database that is dropped afterwards, encrypts it, removes the readable file, and deletes backups older than `BACKUP_DAYS`. Without a key it warns and leaves the dump readable.

**You still have to set up:**

- a daily run, for example with `crontab -e`: `17 3 * * * /srv/deadlock/deploy/deadlock.sh backup >> "$HOME/deadlock-backup.log" 2>&1`
- a copy at a second place that does not fail together with this server, also deleted after 7 days. People who delete a case are told that backups may keep it a little longer
- a message to a person when it fails
- a restore on trial from that second place, once before going public and then every few months

Only the user of the containers and `root` can read the folder.

### Restore

A backup is always restored next to the database in use, never over it.

```bash
# On your own computer, with the private key. Then copy the .dump to the server, into BACKUP_FOLDER.
age --decrypt --identity deadlock-backup-key.txt --output deadlock-<time>.dump deadlock-<time>.dump.age

# On the server
sudo chown 10001 /var/backups/deadlock/deadlock-<time>.dump
./deadlock.sh restore deadlock-<time>.dump deadlock_restored
nano .env                  # DATABASE_NAME=deadlock_restored
./deadlock.sh start        # migrates it if it is older, and switches over
./deadlock.sh clean        # what has expired since the backup
sudo rm /var/backups/deadlock/deadlock-<time>.dump
```

Cases that people deleted after the backup are back. The app keeps no list of deleted cases, on purpose. Say so on the website. The old database stays until you delete it.

## 12. Secrets

- **Change `APP_PASSWORD`:** edit `.env`, then `./deadlock.sh start`.
- **Change `OWNER_PASSWORD`:** the database does not read it from `.env` after its first start. Change it there first: `docker compose exec database psql -U deadlock_owner deadlock -c '\password'`, then edit `.env` and run `start`. Letters and digits only.
- **Change the Gemini key:** edit `.env`, then `start`.
- If one leaks, change it at once. A leaked database password also means that all saved cases may have been read.

## 13. Stop, and what deletes data

`./deadlock.sh stop` keeps everything. The saved cases are in the Docker volume `deadlock_database`.

> **These destroy all saved cases, without asking:** `docker compose down -v`, `docker volume rm deadlock_database`, `docker system prune --volumes -a`. No script here runs them. To remove the site for good, use the first one, and delete the backups at both places.

## Without containers

The same parts can run as services of the system. This was tried on one Windows computer with a small test proxy, not on Linux.

```bash
# PostgreSQL 17, only on 127.0.0.1. As its administrator:
#   ALTER SYSTEM SET log_error_verbosity = 'terse';
#   ALTER SYSTEM SET log_parameter_max_length_on_error = 0;
#   ALTER SYSTEM SET log_parameter_max_length = 0;
#   SELECT pg_reload_conf();
# The first one matters most: otherwise a refused row is logged with all its values.
cd backend
python3.12 -m venv .venv && . .venv/bin/activate
python -m pip install --no-deps -r requirements.lock
DATABASE_URL="<address of the owner>" python -m alembic upgrade head
APP_PASSWORD="<password for the server>" psql "<address of the owner>" -f ops/app_role.sql

# With the settings of a server in the environment, see backend/.env.example:
#   DATABASE_URL (role deadlock_app), CORS_ORIGINS=https://..., TRUSTED_PROXY_HOPS=1, CLEANUP_EVERY_HOURS=24
python -m app.check_production
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --no-access-log --no-proxy-headers

# `npm run build`, never only `next build`: it also pins the scripts of each page.
cd ../frontend && npm ci
NEXT_PUBLIC_API_URL=same-origin API_PROXY_URL=http://127.0.0.1:8000 npm run build
npx next start -H 127.0.0.1 -p 3000
```

For the proxy, use [Caddyfile](../deploy/Caddyfile) with `127.0.0.1` instead of `backend` and `frontend`. If the database is on another machine, encrypt the connection: `?sslmode=verify-full`.

The backend needs these folders beside each other as in the repository: `rules`, `backend/app`, `backend/migrations`, `backend/scenarios`, and `backend/tests/fixtures/rules`, **which holds the demonstrations**.

## Before the first visitor

- [ ] `./deadlock.sh check` has nothing to fix, and a person looked at every `confirm` line
- [ ] `./deadlock.sh smoke` passes, from the server and from another computer: `python3 backend/app/smoke_test.py https://<address>`
- [ ] From outside, only ports 80 and 443 answer
- [ ] From two networks: when one reaches its limit, the other still gets answers
- [ ] A backup was made, encrypted, copied elsewhere, and restored from that copy
- [ ] Backups run daily, and a person is told when one or the site fails
- [ ] The disk is encrypted, and few people can sign in to the server
- [ ] A privacy notice names the operator ([PRIVACY.md](PRIVACY.md#before-real-people-use-it))
- [ ] The website says that real rules cover only part of what people need: 2 of 35 are verified

## When something goes wrong

| Seen | Reason and answer |
|---|---|
| `SITE_ADDRESS` or a password "is missing a value" | Run `./deadlock.sh init`, then fill in `deploy/.env` |
| "address already in use" at port 80 or 443 | Another web server runs on the machine. `sudo ss -ltnp` names it. Switch it off, then `start` again |
| Browser warns about the certificate | See [HTTPS](#6-https). A new DNS entry can take a while |
| Pages are blank | The website was built with `next build` alone, so browsers refuse its scripts. Use `npm run build` or `deadlock.sh` |
| "Saving is not available" | `./deadlock.sh status`. `needs_migration`: run `start`. `unavailable`: `./deadlock.sh logs database` |
| `password authentication failed` after editing `.env` | `OWNER_PASSWORD` was changed only there, see [Secrets](#12-secrets) |
| Everybody gets "Too many requests" at once | All visitors share one address. Check `TRUSTED_PROXY_HOPS`, and whether another proxy is in front |
| Saving answers 403 | The site was opened under another name than `SITE_ADDRESS`, for example with `www.` |
| `/demo` is empty | `backend/tests/fixtures/rules` is missing on the server |
| The build ends with code 137 | Too little memory. Add swap, or a larger server while building |
| "another version was started before" | You checked out other files. Use `update` instead of `start` |
