# Database

PostgreSQL 17 keeps the cases that people choose to save: the confirmed case, every plan, every event. Only the endpoints under `/api/v1/sessions` use it ([contract](../api/README.md#saved-cases)). Everything else, planning included, keeps nothing and works without a database.

In code a saved case is a *recovery session*. In the app it is called a case.

| Part | Task |
|---|---|
| [session.py](session.py) | Connection pool, transactions, errors, status |
| [models.py](models.py) | Tables. Used only inside this folder |
| [repository.py](repository.py) | Checks the key, then reads and writes the sessions of one browser, inside a transaction |
| [records.py](records.py) | What the rest of the app gets instead of table rows |
| [../services/recovery_sessions.py](../services/recovery_sessions.py) | Create, load, edit, plan, record an event, history, delete |
| [../services/saved_cases.py](../services/saved_cases.py) | Shapes sessions for the API |
| [../api/sessions.py](../api/sessions.py) | Endpoints, cookie, protection against other websites |
| [../cleanup_sessions.py](../cleanup_sessions.py) | Deletes expired sessions |
| [../rules/snapshot.py](../rules/snapshot.py) | Copy and hash of the rules a plan used |
| [../../migrations/](../../migrations/) | Alembic, the only thing that creates or changes tables |

SQLAlchemy runs synchronously with Psycopg 3, like the rest: planning is CPU work, and the planning endpoints already run in FastAPI's thread pool.

## Tables

```
session_owners --< recovery_sessions --< case_revisions --< plans --< plan_options --< plan_actions
                                                             |  \
                                          rule_catalogues >--+   replanning_events (from one plan
                                                                 to the next)
```

| Table | One row is | Key |
|---|---|---|
| `session_owners` | One browser: hash of its access key, expiry | UUID; the hash is unique |
| `recovery_sessions` | A saved case: owner, dataset, scenario, kind of incident, last use, expiry | UUID; owner and request ID are unique |
| `case_revisions` | The complete confirmed case and preferences at one time | session, number |
| `rule_catalogues` | The rules as they were, shared by all sessions | SHA-256 of the content |
| `plans` | One planning result: which case, which rules, which day, outcome | UUID; session and version are unique |
| `plan_options` | The recommended plan (rank 0) or an alternative, with its totals | plan, rank |
| `plan_actions` | One step: route, day, order within the day, duration (0 = at once) | plan, rank, number |
| `replanning_events` | What happened between two plans, and what changed | session, resulting version; session and request ID are unique |

Documents held, answers and goals are in the case. Finished and refused applications are in the `history` of the case. So they have no tables of their own.

**Columns or JSONB.** Columns hold what links rows, what is filtered or listed, and what PostgreSQL can check. JSONB holds complete snapshots that are only read as a whole: the case, preferences, plan result, event, comparison and rules. Each is written from a validated model and validated again when read. `format` says how to read it. A record of an unknown format is an error, never a guess. `plan_options` and `plan_actions` repeat part of the plan snapshot, so that a history can be listed without loading every snapshot.

**Never changed.** Revisions, plans, events and rule copies are only added. The code has no function to change them.

**What PostgreSQL enforces**

- A plan belongs to a case revision of the same session, and an event joins two consecutive plans of it.
- A session, its plans and their rules have the same dataset. Real and fictional rules cannot mix.
- Rules used by a plan cannot be deleted.
- Days and durations are not negative, versions are unique, and each route occurs once per plan.
- Deleting a session deletes everything in it, and nothing else. Deleting an owner deletes its sessions.

Times are stored with a time zone and read as UTC. All lookups start from an owner, a session or a plan and use the index of a key. Cleaning up uses an index on `expires_at`.

## Rules of a saved plan

The YAML files stay the only source of rules. When a plan is saved, a copy of its rule set is stored under the hash of its content, once per content. Nothing turns a copy back into rules for planning, so a copy that says "verified" has no effect.

A saved plan was right for its day. When it is loaded, `PlanCheck` compares it with today:

- `is_current`: the same case, the same rules, and the same rules still count as verified. Only then may the plan be followed.
- `changed_routes`: the rule of a step reads differently now.
- `unusable_routes`: the rule of a step is gone, no longer verified, or its check is too old.

An event on a plan that is not current is refused with `PlanOutdated`. Make a new plan first; the old one stays in the history. The app says why the plan is out of date and offers this in one step. Nothing is planned again without being asked. Before saving, every step is checked once more against the verified rules.

## Saving

Each write reads in one short transaction, plans without any connection, and saves everything in a second transaction. If the case or the newest plan has changed in between, it saves nothing and raises `SessionChanged`. Edits and events name the revision or version they are based on, so nothing is overwritten unseen. Each writer locks the row of its browser first, so two requests of one browser cannot overlap.

Saving a case and recording an event also carry a `request_id`. If the answer was lost and the app sends the same request again, it gets the first result and nothing is stored twice.

| Error | Meaning |
|---|---|
| `OwnerNotFound` | The key is missing, unknown or expired |
| `SessionNotFound` | No such session, somebody else's, or expired. They look the same on purpose |
| `RequestReused` | A `request_id` came back with other content |
| `TooManySessions` | The browser has saved `SESSIONS_PER_BROWSER` cases |
| `SessionChanged` | Something else was saved first. Load again |
| `PlanOutdated` | No plan for the current case and rules. Plan first |
| `InvalidCase` | The case or event does not fit the rules. Nothing was saved |
| `DatabaseUnavailable` | No connection or no answer in time. Nothing was saved |
| `DatabaseError` | Any other failure. Nothing was saved |

One exception: if the connection breaks during the commit itself, the data may have been saved. Loading the session shows it.

## Ownership

There are no accounts. The first case that a browser saves gives it an **access key**: 256 random bits, in a cookie. The key opens all cases of that browser and no others. The database has only its SHA-256 hash.

| Property | Why |
|---|---|
| `HttpOnly` | No script can read it. The app never has the key in `localStorage`, `sessionStorage`, an address or a message |
| `SameSite=Strict` | Not sent with requests that start on another website |
| `Secure`, name `__Host-deadlock_key` | Only over HTTPS, and only set by exactly this host |
| `Max-Age` | `SESSION_RETENTION_DAYS`, renewed by use |

- **A case ID is not a secret and opens nothing.** Every query starts from the owner of the key. Somebody else's case, an expired one and an invented ID give the same answer.
- **The key comes first.** When somebody chooses to save, the app first asks for a key (`POST /key`), then sends the case. If the answer to the save is lost, the browser already has the key, so sending it again finds the first copy. A key that is not used within a day expires.
- **No adopted keys.** A key that the server does not know is replaced by a new one, so nobody can plant theirs.
- **Requests from other websites are refused.** Every change needs an `Origin` from `CORS_ORIGINS`, and no request may be marked cross-site by the browser. CORS does not allow cookies.
- **Deleting the last case** deletes the key, here and in the browser.
- **A lost key cannot be replaced.** Deleting the cookies of the site, a private window or another device means that nobody can open the case any more. The app says so before saving.
- Everybody who uses the same browser profile can open its cases. The app says that, too.

### One address for the website and the API

The cookie belongs to the website, so the browser asks the website for `/api/v1/sessions`, and Next.js passes that on to the backend (`rewrites` in [next.config.ts](../../../frontend/next.config.ts)). It works with different ports and needs no cross-site cookies. In production, a reverse proxy can do the same.

Answers under this address end with `Connection: close`. Next.js otherwise keeps connections to the backend open and sometimes uses one at the moment the backend closes it, which people saw as "Your saved cases cannot be reached".

**Local exception:** if every address in `CORS_ORIGINS` is `http://localhost`, `http://127.0.0.1` or `http://[::1]`, the cookie is called `deadlock_key` and lacks `Secure`, because there is no HTTPS. Any other address switches the protection on. There is no setting to turn it off.

Accounts can follow without changing the plans: add a nullable `account_id` to `session_owners`.

## Retention

A case is deleted `SESSION_RETENTION_DAYS` (default 30) after its last use. Opening it or changing it counts as use, looking at the list does not. An expired case cannot be opened, even before it is removed. The app shows the date, and people can delete a case themselves at any time.

```bash
.venv/Scripts/python.exe -m app.cleanup_sessions --dry-run   # only counts
.venv/Scripts/python.exe -m app.cleanup_sessions             # deletes what has expired, nothing else
```

Schedule it once a day, or set `CLEANUP_EVERY_HOURS=24` and the server does it itself. It is off by default. Both also delete browser keys that have expired and copies of rules that no plan needs, a day after they were made. They work in small steps, skip what another run is deleting, and can be repeated.

## Privacy

Stored: known document, question and route IDs, yes/no answers and numbers up to 999, the kind of incident (one of four), amounts, days, visits, the day an application was handed in and last reported, and results calculated from them. Nothing is stored before the person has read this in the app and chosen to save.

Never stored: ID numbers, application reference numbers, names, contact details, scans, descriptions, AI answers, access keys. There is no column for free text; a test lists every text column. IDs are checked against the rules before anything is written, so something shaped like a PAN is refused. Amounts have at most 9 digits.

A case still says that somebody lost their documents, and in what situation they are. Treat it as personal data.

- Errors and SQLAlchemy logs never contain values.
- PostgreSQL writes a refused row to its own log. [scripts/common.ps1](../../../scripts/common.ps1) therefore starts it with `log_error_verbosity=terse`. **Set the same on any other server**, which needs no restart: `ALTER SYSTEM SET log_error_verbosity = 'terse'`, then `SELECT pg_reload_conf()`. Check it with `SHOW log_error_verbosity`. Older log files keep what they contain.
- `rule_catalogues` contains `verified_by`, the name of the person who checked a rule, as the YAML files do. The API does not show it.

The default setting `log_parameter_max_length_on_error = 0` must stay, too. `python -m app.check_production` checks both.

What to set up before real people use this, with a role for the server that cannot change history ([ops/database_roles.sql](../../ops/database_roles.sql)): [DEPLOYMENT.md](../../../docs/DEPLOYMENT.md).

## Backups

```bash
.venv/Scripts/python.exe -m app.backup create  --folder D:/backups            # not inside the project
.venv/Scripts/python.exe -m app.backup verify  D:/backups/deadlock-....dump   # restores a trial copy, then drops it
.venv/Scripts/python.exe -m app.backup restore D:/backups/deadlock-....dump --into deadlock_restored
.venv/Scripts/python.exe -m app.backup prune   --folder D:/backups --days 7
```

It never changes an existing database. A backup is not encrypted and contains every saved case. How often, where, for how long, and what to do after a restore: [DEPLOYMENT.md](../../../docs/DEPLOYMENT.md#11-backups).

## Settings

`SESSION_RETENTION_DAYS` (30) and `SESSIONS_PER_BROWSER` (20) are described above. In `backend/.env`, see [.env.example](../../.env.example). Only `DATABASE_URL` is needed.

| Setting | Default | Meaning |
|---|---|---|
| `DATABASE_URL` | none | `postgresql+psycopg://user:password@host:port/database` |
| `DATABASE_POOL_SIZE` | 5 | Connections kept open |
| `DATABASE_MAX_OVERFLOW` | 5 | Extra connections when busy |
| `DATABASE_POOL_TIMEOUT_SECONDS` | 5 | Longest wait for a free connection |
| `DATABASE_CONNECT_TIMEOUT_SECONDS` | 3 | Longest wait for the server, per address |
| `DATABASE_STATEMENT_TIMEOUT_SECONDS` | 10 | Longest time for one statement or lock |
| `CLEANUP_EVERY_HOURS` | 0 | How often the server deletes what has expired. 0: never |

`GET /health` answers 200 with `"database": "ok"`, or 503 with `not_configured`, `unavailable` or `needs_migration`. It does not say why. `GET /api/v1/health` is about planning and ignores the database.

## Commands (Git Bash)

The paths fit the [local setup](../../../docs/LOCAL_SETUP.md). Commands that start with `.venv` run from `backend`.

```bash
cd /c/dev/deadlock/backend

# PostgreSQL: is it running?
/c/dev/tools/pg17/pgsql/bin/pg_isready.exe -h localhost
# Start it. scripts/dev.ps1 also does this.
/c/dev/tools/pg17/pgsql/bin/pg_ctl.exe start -w -D C:/dev/tools/pg17/data -l C:/dev/tools/pg17/postgres.log -o "-c listen_addresses=localhost -c log_error_verbosity=terse"

# Migrations
.venv/Scripts/python.exe -m alembic current         # what the database has
.venv/Scripts/python.exe -m alembic upgrade head    # create or update the tables
.venv/Scripts/python.exe -m alembic check           # do the models match?

# Without the app: saves, replans and deletes one fictional session.
.venv/Scripts/python.exe -m app.storage_walkthrough

# Tests
.venv/Scripts/python.exe -m pytest -m db            # real PostgreSQL
.venv/Scripts/python.exe -m pytest -m "not db"      # needs no database
```

To change a table, edit `models.py`, then run `alembic revision --autogenerate --rev-id 0004 -m "what changes"` and read the result. Alembic does not notice changed check constraints; a test does. `alembic downgrade 0001` drops all tables, and refuses while any session is stored.

| Revision | Change |
|---|---|
| `0001` | Empty baseline |
| `0002` | Sessions, revisions, plans, events, rule copies |
| `0003` | `session_owners`: one key for all cases of a browser. Also expiry, incident and request IDs. Existing sessions keep their key; their time starts at the upgrade. `downgrade 0002` keeps them, too |

## Tests

| File | Kind |
|---|---|
| `tests/test_database_settings.py` | Settings, safeguards, boundaries, privacy. No database |
| `tests/test_migrations.py` | Upgrade, downgrade, and whether migrations match the models |
| `tests/test_recovery_sessions.py` | Service, repository and constraints |
| `tests/test_sessions_api.py` | Endpoints, cookie, strangers, other websites, two tabs, expiry, clean-up, no database |
| `tests/test_operations.py` | Clean-up, the role of the server, backup and restore |
| `tests/test_health.py` | `/health` over HTTP |
| `tests/test_progress_api.py` | Applications in progress, checklist and guidance, with and without a database |
| `frontend/e2e/saved.mjs`, `progress.mjs` | The whole story in real browsers, with restarts and failures. See the [local setup](../../../docs/LOCAL_SETUP.md#check-before-committing) |

Tests marked `db` use real PostgreSQL, not SQLite or a mock. Each run creates its own database `deadlock_test_<random>` on the server in `DATABASE_URL`, and drops it at the end. They never open the configured database. They refuse any server that is not on this computer, and any database with another name. The role needs the right to create databases.

## Limits

- The history starts when a case is saved. What happened before in the tab is in the case, but not as separate plans.
- Each plan stores its complete result: about 40 kB for a demonstration and 160 kB for a case with real rules, before PostgreSQL compresses it.
- "Never changed" is a property of the code. Somebody with access to the database can change rows.
- Applications in progress are part of the case, as JSON. There is no index on them, so no query can find, for example, everything that is overdue.
