# Performance

Measured on 30 December 2026 on one Windows 11 laptop with 8 logical processors, Python 3.12, PostgreSQL 17 on the same computer, production build of the website. Figures from another computer will differ. Repeat them with other programs closed:

```bash
cd backend
.venv/Scripts/python.exe -m benchmarks.application     # tables 1 to 3, two minutes
.venv/Scripts/python.exe -m benchmarks.sizes           # table 4, about 15 minutes
.venv/Scripts/python.exe -m benchmarks.scheduling      # compares the planner with an earlier version
```

## In short

- A demonstration is planned in at most 0.1 seconds, always with proof that no plan is better.
- With the real rules of today and a pretended approval, a plan takes about 0.05 seconds.
- Saving, opening and replanning a saved case take 0.02 to 0.2 seconds.
- One server process makes about 20 plans a second. More visitors wait or are asked to try again, and the rest of the app keeps answering.
- **Up to about 30 routes that matter for a goal, every plan was proven best. With 60, most were. With 120, all plans were correct but most were not proven best.** The real catalogue has 35 routes, and a case uses a part of them.

## 1. Planning over HTTP

20 requests each. The database is not used.

| Request | Median ms | 95 of 100 below, ms | Slowest ms | Proven best |
|---|---|---|---|---|
| List of demonstrations | 5 | 8 | 11 | - |
| All real rules | 14 | 17 | 25 | - |
| Flood | 60 | 89 | 108 | all |
| Plan choices | 60 | 74 | 77 | all |
| Shared prerequisite | 43 | 51 | 57 | all |
| Genuine deadlock | 7 | 9 | 10 | no plan needed |
| Cycle with a way out | 31 | 37 | 38 | all |
| Two deadlocks | 28 | 34 | 39 | all |
| Refusal with an alternative | 42 | 48 | 50 | all |
| Eligibility | 5 | 8 | 8 | no plan needed |
| Drafts only | 5 | 7 | 7 | no plan needed |
| Several documents on one day | 60 | 76 | 78 | all |
| Real rules, result at once (pretended approval) | 46 | 51 | 53 | all |
| The same with an application in progress | 42 | 59 | 150 | all |
| Replanning after a refusal in the flood | 107 | 124 | 124 | all |

## 2. Saved cases

20 requests each (saving and reporting: 15), one browser with 15 cases. "Database" is the time inside its statements.

| Request | Median ms | 95 of 100 below, ms | Statements | Database ms |
|---|---|---|---|---|
| Save a case, with its plan | 110 | 174 | 23 | 20 |
| List of 15 cases | 78 | 88 | 36 | 23 |
| Open a case | 22 | 34 | 6 | 3 |
| Report a refusal and plan again | 128 | 166 | 34 | 26 |
| History with 22 plans | 43 | 48 | 8 | 15 |
| One earlier plan, compared with today | 66 | 82 | 16 | 22 |
| Delete a case | 14 | 40 | 4 | 3 |

The list needs two statements for each case. A browser can save at most 20, so this stays small.

## 3. Many visitors at once

Everybody plans the flood again and again, without a pause, for 5 seconds. Two plans run at a time.

| Visitors | Plans a second | Median ms | 95 of 100 below, ms | Asked to wait | Another page meanwhile, 95 of 100 below, ms |
|---|---|---|---|---|---|
| 1 | 15 | 63 | 102 | 0 | 17 |
| 2 | 21 | 90 | 141 | 0 | 33 |
| 4 | 20 | 204 | 253 | 0 | 33 |
| 8 | 22 | 376 | 471 | 0 | 32 |
| 16 | 17 | 663 | 720 | 566 | 102 |
| 32 | 12 | 1,005 | 1,237 | 896 | 287 |

"Asked to wait" is high because the test asks again at once, which a person does not. At most 8 requests wait in line; the others get 503 with `Retry-After`. The server used 203 MB of memory at most. Before the hardening, about 60 waiting requests stopped the whole app.

## 4. How large may a problem be?

Artificial graphs, five random ones of each kind, two at a time. "Layered" has no circles. "Looped" is nearly one big circle. "Immediate" routes take no days. Each case searches four times: fastest, cheapest, fewest visits, balanced. All four together get 10 seconds.

| Problem (routes) | Median s | Slowest s | Searches proven best | Correct, not proven | No plan |
|---|---|---|---|---|---|
| Layered 30 | 1.0 | 1.1 | 20 of 20 | 0 | 0 |
| Layered 30, half immediate | 0.7 | 0.8 | 20 of 20 | 0 | 0 |
| Layered 60 | 6.5 | 7.7 | 15 of 20 | 5 | 0 |
| Layered 60, half immediate | 4.3 | 4.9 | 16 of 20 | 4 | 0 |
| Layered 60, all immediate | 2.7 | 6.6 | 20 of 20 | 0 | 0 |
| Layered 120 | 11.7 | 13.0 | 4 of 20 | 16 | 0 |
| Layered 120, half immediate | 9.4 | 11.3 | 7 of 20 | 13 | 0 |
| Layered 120, all immediate | 11.1 | 11.6 | 7 of 20 | 13 | 0 |
| Looped 30, any share | 0.9 | 1.1 | 60 of 60 | 0 | 0 |
| Looped 60, any share | 1.9 | 3.3 | 60 of 60 | 0 | 0 |
| Looped 120, half immediate | 6.6 | 7.2 | 15 of 20 | 5 | 0 |
| Looped 120, all immediate | 7.9 | 10.2 | 13 of 20 | 7 | 0 |
| 10 documents with 12 routes each | 10.3 | 10.3 | 0 of 20 | 20 | 0 |

The total can exceed 10 seconds, because the limit is for searching. Building the problem, checking the plan and comparing add up to 3 seconds. Memory: 102 to 109 MB.

**Time ran out without a plan** once in earlier runs, for a layered graph with 120 routes while several browsers used the same computer. It did not happen again on a quiet computer, here in 20 searches of that kind. It can happen on a busy or slow server. The app then says that it found no plan in time, never that recovery is impossible.

**Many alternatives for the same document are the hardest**, not circles. Proof is missing because the search has to rule out very many nearly equal combinations. The limit was not raised: people would wait longer for a plan that is rarely better, and one visitor would block a processor for longer. If the catalogue grows beyond about 60 routes for one case, examine whether routes that are worse in every respect than another one for the same document can be left out before the search. That needs a proof and tests first.

## 5. Loading a page

Production build, new browser with an empty cache each time, same computer, so without the time of a real network. Median of 5.

| Page | First content ms | Loaded ms | Requests | KB sent |
|---|---|---|---|---|
| `/` | 692 | 834 | 33 | 342 |
| `/start` | 552 | 853 | 36 | 349 |
| `/demo` | 692 | 896 | 37 | 349 |
| `/rules` | 756 | 904 | 29 | 296 |
| `/cases` | 640 | 775 | 35 | 350 |
| `/plan` | 632 | 754 | 37 | 385 |

Most of the time is the start of the new browser. Files are kept by the browser afterwards, only the page itself is asked for again. On a slow mobile connection of 1.5 Mbit/s, 350 KB alone take about 2 seconds.
