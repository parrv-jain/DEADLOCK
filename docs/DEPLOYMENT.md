# Deployment

How to put DEADLOCK on the internet safely, once the owners decide to. For whoever operates it.

**Nothing here has been set up.** No server, domain, certificate or scheduled job exists. What was tested on 30 December 2026, on one computer: option A in a real browser, with a small test proxy and a temporary certificate (cookie, headers, limits behind one proxy, no developer pages), the database role, clean-up, backup and restore. The examples for Caddy and nginx were not run.

## Recommended shape

One address for everything, and one entrance:

```
internet ──HTTPS──> reverse proxy ──/api/──> backend  127.0.0.1:8000 ──> PostgreSQL 127.0.0.1:5432
                                  ──/─────> website  127.0.0.1:3000
```

- The website and the API share one origin, so the cookie is never sent across sites and CORS is not needed.
- Only the proxy listens on the internet. Close ports 3000, 5432 and 8000 in the firewall.
- **Run one process of the backend.** Its limits are counted in memory. For more visitors, take more processors and raise `MAX_CONCURRENT_PLANS`, not more processes.

| Option | Suits | Watch out |
|---|---|---|
| **A. One small Linux server** with Caddy or nginx, both apps, PostgreSQL | A public demonstration, and the shape above | You maintain the system, updates and backups |
| **B. Website at a Next.js host, backend and database at others** | Less to maintain | The backend is public then. Check how many proxies add to `X-Forwarded-For`, and that the host uses the finished `routes-manifest.json`, or every page stays blank. Untested |
| **C. No server**: show it on a laptop | The hackathon presentation | Nobody else can try it |

A plan takes one processor for up to 10 seconds in the worst case, and 0.1 seconds for the demonstrations. The backend used about 200 MB of memory under load. Start with 2 processors and 2 GB. See [PERFORMANCE.md](PERFORMANCE.md).

## What to copy

`backend/app`, `backend/migrations`, `backend/alembic.ini`, `backend/scenarios`, `backend/ops`, `backend/pyproject.toml`, `backend/requirements.lock`, `rules`, and **`backend/tests/fixtures/rules`, which holds the demonstrations**. Without the last one, `/demo` is empty. Keep the folders as they are in the repository.

## Settings

Backend, as environment variables or in `backend/.env`, readable only by its user. All settings: [.env.example](../backend/.env.example).

| Variable | Value | Why |
|---|---|---|
| `DATABASE_URL` | Address with the role of [database_roles.sql](../backend/ops/database_roles.sql) | Leave it out for a demonstration without saving. For a server elsewhere, add `?sslmode=verify-full` |
| `CORS_ORIGINS` | `https://your.address`, nothing else | Also switches on `Secure` cookies and HTTPS headers, and hides the API pages for developers |
| `TRUSTED_PROXY_HOPS` | `1` for option A | Number of our own proxies that add to `X-Forwarded-For`. Too high lets visitors invent addresses. Too low makes all share one limit |
| `CLEANUP_EVERY_HOURS` | `24` | Or a daily job, see below |
| `GEMINI_API_KEY`, `GEMINI_MODEL` | Optional | Only here, never in the website |
| `AI_REAL_CASES` | `false` | Until the provider's terms are reviewed |

Website, **when building**:

| Variable | Value |
|---|---|
| `NEXT_PUBLIC_API_URL` | `same-origin`. Every `NEXT_PUBLIC_` value is visible to everybody |
| `API_PROXY_URL` | Address of the backend as seen from the website, for example `http://127.0.0.1:8000` |

## First installation

```bash
# Database, as its owner. The role gets its password with \password, not in a command.
cd backend
python -m pip install -r requirements.lock && python -m pip install --no-deps -e .
DATABASE_URL="<address of the owner>" python -m alembic upgrade head
psql "<address of the owner>" -v app_role=deadlock_app -f ops/database_roles.sql

# Is everything fit for the internet? Ends with an error if something must be fixed.
python -m app.check_production

# Backend. Uvicorn's own access log contains addresses of visitors, so it is off.
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --no-access-log --no-proxy-headers

# Website. Use `npm run build`, not `next build`: it also pins the scripts of each page.
cd ../frontend && npm ci && NEXT_PUBLIC_API_URL=same-origin API_PROXY_URL=http://127.0.0.1:8000 npm run build
npx next start -H 127.0.0.1 -p 3000
```

Run both as services of their own user without administrator rights, and let the system start them again after a failure.

Example for Caddy, which also gets the certificate and replaces an invented `X-Forwarded-For`:

```
your.address {
    handle /api/* {
        reverse_proxy 127.0.0.1:8000
    }
    handle {
        reverse_proxy 127.0.0.1:3000
    }
}
```

With nginx, set `proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;`, `client_max_body_size 64k`, `proxy_read_timeout 70s`, redirect HTTP to HTTPS, and leave cookies, bodies and addresses out of the access log. Add a limit on connections for each address at the proxy: the app cannot see floods below HTTP.

`/health` is outside `/api/` on purpose, so visitors do not reach it.

## PostgreSQL

- Listen only on this computer or a private network. Password method `scram-sha-256`. Encrypt the connection if it leaves the computer, and encrypt the disk.
- Two roles: the owner for migrations and backups, `deadlock_app` for the server. The second cannot change old plans, change tables or create anything.
- **Keep private values out of its log.** By default, PostgreSQL writes a refused row with all its values into its log; this was reproduced on a test server. Set these, then `SELECT pg_reload_conf()`:

  ```sql
  ALTER SYSTEM SET log_error_verbosity = 'terse';
  ALTER SYSTEM SET log_parameter_max_length_on_error = 0;
  ALTER SYSTEM SET log_parameter_max_length = 0;
  ```

  The app sends values apart from statements, so these are enough for it. Statements typed by hand can still appear in full.

## Health

| Address on the backend | Meaning | Use |
|---|---|---|
| `/health/live` | The process answers | Restart it if not |
| `/health/ready` | 200 if planning works. Also reports the database (`ok`, `unavailable`, `needs_migration`, `not_configured`) and AI (`configured`, `not_configured`, `off`, `failing`) | Send visitors here or not |
| `/health` | 503 unless the database is ready | Alarm |

Planning works without the database and without AI. So do not take the site down because of them.

## Daily clean-up

Expired cases cannot be opened, but they stay in the database until something deletes them. Choose one:

- `CLEANUP_EVERY_HOURS=24`: the backend does it itself, when it starts and then daily. If it fails, it logs that and tries again after 15 minutes.
- A daily job: `python -m app.cleanup_sessions`. It ends with an error if it did not work. `--dry-run` only counts.

Both delete only what has expired, unused keys, and copies of rules that no plan needs. Running it twice or at the same time does no harm.

## Backups

| Question | Recommendation |
|---|---|
| How often | Daily, and before every migration. So at most one day is lost |
| How | `python -m app.backup create --folder /var/backups/deadlock`, as the owner of the database |
| Encryption | Before a copy leaves the server, for example `age -r <public key> -o file.dump.age file.dump`. Keep the private key elsewhere |
| Who can read them | Only the operator. They contain all saved cases |
| Where | A second place that does not fail together with the server |
| How long | **At most 7 days**: `python -m app.backup prune --folder ... --days 7`. It always keeps the newest. Deleted cases live on in backups until then. Also set this at the second place |
| Do they work | `python -m app.backup verify FILE`, after each backup or weekly. It restores into a new database, counts, and drops it again |

The tool refuses to write into the project folder, never touches an existing database, and prints no content. Encryption, copies elsewhere and the schedule are not part of it.

### After a restore

```bash
python -m app.backup restore FILE --into deadlock_restored      # never over an existing database
psql "<address of the owner, database deadlock_restored>" -v app_role=deadlock_app -f ops/database_roles.sql
python -m alembic upgrade head        # with the address of the restored database, if it is older
python -m app.cleanup_sessions        # before visitors come back: removes what has expired since
```

Then point `DATABASE_URL` to it and restart. Cases that people deleted after the backup are back. The app keeps no list of deleted cases, on purpose, so say so on the website and keep backups for a short time.

If the server is lost together with the second place, saved cases are lost. Rules, demonstrations and the program are in Git.

## Update and rollback

1. Run `scripts\check.ps1` and the browser walkthroughs for the version.
2. Make and verify a backup.
3. Run migrations as the owner, then `ops/database_roles.sql` again if there is a new table.
4. Start the new backend, look at `/health/ready`, then replace the website.
5. To go back, start the previous version of both. If the migration changed tables, go back with `alembic downgrade <revision>` only if its description says that no data is lost. Otherwise restore the backup.

Pages are not kept by caches (`no-cache`), so visitors get the new version with their next page.

## Secrets

`DATABASE_URL` and `GEMINI_API_KEY`, only on the server, each with as few rights as possible. Different ones for development and production. If one leaks: replace it, restart, and look at the log. A leaked database password also means that all saved cases may have been read.

## Logs

The backend writes one line for each request to the error output, without addresses or contents. Keep it for 14 days or less. Look for many 429 and 503, for `storage`, and for `not done` from the clean-up.

## Before the first visitor

- [ ] `python -m app.check_production` reports nothing to fix
- [ ] HTTPS works, HTTP redirects, ports 3000, 5432 and 8000 are closed from outside
- [ ] From two networks: one of them reaches its limit, the other does not
- [ ] The cookie after saving is called `__Host-deadlock_key` and has `Secure`
- [ ] `npm run test:e2e` with `SITE_URL` set to the new address
- [ ] A backup was made, encrypted, copied, and restored from the copy
- [ ] Clean-up has run once
- [ ] A person is told when `/health/ready` fails
- [ ] A privacy notice names the operator ([PRIVACY.md](PRIVACY.md#before-real-people-use-it))
- [ ] The website says that it shows fictional demonstrations, as long as no rule is verified
