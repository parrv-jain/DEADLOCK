# Planning engine

Pure Python: typed inputs in, typed results out. No database, HTTP, LLM, files or clock; a test enforces this. Later phases build on `analyse`, `graph_view` and `reach`.

```python
analysis = analyse(rule_set, case, mode=Mode.VERIFIED, today=today, max_age_days=90)
view = graph_view(rule_set, analysis)
to_json_dict(analysis)  # plain JSON; FastAPI can also return the dataclasses directly
```

A `Case` holds the confirmed facts: items held, goals, answers, jurisdiction, and routes that were refused. Invalid input raises `CaseError` with every problem.

## How it decides

1. **Choose routes.** Leave out routes for another jurisdiction, for other people, refused, unverified, or with an unanswered question. Unanswered never counts as yes.
2. **Reach.** Start with what is held, use every route whose groups are all satisfied, and repeat until nothing changes. The round number says how many steps deep an item is.
3. **Explain what is blocked.** Pretend every *dead end* (a blocked item with no usable route) were supplied. Whatever is still blocked is blocked by loops alone: `circular`.
4. **Find deadlocks.** Among those, a deadlock is a loop that stays shut even if everything outside it were available.

A loop in the graph is therefore never enough to call something a deadlock:

| Cycle status | Meaning |
|---|---|
| `escaped` | Something held, or a route from outside, opens it |
| `blocked` | There is a way in, but it is blocked for another reason |
| `deadlock` | It contains a genuine deadlock |

| Blocked reason | What it tells the user |
|---|---|
| `circular` | In a deadlock, or waiting for one |
| `missing_prerequisite` | Needs something they do not have. `root_causes` says what |
| `eligibility_unknown` | A question must be answered |
| `no_verified_route` | Only unverified routes exist: a gap in our data |
| `no_known_route` | No rule at all: a gap in our data |
| `route_refused` | Every route that applies was refused |
| `not_eligible` | No route applies to this person |

An item can be blocked in several ways. `reason` is the main one; `root_causes`, `deadlocks` and `unverified_leads` carry the rest.

## Graph

Requirements are never flattened. Each kind of logic is its own node:

```
item --option--> group --requires--> route --obtains--> item --goal--> goal
                 condition --eligibility--> route
```

`logic` says how many incoming edges a node needs: `any` for items (OR), `all` for routes (AND), `at_least` with a number for groups.

If `one_item_per_group` is set on a route, all its groups can be `met` while the route is still blocked, because one item may not fill two of them. Use the route's `status`, not its groups, to decide.

## Modules

| File | Purpose |
|---|---|
| `case.py` | Input, input checks, verified and demo modes |
| `eligibility.py` | Which routes apply |
| `reachability.py` | The fixpoint |
| `graph.py` | The AND/OR graph |
| `deadlock.py` | Loops, deadlocks, smallest sets that unlock a goal |
| `analysis.py` | Runs the steps above |
| `results.py`, `view.py` | Output models |
| `explain.py` | Sentences built from results |

## Limits

- **The unblocking search looks for at most three items.** `unlock_options` tries every single item, then every pair, then every set of three, and stops at the first size that works. It also stops after 2,000 combinations (`MAX_UNLOCK_SIZE` and `MAX_UNLOCK_CHECKS` in `deadlock.py`).
  - `complete: true` with sets: these are all of the smallest sets.
  - `complete: false` with sets: these are of the smallest size, but there may be others.
  - `complete: false` without sets: nothing was found within the limits. A goal that needs four or more missing items ends here. It does **not** mean the goal cannot be unblocked.
  - `complete: true` without sets: no other item would help, for example because the goal has no usable route.
  - This affects suggestions only. Reachability, deadlocks and blocked reasons are always exact.
- Rounds count steps, not days. Time, cost and visits belong to the optimiser (Phase 3).
