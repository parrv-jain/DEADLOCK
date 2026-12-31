# Automatic checks and releases

What GitHub Actions checks, what to do when it fails, and how a release is made. For developers.

## When

| Event | CI | Security |
|---|---|---|
| Pull request into `develop` or `main` | yes | yes |
| Push to `develop` or `main` | yes | yes |
| By hand (Actions > Run workflow) | yes | yes |
| Every Monday | - | yes |

The last two work only once the workflows are on `main`, the default branch. A newer push to a pull request ends its older run.

**Nothing is deployed.** The workflows need no secret, may only read the repository, and know no server or real database. So they are also safe for code of a pull request. Actions and images are pinned to an exact version.

Work happens on `feature/*` branches. The workflows themselves were made on `feature/ci-cd`, because they concern backend, frontend and rules alike.

## What

[ci.yml](../.github/workflows/ci.yml), on clean Ubuntu machines:

| Job | Checks | The same on your computer |
|---|---|---|
| Backend | Ruff, rule files, all tests without a database: engine, optimiser, independent check, API, security, extraction | `python -m pytest -m "not db"` |
| API contract | Generates specification, examples and frontend types again, and compares | `python -m app.export_openapi`, then commit |
| PostgreSQL | Real PostgreSQL 17: migrations up, down and up, models, ownership, history, role, clean-up, backup and restore. Fails if a test is skipped | `python -m pytest -m db` |
| Frontend | `npm ci`, ESLint, types, tests, production build with pinned scripts | `npm run lint`, `npm run typecheck`, `npm test`, `npm run build` |
| Browser, three jobs | All seven walkthroughs in Chrome on the production build. The third job repeats the saved cases as at Vercel and Render, where the backend answers only the website's server and may sleep | `npm run test:e2e:all` |
| Containers and proxy | A whole installation with HTTPS: start, role, ports, restart, encrypted backup, restore, update, rollback, limits, logs, and the image for Render with 512 MB ([trial.sh](../deploy/trial.sh)) | Only on Linux with Docker |

[security.yml](../.github/workflows/security.yml):

| Job | Checks |
|---|---|
| Dependencies | `pip-audit` on the lock file, `npm audit` |
| Secrets | Private files that Git tracks, and Gitleaks over all commits. Findings are shown without the secret |

The Gemini service is never asked. Tests use recorded answers. To check the real one, which uses quota: `python -m live.check_gemini` on your own computer.

Not in CI, because they take long or depend on the computer: `python -m tests.mutations` after changes of the solver, and the benchmarks.

## When a check fails

| Job | Usual reason |
|---|---|
| API contract | The API changed. Run `python -m app.export_openapi` in `backend` and commit. CI never commits by itself |
| Browser | Open the artifact `browser-...`: a picture of the page and the logs of the servers. It is deleted after 3 days. All data in it is fictional |
| Dependencies | A new problem became known, perhaps without any change of ours. See below |
| Secrets | **Treat it as leaked:** replace the secret first, then talk about the history. Deleting the line does not help. For a false alarm, add its fingerprint to `.gitleaksignore` with a reason |

### A vulnerable dependency

1. Read the advisory. Does the app use that part, and can a visitor reach it?
2. If there is a fixed version within the same major version, update: `npm update <package>`, or the version in `requirements.lock` for Python. Run all checks.
3. If the fix is a new major version, plan it as work of its own. No forced updates (`npm audit fix --force`).
4. If there is no fix and the app is not affected, name that one advisory as an exception, with reason, date and a person who looks again: `--ignore-vuln <ID>` for `pip-audit`. Never switch off a whole audit.
5. If the app is affected and there is no fix, it blocks a release.

Dependabot alerts are switched on. [dependabot.yml](../.github/dependabot.yml) proposes updates into `develop` once a month, as soon as it is on `main`. It does not know `requirements.lock`, so Python is updated by hand: change the version there and run the checks. Automatic security pull requests are off, because they would go straight to `main`. An owner can change that under Settings > Advanced Security.

## Minutes

The repository is private on GitHub's free plan, which has a monthly quota of minutes. One full run takes about 23 of them: 20 for CI, 2 to 3 for Security. Nothing may be bought for more. If the quota is used up, run the checks from the table on your own computer and say so in the pull request.

## Protection of branches

**Not active.** GitHub offers it for a private repository only in a paid plan (`403: Upgrade to GitHub Pro or make this repository public`). Until then, these are agreements:

- Changes reach `develop` and `main` only by pull request, with all checks green
- `main` receives only `develop`
- No force-push, no deletion of `main` or `develop`

Once the repository is public, an owner can enforce them. This asks for no approval by a second person, so that nobody is locked out:

```bash
for branch in main develop; do
gh api --method PUT "repos/parrv-jain/DEADLOCK/branches/$branch/protection" --input - <<'JSON'
{
  "required_status_checks": {"strict": true, "contexts": [
    "Backend", "API contract", "PostgreSQL", "Frontend",
    "Browser (planning)", "Browser (saved cases, applications, attacks)",
    "Browser (split hosting)",
    "Containers and proxy", "Dependencies", "Secrets"]},
  "enforce_admins": false,
  "required_pull_request_reviews": {"required_approving_review_count": 0},
  "restrictions": null,
  "allow_force_pushes": false,
  "allow_deletions": false
}
JSON
done
```

Public repositories also get free secret scanning with push protection: Settings > Advanced Security.

## Release by hand

Each step needs the approval of an owner. First comes a release candidate, such as `v1.0.0-rc.1`. When it has proved itself on a server, the same steps make `v1.0.0`.

1. Set the version in `backend/app/__init__.py`, `backend/pyproject.toml` and `frontend/package.json`, then run `npm install --package-lock-only` and `python -m app.export_openapi`. Merge everything for the release into `develop`, and wait until its checks are green
2. Open a pull request from `develop` into `main`. Wait for all checks. Look at the whole difference
3. Merge it with a merge commit. Wait for the checks of `main`
4. Tag exactly that commit, and publish the release. Leave out `--prerelease` for a final one:

   ```bash
   git fetch origin && git switch main && git pull --ff-only
   git tag --annotate v1.0.0-rc.1 --message "DEADLOCK 1.0.0-rc.1" && git push origin v1.0.0-rc.1
   gh release create v1.0.0-rc.1 --verify-tag --prerelease --notes-file <notes>
   ```

5. Give the tag to the operator. Deployment starts there: [HANDOVER.md](HANDOVER.md)

A tag that was published is never moved. A correction gets a new one.
