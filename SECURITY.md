# Security

What DEADLOCK protects, how, and what is still open. For developers and for whoever runs it. How to run it safely: [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md). What is stored about people: [docs/PRIVACY.md](docs/PRIVACY.md).

**Status, 31 December 2026.** The app is [online](https://deadlock-lac-six.vercel.app/) on [free hosting](docs/FREE_DEPLOYMENT.md), for fictional demonstrations. The protections below marked "in the app" exist and are tested. Those marked "at deployment" depend on the host. There, HTTPS and the secret between website and backend are active: the smoke test and a direct request showed it. The role of the database is set up by the guide's script; whether it is in use can only be seen with `check_production`. The audit was done by the developers with their own tools. No outside person has tested the app.

**Report a problem** privately to the owners of the repository, with fictional data only. Do not open a public issue with details.

## What is worth protecting

| Asset | Why |
|---|---|
| Saved cases | They say that somebody lost their documents, in what situation, and which ones. Personal data, even without a name |
| Access keys | Whoever has the key can open, change and delete the cases of that browser |
| Descriptions | People may write more than asked, including numbers. They leave the server for Google |
| Rules | A false "verified" rule would send people in distress to the wrong office |
| The Gemini key and its quota | Costs money or switches the feature off for all |
| Processor time | Planning is expensive, so it is the easiest thing to exhaust |

## Trust boundaries

```
browser ──1──> website (Next.js) ──2──> backend (FastAPI) ──3──> PostgreSQL
   └────────────────1─────────────────────^      │
                                                 └──4──> Gemini
rules/*.yaml ──5──> backend (read once, when it starts)
```

1. **Everything from a browser is untrusted**: bodies, addresses, headers, cookies. The browser itself is trusted by its user only.
2. The website adds nothing and decides nothing. The backend checks a request in the same way whether it came directly or through the website.
3. The database is trusted to store, but what comes out of it is checked before it is used, and stored rules are never used for planning.
4. Text for Gemini leaves our control. Its answer is as untrusted as a request.
5. Rules change only in the repository, by a commit. No request can change one.

## Threats and answers

| Who or what | Attempt | Answer in the app | Left over |
|---|---|---|---|
| Anonymous visitor | Read or change somebody else's case | 256-bit key in a cookie; every query starts from its owner; unknown, foreign and expired look the same | Somebody at the same browser profile. The app says so before saving |
| Malicious website | Use a visitor's cookie | `SameSite=Strict`, `Origin` must be listed, `Sec-Fetch-Site` checked, CORS without cookies, no framing | None known |
| Script in the page | Read the key or send data away | `HttpOnly`; the page's policy allows only the scripts of its own build and connections to our API; no raw HTML in the source | A flaw in a dependency that is part of the build |
| Compromised session | Reuse a stolen key | Expires after 30 days without use, ends with the last case | Works until then. There are no accounts to revoke it from elsewhere |
| Changed requests | Bring own rules, plans, fees, dates, status | Unknown fields are refused; steps, fees and progress are worked out again from the rules; every plan is checked independently | People can misreport their own case, for themselves only |
| Abusive traffic | Exhaust the solver, the database or the AI quota | Limits for each address, places kept free for others, time limits for each step | Many addresses at once. Needs the proxy or host |
| Text with orders for the model | Invent a rule or an answer, reveal the prompt | Fixed answer format, known IDs only, a quote from the text for each finding, two confirmations by the person | A wrong but plausible suggestion that the person confirms |
| Personal details in a description | Reach Google or a log | Removal of what looks like a number, warnings, only invented stories allowed, no storage, no logging | Removal does not catch everything, and nobody can promise that |
| Access to the database | Read or change cases | Only hashes of keys; no names, numbers or free text; a role with few rights (at deployment) | Whoever has the owner's password can read all cases |
| Old plans and rule copies | Bring an outdated or unverified rule back | Copies are never planned with; an outdated plan accepts no events; each step is checked again before saving | None known |
| Link to an office | Lead to a false page | Links come only from reviewed rule files, open without a reference back | An official site can change or be attacked |

## Findings of the audit

Severity assumes a public server. "Exploited" means that it was shown on our own test stack.

| # | Severity | Component | Finding | Evidence | Now |
|---|---|---|---|---|---|
| 1 | High | Backend | About 60 plan requests from one visitor filled all worker threads. Every other request waited | Exploited | Fixed: waiting takes no thread, one visitor cannot take the last place |
| 2 | Medium | Backend | No limit for each visitor on planning, saving or descriptions. One could use up the AI quota of all | Exploited | Fixed |
| 3 | Medium | Proxy | An invented `X-Forwarded-For` was believed when it came through the website | Exploited | Fixed: ignored unless `TRUSTED_PROXY_HOPS` says otherwise |
| 4 | Medium | Website | No protection headers: scripts from anywhere, framing, product name shown | Seen | Fixed |
| 5 | Medium | Backend | An address with an extra slash redirected to the host that the request named. Behind a proxy it could show the internal address | Seen | Fixed: 404 |
| 6 | Medium | Database | The server used the administrator role | Seen | A role with few rights exists and is tested. **To set up at deployment** |
| 7 | Low | Backend | A request body could arrive for ever | Seen | Fixed: 15 seconds |
| 8 | Low | Backend | The API pages for developers were public and load scripts of others | Seen | Fixed: only with a local website |
| 9 | Low | Website | Anybody could make the website render pages on request, by claiming to be a search engine | Seen | Fixed: only finished pages |
| 10 | Low | Backend | No request log without personal data, so attacks would go unseen or the server's own log would keep addresses | Seen | Fixed |
| 11 | Low | Database | Copies of rules stayed for ever | Seen | Fixed: deleted when unused |
| 12 | Low | Backend | Of two identical reports sent at the same moment (a double click), the second could say "changed somewhere else" although it was saved | Seen under load | Fixed: both get the saved result |
| 13 | Info | GitHub | Alerts for vulnerable dependencies were switched off for the repository | Seen | Fixed: switched on, no open alert |
| 14 | Info | GitHub | `main` and `develop` are not protected against direct pushes | Seen | Open. Free of charge only while the repository is public. [Instructions](docs/CI.md#protection-of-branches) for later |

No way was found to read, change or delete a case of another browser, to plan with an unverified rule, or to get at a key or prompt.

## Protections in the app

### Browser

Set by [lib/security-headers.ts](frontend/lib/security-headers.ts) for pages and [api/headers.py](backend/app/api/headers.py) for the API.

| Header | Pages | API |
|---|---|---|
| `Content-Security-Policy` | Only our own files, and the scripts inside each page by their hash. No `unsafe-inline`, no `unsafe-eval`, no frames, no plug-ins | `default-src 'none'` |
| `Strict-Transport-Security` | One year, for this host. Browsers ignore it without HTTPS | When the website uses HTTPS |
| `X-Content-Type-Options` | `nosniff` | `nosniff` |
| `Referrer-Policy` | `no-referrer` | `no-referrer` |
| `X-Frame-Options`, `frame-ancestors` | Nobody may frame the site | Nobody |
| `Permissions-Policy` | No camera, microphone, location, payment, USB | - |
| `Cache-Control` | `no-cache`. Pages contain nothing about a person | `no-store` |

All pages are built in advance, so a one-time value cannot mark their scripts. After `next build`, [pin-inline-scripts.mjs](frontend/scripts/pin-inline-scripts.mjs) writes the hashes of each page's scripts into its policy. It stops the build for a page that is not finished in advance. If somebody runs only `next build`, browsers refuse the scripts: it fails closed. The development server needs `unsafe-inline` and `unsafe-eval`; a build never has them.

### Sessions, other websites, addresses

[db/README.md](backend/app/db/README.md#ownership) describes the key and its cookie. In short: 256 random bits, only the hash stored, `HttpOnly`, `SameSite=Strict`, and with HTTPS also `Secure` and `__Host-`. A key that the server did not make is replaced, so nobody can plant one. The key is given before the case is sent, so a lost answer does not lose the case.

`Host` is never used to build an address. `X-Forwarded-For` counts only for limits, and only the entries that `TRUSTED_PROXY_HOPS` says are ours. Direct access to the backend passes the same checks as access through the website.

With [free hosting](docs/FREE_DEPLOYMENT.md), the backend has a public address of its own. Then `API_PROXY_SECRET` ([website.py](backend/app/api/website.py), [hosted.ts](frontend/lib/api/hosted.ts)) makes it refuse everybody but the website's server, which also names the visitor's address for the limits. Every other check stays. Whoever has the secret could invent addresses and so escape the limits, but could open no saved case.

### Limits

In [api/traffic.py](backend/app/api/traffic.py). A refused request gets 429 with `Retry-After`, or 503 if the server is full.

| What | For each address | For all together |
|---|---|---|
| Reading | 300 a minute | - |
| Planning, replanning, analysis | 60 a minute | 2 at a time (`MAX_CONCURRENT_PLANS`) |
| Changing saved cases | 300 an hour | 8 at a time |
| Descriptions for AI | 5 a minute, 50 a day | 10 a minute, 2 at a time |
| Saved cases | 20 for each browser | - |
| Body | 64 KB, 15 seconds | - |

Whoever finds all places taken waits at most 5 seconds. One address never gets the last free place. IPv6 addresses count by /64 network. People behind one shared address share its limits.

**The counters live in the memory of one server process.** Two processes double every limit, and a restart resets them. That is enough for one process, which is what the deployment guide assumes.

### Planning

At most 10 seconds for one set of plans, one thread for each, no more than 2 at once, places given back after errors and cancelled requests. A visitor cannot raise the time limit or send rules. If time runs out, the app says "not proven best" or "no plan found in time", never "impossible". Every plan passes [plan_check.py](backend/app/engine/plan_check.py), which shares no code with the solver.

### AI

Only invented stories, only for demonstrations; the server enforces it (`AI_REAL_CASES=false`). The key stays on the server. Texts and answers are neither stored nor logged. Details: [extraction/README.md](backend/app/extraction/README.md).

### Rules

Only `verified` rules reach a plan, filtered in one place. Demonstrations and real rules never mix. Two real rules are verified today.

### Logs

One line for each request: a random ID, method, route pattern, status, duration. No address of a visitor, no case ID, no body, no cookie. The ID is also in `X-Request-ID`, so that a person can report a problem.

## Tests

| Where | What |
|---|---|
| `backend/tests/test_security.py` | Headers, production cookies and settings, `Origin`, `Host`, logs, invented fields, tracked secrets |
| `backend/tests/test_traffic.py` | Limits, places, overload, errors, invented addresses |
| `backend/tests/test_operations.py` | Clean-up, the database role, backup and restore. Real PostgreSQL |
| `backend/tests/test_sessions_api.py` | Ownership, planted keys, other websites, expiry, deletion |
| `backend/tests/test_extraction.py` | Hostile texts, an obedient model, removal of numbers |
| `frontend/tests/headers.test.ts` | Policies and the pinning of scripts |
| `frontend/e2e/security.mjs` | Attacks in a real browser on a production build, and accessibility checks |
| `deploy/trial.sh` | The containers behind the proxy: published ports, users, role, limits with invented addresses, encrypted backup, logs |
| `.github/workflows/security.yml` | Known vulnerabilities, and secrets in all commits. Every pull request, and weekly |

Every browser walkthrough fails if a page breaks its own policy.

## Left over

- One person can still use many addresses. Only the host or a proxy can stop that.
- Limits and counters are for one process.
- A stolen key works until it expires.
- Removing numbers from descriptions is a net with holes.
- Automatic accessibility checks find some problems, not all.
- Dependencies were free of known problems on 30 December 2026. CI asks again with every pull request.
- With free hosting: Neon decides what its PostgreSQL logs, the three hosts keep logs of their own, and limits start again whenever the backend was asleep.
- Nobody outside the team has examined the app.
