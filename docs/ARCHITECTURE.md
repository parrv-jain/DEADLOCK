# Architecture

How DEADLOCK is built, for developers and reviewers. Everything here exists in the code. What the pieces promise is tested; where, is listed at the end.

**The central idea:** AI helps to understand a story. It never decides. A deterministic graph and solver make the plan from rules with official sources, and a second, independent program checks it.

## Parts

```mermaid
flowchart LR
    B([Browser]) -->|HTTPS| P[Caddy<br/>reverse proxy]
    P -->|everything else| W[Website<br/>Next.js]
    P -->|"/api/"| A[API<br/>FastAPI]
    A --> E[Planning engine<br/>pure Python]
    A -->|only saved cases| D[(PostgreSQL)]
    A -.->|only invented stories| G[[Gemini API]]
    R["rules/*.yaml"] -->|read at start| A
```

| Part | Task | Where |
|---|---|---|
| Website | Shows plans and collects answers. It never computes a plan | [frontend/](../frontend) |
| API | Checks requests, loads rules, runs the engine, shapes the answer | [backend/app/api/](../backend/app/api/README.md), [services/](../backend/app/services) |
| Engine | Graph, deadlocks, optimisation, independent check. No files, network, clock or database | [backend/app/engine/](../backend/app/engine/README.md) |
| Extraction | Removes numbers, asks Gemini, checks its answer | [backend/app/extraction/](../backend/app/extraction/README.md) |
| Saved cases | Tables, ownership, history | [backend/app/db/](../backend/app/db/README.md) |
| Rules | One YAML file for each area, the only source of requirements | [rules/](../rules/README.md) |
| Proxy | HTTPS and the only entrance on a server. Not used in development | [deploy/Caddyfile](../deploy/Caddyfile) |

In development there is no proxy. The browser asks the API directly, and reaches saved cases through the website, which passes `/api/v1/` on (`rewrites` in [next.config.ts](../frontend/next.config.ts)). On a server, the proxy sends `/api/` straight to the API. Browser, website and API then share one address, so the cookie never crosses a site. The [live site](https://deadlock-lac-six.vercel.app/) uses [free hosting](FREE_DEPLOYMENT.md): Vercel for the website, Render for the API and Neon for the database. There, the backend has a public address of its own. Then the website's server passes `/api/v1/` on itself ([hosted.ts](../frontend/lib/api/hosted.ts)) with a secret, and the backend refuses everybody else ([website.py](../backend/app/api/website.py)).

## From a story to a plan

```mermaid
sequenceDiagram
    actor U as Person
    participant W as Website
    participant A as API
    participant G as Gemini
    participant E as Engine
    opt Only in a fictional demonstration
        U->>W: Describes what happened
        W->>A: Text
        A->>A: Removes what looks like a number
        A->>G: Text and the list of known documents
        G-->>A: Findings, each with a quote
        A->>A: Drops unknown IDs and findings without a quote
        A-->>W: Suggestions
    end
    U->>W: Fills in or corrects the checklist
    U->>W: Confirms the whole case
    W->>A: Confirmed case
    A->>E: Case and verified rules
    E-->>A: Plan, alternatives, or the reason why not
    A-->>W: Result
    U->>W: Reports a refusal, a document, progress
    W->>A: Case and event
    A->>E: Plans again
    E-->>W: New plan and what changed
```

The API keeps nothing between two requests. Each one carries the whole case. That is why planning works without a database and without an AI key.

## Rules as a graph

A document can have several official routes: any one is enough (**OR**). A route needs all of its requirement groups (**AND**). A group needs at least *k* of its items.

```mermaid
flowchart LR
    S[Statement of a neighbour] --> G1{1 of 2}
    O[Old school record] --> G1
    F[Photograph] --> G2{1 of 1}
    G1 -->|and| R1[Route: town hall]
    G2 -->|and| R1
    X[Identity card] --> G3{1 of 1} --> R2[Route: by post]
    R1 -->|or| C([Birth record])
    R2 -->|or| C
    C --> G4{1 of 1} --> R3[Route: interview] --> X
```

*Illustration with invented documents.* The card needs the record, and by post the record needs the card: a circle. It is **not** a deadlock, because the town hall offers a way in.

## How a plan is made

```mermaid
flowchart TD
    C[Confirmed case] --> F
    Y[All rules] --> V{Verified by a person<br/>and still fresh?}
    V -->|no| L[Shown as an unverified lead]
    V -->|yes| F[Routes that apply here and to this person]
    F --> R[Reachability: start with what is held,<br/>use every open route, repeat]
    R -->|reachable| O[CP-SAT: fastest, cheapest,<br/>fewest visits, balanced]
    R -->|blocked| K[Explain: deadlock, missing item,<br/>unanswered question, refused, gap in our data]
    K --> M[Smallest set of items that would help]
    O --> H{Independent check}
    H -->|passes| Z[Plan]
    H -->|fails| N[No plan is shown]
```

- **Reachability** decides what is possible. It ends when nothing new becomes available.
- **Deadlock detection.** A loop in the graph is not enough. A deadlock is a loop that stays shut even if everything outside it were available. NetworkX finds the loops; reachability decides which of them matter.
- **Optimisation.** OR-Tools CP-SAT chooses routes and days. The order of time, cost and visits comes from the person, never from invented exchange rates between days and rupees. Same facts, rules and preference give the same plan: fixed seed, one thread, sorted inputs. If time runs out, the plan says that it is not proven best.
- **Independent check.** [plan_check.py](../backend/app/engine/plan_check.py) checks every plan against the rules again and shares no code with the solver.
- **Replanning.** A refusal, a found document or progress changes the case, never a rule. Completed work stays, and costs nothing twice.

## Rules and people

```mermaid
stateDiagram-v2
    [*] --> draft: researched, something is open
    draft --> review_ready: complete, with sources
    review_ready --> verified: a person compared it with the official page
    verified --> stale: last check too long ago
    stale --> verified: checked again
    draft --> rejected: no such route
```

Only `verified` rules enter a plan. The filter is in one place, where rules are loaded. Demonstrations use an invented country and never mix with real rules.

**Today 2 of 35 real rules are verified,** both for Aadhaar. 8 await review and 25 are drafts. A real case therefore gets a plan for the e-Aadhaar and the Aadhaar card, if the person has what they need, and leads to check for the rest. Complete plans exist for demonstrations.

## Saved cases

Saving is optional and needs no account.

```mermaid
erDiagram
    session_owners ||--o{ recovery_sessions : owns
    recovery_sessions ||--|{ case_revisions : "every version of the case"
    recovery_sessions ||--o{ plans : "every plan"
    case_revisions ||--o{ plans : "made for"
    plans ||--o{ replanning_events : "before and after"
    plans ||--o{ plan_options : alternatives
    plan_options ||--o{ plan_actions : steps
    rule_catalogues ||--o{ plans : "rules of that day"
```

- The browser gets a random key in an `HttpOnly` cookie. The database holds only its hash. Every question to the database starts from the owner, so the ID of a case opens nothing.
- History can be added to, never changed. The database role of the server has no right to do so.
- Stored copies of rules explain old plans. They are never used for new ones.
- A case disappears 30 days after its last use.

## Trust boundaries

```mermaid
flowchart LR
    subgraph outside [Not trusted]
        B([Browser])
        G[[Gemini]]
    end
    subgraph edge [Network edge]
        P[Proxy] --> W[Website]
        P --> A[API]
    end
    subgraph data [Network data, no way to the internet]
        D[(PostgreSQL)]
        T[Operator tools]
    end
    B ==>|1 everything is checked| P
    A ==>|2 numbers removed, answer checked| G
    A ==>|3 role with few rights| D
    T ==>|4 owner, only while a command runs| D
```

Limits for visitors count in the memory of the API, so **one process** runs. Threats and answers: [SECURITY.md](../SECURITY.md). What is stored: [PRIVACY.md](PRIVACY.md).

## Boundaries that tests hold

| Promise | Test |
|---|---|
| The engine imports nothing from API, services, database or AI | `test_engine.py` |
| Only named modules know the database | `test_database_settings.py` |
| Only verified rules are planned with | `test_engine.py`, `test_real_rules.py` |
| Plans are right and best, compared with a slow and simple reference | `test_random_plans.py` |
| Every plan passes the independent check | `test_planner.py`, `python -m tests.mutations` |
| No number reaches AI, log or database | `test_extraction.py` |
| A stranger opens nothing | `test_sessions_api.py`, `e2e/security.mjs` |
| Specification and frontend types match the API | CI job "API contract" |

What was decided on the way, and why: [SCHEDULING_PROPOSAL.md](SCHEDULING_PROPOSAL.md), [PERFORMANCE.md](PERFORMANCE.md), [CI.md](CI.md).
