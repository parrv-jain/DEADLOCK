# API contract for the frontend

Base URL: `http://localhost:8000`. Swagger UI: `/docs`. Specification: [openapi.json](../../openapi.json), from which TypeScript types can be generated. After changing the API, run `python -m app.export_openapi` from `backend`; a test fails if the file is out of date.

These endpoints store nothing. The client keeps the `case`, sends it with every request, and replaces it with the one that `/replan` returns. Only [saved cases](#saved-cases) are stored.

| Endpoint | Purpose |
|---|---|
| `GET /api/v1/health` | Whether the API can plan. Needs no database |
| `GET /api/v1/documents` | Documents, evidence, questions and possible goals, for the checklist |
| `GET /api/v1/rules` | Routes with requirements, verification status and official sources. Filters: `obtains`, `status`. `rejected` lists what looks like a route but is none |
| `GET /api/v1/example-cases` | Invented people with a ready-made `case` under the real rules. No outcome is stored |
| `GET /api/v1/scenarios` | Synthetic demonstrations |
| `GET /api/v1/scenarios/{scenario_id}` | One demonstration, with a ready-made `case`, its catalogue, rules and suggested events |
| `GET /api/v1/ai/status` | Whether a description can be read, and by whom |
| `POST /api/v1/extract` | Suggestions from a description. Nothing is planned |
| `POST /api/v1/analyse` | What can be recovered, what is blocked and why, and the graph |
| `POST /api/v1/plan` | The best plan, up to two alternatives, and what is on hold |
| `POST /api/v1/replan` | Apply one event, plan again and compare |

`/documents` and `/rules` use the real rules by default. For a demonstration, add `?mode=demo&scenario_id=flood`.

Outside `/api/v1`, for whoever runs the server:

| Endpoint | Purpose |
|---|---|
| `GET /health/live` | The process answers |
| `GET /health/ready` | 200 if planning works. Also `database` as below, and `ai`: `configured`, `not_configured`, `off` or `failing`. Asks the AI service nothing |
| `GET /health` | The database: 200 with `ok`, or 503 with `not_configured`, `unavailable` or `needs_migration`. Planning works in every case |

Every answer has an `X-Request-ID`, which is also in the server log, and may not be cached. `/docs` and `/openapi.json` exist only while every address in `CORS_ORIGINS` is on this computer.

## Requests

```jsonc
{
  "case": {
    "mode": "demo",                 // demo | verified
    "scenario_id": "flood",         // required for demo, left out for verified
    "jurisdiction": "delhi",        // delhi | national (= outside Delhi)
    "held": ["EX_LOSS_REPORT"],     // documents and evidence
    "facts": {"EX_AGE_YEARS": 34},  // true/false or 0 to 999; leave unanswered questions out
    "goals": ["EX_CITIZEN_CARD"],
    "refused_routes": [],
    "in_progress": [],              // filled in by /replan, like history
    "history": []                   // filled in by /replan
  },
  "preferences": {
    "objective": "fastest",         // fastest | cheapest | fewest_visits | balanced
    "weights": {"time": 1, "cost": 1, "visits": 1}  // for balanced only
  },
  "time_limit_seconds": 5           // optional; the server's own limit still applies
}
```

`/analyse` takes `case` and optionally `whole_graph`. `/plan` takes the request above. `/replan` also takes one `event`.

Only `case.mode` is always required, plus `scenario_id` in demo mode and at least one goal for `/plan` and `/replan`. Money is in paise. **Never send an ID number.** Items such as `AADHAAR_NUMBER_KNOWN` record only that the person knows it.

### Events

| `type` | Fields | Effect |
|---|---|---|
| `application_started` | `route`, `started_on`, optional `fee_paid`, `paid_paise`, `visits_done`, `time_left`, `days_left` | Handed in. Everything the route requires must be held, and nothing else be in progress for the same document |
| `progress_updated` | The same | The complete new state. It replaces the earlier report |
| `application_stopped` | `route`, optional `by_mistake` | Given up. `by_mistake: true` leaves no trace in `history` |
| `route_refused` | `route`, optional `paid_paise` (below 1 crore rupees), `visits`, `days` | The route is not used again |
| `item_recovered` | `item`, optional `route`, `paid_paise`, `visits`, `days` | The item is held. With a `route`, the work is added to `history` |
| `item_found` | `item` | A document or evidence turned up without an application |
| `fact_corrected` | `fact`, `value` | `null` withdraws the answer |
| `goals_changed` | `goals` | Replaces the whole list |
| `preferences_changed` | `preferences` | Replaces the objective and weights |

`time_left` says what is known about the rest of the time: `from_rule` (the usual time counts from `started_on`), `reported` with `days_left`, or `unknown`. `item_recovered` and `route_refused` for the route also finish an application in progress. There is no field for a reference number or a note.

Send the case as it was **before** the event. The API works out the previous plan again, so there is no need to send it.

## Describing the situation

`GET /ai/status` first. Offer a description only if `available` is true, and for a real case only if `real_cases` is true as well (off by default), show `provider` to the user, and respect `max_description_characters`. `manual_entry` is always true.

```jsonc
// POST /api/v1/extract
{
  "description": "A flood destroyed my citizen card ...",   // plain text, never ID numbers
  "case": {"mode": "demo", "scenario_id": "flood"}          // what is confirmed so far
}
```

| Field of the reply | Meaning |
|---|---|
| `language` | `en`, `hi`, `hinglish` or `other` |
| `incident`, `jurisdiction`, `preference` | `value` and `excerpt`, or `null` if not mentioned |
| `items` | `status` is `have`, `lost` or `do_not_have`. Anything not mentioned is not listed, which does not mean lost |
| `facts` | Answers that the text states directly |
| `goals` | `basis: "stated"` was asked for. `"lost"` was only lost, so ask |
| `questions` | Still open, those for the chosen goals first. `question_translated` is a translation, if there is one |
| `ambiguities` | Not usable as an answer. `items` and `facts` are what it could be about |
| `contradictions` | Left out of the lists above until the user decides. `confirmed` is the earlier answer |
| `warnings` | Show all of them |

`excerpt` is always taken from the user's own text. Three rules for the client:

1. Show everything as a suggestion, and let the user change it.
2. Never overwrite an earlier answer without the user's decision.
3. Never send suggestions to `/plan` before the user has confirmed the whole case.

Do not store the description or the reply. How it works, languages and privacy: [extraction/README.md](../extraction/README.md).

## Saved cases

| Endpoint | Purpose |
|---|---|
| `GET /api/v1/sessions` | The cases of this browser, with status and progress. Without a key: an empty list |
| `POST /api/v1/sessions` | Plan a confirmed case and save both. Sets the cookie. **Ask the user first** |
| `POST /api/v1/sessions/key` | Give the browser its key, before the first save. Stores nothing about a case |
| `GET /api/v1/sessions/{id}` | The current case with its newest plan |
| `PUT /api/v1/sessions/{id}` | Replace the answers. The plan is then out of date |
| `DELETE /api/v1/sessions/{id}` | Delete everything about the case |
| `POST /api/v1/sessions/{id}/plans` | Plan the current answers with the current rules |
| `POST /api/v1/sessions/{id}/events` | Apply one event, plan again, save both |
| `GET /api/v1/sessions/{id}/history` | Every plan, what led to it and what changed |
| `GET /api/v1/sessions/{id}/plans/{version}` | One earlier plan as it was, compared with the newest |

- **Address.** Call them under the address of the website, not of the backend, so that the browser sends the cookie. Next.js passes them on. Swagger UI can read but not change anything here, because it is not the website.
- **Before following a plan**, read `plan.check`. Unless `is_current` is true, offer a new plan. `changed_routes` and `unusable_routes` name the steps concerned.
- **Changes name what they are based on:** `based_on` is the `revision` for `PUT` and the `plan.version` for events. After a 409 `saved_case_changed`, load the case again and let the user decide.
- **Repeating:** `POST` of a case or an event needs a `request_id`, a new random UUID. Send the same one only when sending the same thing again.

How the key, the cookie and expiry work: [db/README.md](../db/README.md#ownership).

## Where each screen finds its data

| Screen | Field |
|---|---|
| Inventory checklist | `documents`, `evidence` and `questions` from `/documents` |
| Goal selection | Items with `is_goal`. `verified_routes: 0` means only unverified leads exist |
| In progress | `progress`. `board.in_progress` lists those that the plan waits for |
| Checklist, what to bring | `checklist.entries` |
| Do Now, Do Next | `board.do_now` and `board.do_next`: route IDs, found in `result.plan.steps` |
| On Hold | `board.on_hold`: reason, explanation, and what would unlock it. `checklist.blocked` has the next steps |
| Timeline | `start_day`, `order_in_day` and `finish_day` of each step; `result.plan.stages` groups what can be done at the same time |
| Totals | `result.plan.totals`. `estimated` names the totals that contain estimates |
| Alternatives | `result.alternatives`, each with `trade_off` |
| Graph | `graph.nodes` and `graph.edges`. `logic` tells OR (`any`), AND (`all`) and `at_least` apart. To highlight the plan, match `node.rule` with the steps |
| Deadlock | `result.analysis.deadlocks`, and `in_deadlock` in the graph |
| Sources and status | `sources` and `rule_status` of each step |
| Names of items | `result.analysis.items` |
| Replanning messages | `changes.notifications`, already in plain language |

Always show `result.notices`. In demo mode they say that the data is synthetic.

### Results that come at once

A step with `is_immediate: true` has `duration_days: 0` and the same `start_day` and `finish_day`. Several such steps can follow each other on one day.

- `order_in_day` starts at 1 every day. Steps with the same day and order do not wait for each other. `number` is the overall sequence, and `after` names the steps that must come first.
- `stages` has one entry for each day **and** order, so one day can have several.
- `totals.elapsed_days: 0` is a known answer: everything on the same day. An unknown time is never 0. A rule has `duration: null` then.
- Say "same day", not "instantly".
- `duration.post` of a rule is `included` if the days run until the post arrives, `extra` if the time of the post comes on top and is unknown (such a rule is always a draft), and `null` if the source does not mention it.

**Changed on 29 December 2026:** `order_in_day` was added to steps and stages, `order_in_day_before` and `order_in_day_after` to moved actions, `post` to durations. `duration_days`, `finish_day - start_day` and `elapsed_days` can now be 0; before, an immediate step counted one day. `stages` no longer has only one entry per day, and `do_next` can contain steps of day 0. Requests did not change.

### Applications in progress

`progress` has one entry for each application, with the days, fee and visits that are left. A plan step of the same route has the same values.

- Its document is not available until `item_recovered`. Never show it as recovered because a date has passed.
- `expected_on` is a forecast. With `is_overdue`, `days_left` is `null` and the plan counts it as unknown.
- `relied_on: false` comes with a `note` that says why the plan does not wait for it.
- If `plan.open_ended` is not empty, say "at least" before `elapsed_days`. A step with `dates_open` cannot start before its day, and may start later.
- `counted_from` is the calendar day of day 0. When it has passed, offer to plan again.

### Checklist and guidance

`checklist.entries` is the plan as things to do, then finished work. `status` is `ready`, `in_progress`, `upcoming`, `completed`, `refused` or `stopped`; the first and third are worked out from the plan.

- `preparation.groups`: from each group, `at_least` of the options. The `state` of an option says whether it is here, applied for, planned, obtainable or missing. `chosen` marks the one the plan uses.
- `links`: official pages from the rule files. `kind` is `form` (apply here), `portal` (start page of the site), `information` or `evidence`. Never call a `portal` an application form. `is_lead` belongs to a rule that is not verified.
- `to_confirm`: what the sources leave open, and estimates.

`checklist.blocked` explains each goal that is out of reach. `kind` is one of `deadlock`, `missing_prerequisite`, `eligibility_unknown`, `unverified_rules`, `no_known_route`, `refused`, `not_eligible` or `planner_limit`. `next_steps` are fixed sentences about what to find out. Show routes with `is_lead` apart from instructions.

`progress` is empty and `checklist` and `counted_from` are `null` in plans that were saved before 29 December 2026.

**Lists of saved cases:** `days_are_minimum` belongs to the days beside it. Then say "at least".

### `result.outcome`

All of these come with status 200.

| Value | Show |
|---|---|
| `complete` | The plan |
| `partial` | The plan **and** what is on hold. Never call it complete |
| `blocked` | What is on hold. There is no plan |
| `nothing_to_do` | Every goal is already held |
| `time_limit` | Ask the user to try again. It does not mean that recovery is impossible |
| `failed` | An internal check failed, so there is no plan |

Only `plan.solver.status: "optimal"` is proven to be the best plan. `feasible` is valid, but a better one may exist.

`board.on_hold[].reason` is one of `circular`, `missing_prerequisite`, `eligibility_unknown`, `not_eligible`, `route_refused`, `no_verified_route` or `no_known_route`. The last two mean that our data has a gap.

### Changes after `/replan`

- `removed_actions` have a `reason`: `already_held`, `refused`, `not_available`, `blocked`, `replaced`, `not_needed` or `no_plan`.
- `added_actions`, `kept_actions`, `order_changed` and `moved_actions` describe the rest. Days count from the start of each plan. A moved action can stay on its day and only change its order within it.
- `remaining_days`, `remaining_cost_paise` and `remaining_visits` have `before`, `after` and `change`. `null` means there is no plan. It never means zero.
- If `same_goals_planned` is false, the totals cover different goals, so a lower cost may only mean that less is recovered.
- `goals_reached`, `goals_unlocked`, `goals_blocked`, `goals_added` and `goals_dropped` list item IDs.

`history` holds past work and is never part of the plan's totals. Each value has a `basis`: `reported` by the user, `from_rule`, or `unknown`. Totals add up known values only, so check `has_unknown_values`.

## Errors

```json
{"error": {"code": "invalid_case", "message": "The request does not fit the selected rules.",
           "details": [{"field": "case.goals", "message": "unknown item PAN_CARD"}]}}
```

| Status | `code` | Meaning |
|---|---|---|
| 422 | `invalid_request` | Malformed JSON, or a missing or wrong field |
| 422 | `invalid_case` | Well formed, but it does not fit the selected rules |
| 404 | `unknown_scenario`, `not_found` | |
| 405 | `method_not_allowed` | |
| 413 | `request_too_large` | Above `MAX_REQUEST_BYTES` (default 64 KB) |
| 503 | `busy` | Too many plans or descriptions at once. Try again after `Retry-After` seconds |
| 403 | `ai_demonstration_only` | A real case, while only demonstrations may be described. Use the checklist |
| 503 | `ai_not_available` | Switched off, no key, or the key or model is not accepted. Use the checklist |
| 503 | `ai_unavailable` | Google is overloaded or cannot be reached |
| 504 | `ai_timeout` | No answer within `AI_TIMEOUT_SECONDS` |
| 502 | `ai_invalid_answer` | The answer did not pass the checks |
| 408 | `request_too_slow` | The body did not arrive in time |
| 429 | `too_many_requests` | Too many requests from this network address. See `Retry-After` |
| 429 | `ai_rate_limited` | Too many descriptions in a minute. See `Retry-After` |
| 429 | `ai_quota_reached` | The quota of the key is used up. Waiting a minute does not help |
| 422 | `ai_refused` | The AI service refused the text |
| 401 | `no_saved_cases` | Saved cases: the cookie is missing, unknown or expired |
| 403 | `origin_not_allowed` | Saved cases: the request does not come from the website |
| 404 | `saved_case_not_found`, `saved_plan_not_found` | Not a saved case of this browser, or no such plan |
| 409 | `saved_case_changed` | Something else was saved first. Nothing was overwritten |
| 409 | `saved_plan_outdated` | Make a new plan before recording events |
| 409 | `too_many_saved_cases`, `request_reused` | |
| 503 | `storage_unavailable` | The database cannot be reached. Saved cases are not lost. See `Retry-After` |
| 500 | `storage_failed`, `saved_case_unreadable` | Nothing was changed |
| 500 | `internal_error` | Details are only in the server log |

## Limits

- `/replan` makes two sets of plans, so it can take up to twice `SOLVER_TIME_LIMIT_SECONDS`.
- One application per document can be in progress. The API learns of progress only from events; it asks no office.
- There are no accounts. Each network address has a limit: 300 reads and 60 plans a minute, 300 changes an hour, 5 descriptions a minute. After that comes 429 `too_many_requests` with `Retry-After`. How they work and what they do not cover: [SECURITY.md](../../../SECURITY.md#limits).
- A body must arrive within 15 seconds, or the answer is 408.

## Structure

`api/` handles HTTP, `services/` connects it to the engine, `schemas/` holds the request and response models. Rules reach the services only through `RuleCatalogue` in `services/catalogue.py`, which reads the YAML files. Saved cases have their own router, `sessions.py`, and storage: see [db/README.md](../db/README.md).
