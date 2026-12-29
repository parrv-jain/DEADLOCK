# Database

PostgreSQL 17 keeps recovery sessions: the confirmed case, every plan, every event. Planning does not need it. The endpoints under `/api/v1` keep nothing and work without a database.

**State:** storage works and is tested, but only Python code in this backend can reach it. No endpoint and no page uses it yet. See [Ownership](#ownership).

| Part | Task |
|---|---|
| [session.py](session.py) | Connection pool, transactions, errors, status |
| [models.py](models.py) | Tables. Used only inside this folder |
| [repository.py](repository.py) | Reads and writes one session, inside a transaction |
| [records.py](records.py) | What the rest of the app gets instead of table rows |
| [../services/recovery_sessions.py](../services/recovery_sessions.py) | Create, load, edit, plan, record an event, history, delete |
| [../rules/snapshot.py](../rules/snapshot.py) | Copy and hash of the rules a plan used |
| [../../migrations/](../../migrations/) | Alembic, the only thing that creates or changes tables |

SQLAlchemy runs synchronously with Psycopg 3, like the rest: planning is CPU work, and the planning endpoints already run in FastAPI's thread pool.

## Tables

```
recovery_sessions --< case_revisions --< plans --< plan_options --< plan_actions
                                          |  \
                       rule_catalogues >--+   replanning_events (from one plan to the next)
```

| Table | One row is | Key |
|---|---|---|
| `recovery_sessions` | A person's stored case: dataset, scenario, hash of the access key | UUID |
| `case_revisions` | The complete confirmed case and preferences at one time | session, number |
| `rule_catalogues` | The rules as they were, shared by all sessions | SHA-256 of the content |
| `plans` | One planning result: which case, which rules, which day, outcome | UUID; session and version are unique |
| `plan_options` | The recommended plan (rank 0) or an alternative, with its totals | plan, rank |
| `plan_actions` | One step: route, day, order within the day, duration (0 = at once) | plan, rank, number |
| `replanning_events` | What happened between two plans, and what changed | session, resulting version |

Documents held, answers and goals are in the case. Finished and refused applications are in the `history` of the case. So they have no tables of their own.

**Columns or JSONB.** Columns hold what links rows, what is filtered or listed, and what PostgreSQL can check. JSONB holds complete snapshots that are only read as a whole: the case, preferences, plan result, event, comparison and rules. Each is written from a validated model and validated again when read. `format` says how to read it. A record of an unknown format is an error, never a guess. `plan_options` and `plan_actions` repeat part of the plan snapshot, so that a history can be listed without loading every snapshot.

**Never changed.** Revisions, plans, events and rule copies are only added. The code has no function to change them.

**What PostgreSQL enforces**

- A plan belongs to a case revision of the same session, and an event joins two consecutive plans of it.
- A session, its plans and their rules have the same dataset. Real and fictional rules cannot mix.
- Rules used by a plan cannot be deleted.
- Days and durations are not negative, versions are unique, and each route occurs once per plan.
- Deleting a session deletes everything in it, and nothing else.

Times are stored with a time zone and read as UTC. All lookups start from a session or a plan and use the index of a key, so there are no other indexes. Add one on `updated_at` together with automatic deletion.

## Rules of a saved plan

The YAML files stay the only source of rules. When a plan is saved, a copy of its rule set is stored under the hash of its content, once per content. Nothing turns a copy back into rules for planning, so a copy that says "verified" has no effect.

A saved plan was right for its day. When it is loaded, `PlanCheck` compares it with today:

- `is_current`: the same case, the same rules, and the same rules still count as verified. Only then may the plan be followed.
- `changed_routes`: the rule of a step reads differently now.
- `unusable_routes`: the rule of a step is gone, no longer verified, or its check is too old.

An event on a plan that is not current is refused with `PlanOutdated`. Make a new plan first; the old one stays in the history. Before saving, every step is checked once more against the verified rules.

## Saving

Each write reads in one short transaction, plans without any connection, and saves everything in a second transaction. If the case or the newest plan has changed in between, it saves nothing and raises `SessionChanged`. Edits and events name the revision or version they are based on, so a double click counts once.

| Error | Meaning |
|---|---|
| `SessionNotFound` | No such session, or the wrong key. The two look the same on purpose |
| `SessionChanged` | Something else was saved first. Load again |
| `PlanOutdated` | No plan for the current case and rules. Plan first |
| `InvalidCase` | The case or event does not fit the rules. Nothing was saved |
| `DatabaseUnavailable` | No connection or no answer in time. Nothing was saved |
| `DatabaseError` | Any other failure. Nothing was saved |

One exception: if the connection breaks during the commit itself, the data may have been saved. Loading the session shows it.

## Ownership

The app has no accounts, so a session is protected by an **access key**: 256 random bits, returned once by `create`. Only its SHA-256 hash is stored. The session ID alone opens nothing, a wrong key looks like a missing session, and no function lists sessions. A lost key cannot be replaced.

There are no HTTP endpoints yet, because these decisions belong to the next phase:

1. **Where the browser keeps the key.** Recommended: a `Secure`, `HttpOnly`, `SameSite` cookie, never the address or `localStorage`. The frontend and the API then need the same site, and writes need protection against cross-site requests.
2. **Limits** on creating sessions and on wrong keys.
3. **Retention**, see below.

Accounts can follow without changing the plans: add an `accounts` table and a nullable `account_id` on `recovery_sessions`. Signing in then replaces the key for sessions that the person has claimed with their key.

## Privacy

Stored: known document, question and route IDs, yes/no answers and numbers up to 999, amounts, days, visits, and results calculated from them.

Never stored: ID numbers, names, contact details, scans, descriptions, AI answers, access keys. There is no column for free text; a test lists every text column. IDs are checked against the rules before anything is written, so something shaped like a PAN is refused. Amounts have at most 9 digits.

A case still says that somebody lost their documents, and in what situation they are. Treat it as personal data.

- Errors and SQLAlchemy logs never contain values.
- PostgreSQL writes a refused row to its own log. [scripts/common.ps1](../../../scripts/common.ps1) therefore starts it with `log_error_verbosity=terse`. **Set the same on any other server**, which needs no restart: `ALTER SYSTEM SET log_error_verbosity = 'terse'`, then `SELECT pg_reload_conf()`. Check it with `SHOW log_error_verbosity`. Older log files keep what they contain.
- `rule_catalogues` contains `verified_by`, the name of the person who checked a rule, as the YAML files do. The API does not show it.

**Before real people use this:** decide how long a session is kept (for example 90 days after `updated_at`), delete expired ones automatically, let people delete their own, include backups in both, encrypt the connection and the disk, and give the app a role that is not a superuser.

## Settings

In `backend/.env`, see [.env.example](../../.env.example). Only `DATABASE_URL` is needed.

| Setting | Default | Meaning |
|---|---|---|
| `DATABASE_URL` | none | `postgresql+psycopg://user:password@host:port/database` |
| `DATABASE_POOL_SIZE` | 5 | Connections kept open |
| `DATABASE_MAX_OVERFLOW` | 5 | Extra connections when busy |
| `DATABASE_POOL_TIMEOUT_SECONDS` | 5 | Longest wait for a free connection |
| `DATABASE_CONNECT_TIMEOUT_SECONDS` | 3 | Longest wait for the server, per address |
| `DATABASE_STATEMENT_TIMEOUT_SECONDS` | 10 | Longest time for one statement or lock |

`GET /health` answers 200 with `"database": "ok"`, or 503 with `not_configured`, `unavailable` or `needs_migration`. It does not say why. `GET /api/v1/health` is about planning and ignores the database.

## Commands (Git Bash)

The paths fit the setup in the [README](../../../README.md). Commands that start with `.venv` run from `backend`.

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

# Is everything working? Saves, replans and deletes one fictional session.
.venv/Scripts/python.exe -m app.storage_walkthrough

# Tests
.venv/Scripts/python.exe -m pytest -m db            # real PostgreSQL
.venv/Scripts/python.exe -m pytest -m "not db"      # needs no database
```

To change a table, edit `models.py`, then run `alembic revision --autogenerate --rev-id 0003 -m "what changes"` and read the result. Alembic does not notice changed check constraints; a test does. `alembic downgrade 0001` drops all tables, and refuses while any session is stored.

## Tests

| File | Kind |
|---|---|
| `tests/test_database_settings.py` | Settings, safeguards, boundaries, privacy. No database |
| `tests/test_migrations.py` | Upgrade, downgrade, and whether migrations match the models |
| `tests/test_recovery_sessions.py` | Service, repository and constraints |
| `tests/test_health.py` | `/health` over HTTP |

Tests marked `db` use real PostgreSQL, not SQLite or a mock. Each run creates its own database `deadlock_test_<random>` on the server in `DATABASE_URL`, and drops it at the end. They never open the configured database. They refuse any server that is not on this computer, and any database with another name. The role needs the right to create databases.

## Limits

- Nothing deletes old sessions or unused copies of rules yet.
- Each plan stores its complete result: about 40 kB for a demonstration and 160 kB for a case with real rules, before PostgreSQL compresses it.
- "Never changed" is a property of the code. Somebody with access to the database can change rows.
- Applications in progress cannot be stored, because the planner does not know them yet.
