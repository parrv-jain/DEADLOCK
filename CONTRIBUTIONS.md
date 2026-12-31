# Contributions

Who built DEADLOCK, and with which AI tools.

> **Draft, not yet approved by the team.** Everything marked **To confirm** needs an answer from the person concerned. Nothing here has been guessed.

## Team and original allocation

This is how the work was divided at the start. It is a plan, not proof of who did what.

| Member | Initial responsibility |
|---|---|
| Parrv Jain | AI integration and rule research |
| Harshit Karwasra | Backend |
| Tanmay Jindal | Frontend |

## What the records show

Sources: the Git history of all branches, the pull requests, and the documents in this repository, as of 31 December 2026 (commit `5b626e5`).

| Record | Finding |
|---|---|
| Commits, without merges | 26: 25 under the Git identity `parrv-jain`, and 1 by Dependabot in a pull request that is still open |
| Pull requests | 21. 20 were opened and merged from the account `parrv-jain`, 1 was opened by Dependabot. None has a review |
| Commits under the name of Harshit Karwasra or Tanmay Jindal | None |
| Commits with a note that Claude was a co-author | All 25 |

**What this does not show:** a Git identity says which account was set up on the computer. It does not say who sat at the keyboard, gave the instructions, tested, researched or decided. Work done together at one computer, or outside Git, leaves no trace here.

| Work, by commit | Branch | Git identity |
|---|---|---|
| Development environment (`4ee6ded`) | - | `parrv-jain` |
| Rule format, loader and first rules (`2f6dcb2`) | `feature/ai-rules` | `parrv-jain` |
| Graph, reachability, deadlocks (`78752ec`) | `feature/backend` | `parrv-jain` |
| CP-SAT optimiser and schedules (`80b53a7`) | `feature/backend` | `parrv-jain` |
| Planning API and replanning (`8734476`) | `feature/backend` | `parrv-jain` |
| Dashboard, graph view, onboarding (`7d88634`) | `feature/frontend` | `parrv-jain` |
| Gemini extraction (`12fdce1`) | `feature/ai-rules` | `parrv-jain` |
| Rule research for Delhi (`ca496cf`) | `feature/ai-rules` | `parrv-jain` |
| Results on the same day (`380988d`) | `feature/backend` | `parrv-jain` |
| Database, saved cases, history (`e267581`, `06f7026`) | `feature/backend` | `parrv-jain` |
| Applications in progress, checklist, print (`14f1419`) | `feature/backend` | `parrv-jain` |
| Security, privacy, reliability (`d29a43d`) | `feature/backend` | `parrv-jain` |
| Automatic checks, containers, guides (`e6c1668` to `2559e0d`) | `feature/ci-cd` | `parrv-jain` |
| Release candidate, redesigned pages (`c7b7b6a`, `c32240f`, `9d2d61f`, `16677e3`) | `feature/release-rc1`, `feature/final-improvements` | `parrv-jain` |
| Free hosting (`bec092d`, `664ed81`) | `feature/cloud-deployment` | `parrv-jain` |

One piece of work is recorded by name: **Parrv Jain** compared two rules with their official sources and approved them on 31 December 2026 ([RULE_RESEARCH.md](docs/RULE_RESEARCH.md), [aadhaar.yaml](rules/aadhaar.yaml)).

## To confirm

Each member fills in their own part. Write only what you did yourself, and name something that shows it where you can: a decision, a design, a test session, a document.

| Question | Parrv Jain | Harshit Karwasra | Tanmay Jindal |
|---|---|---|---|
| What did I work on? | **To confirm** | **To confirm** | **To confirm** |
| How is it recorded: in the commits above, under another account, or outside Git? | **To confirm** | **To confirm** | **To confirm** |
| Which AI tools did I use, and for what? | **To confirm** | **To confirm** | **To confirm** |
| I have read this page and approve it (date) | **To confirm** | **To confirm** | **To confirm** |

For the whole team:

- [ ] Who had the idea and shaped the product?
- [ ] Who set up Vercel, Render and Neon? GitHub shows the deployments under the account `parrv-jain`
- [ ] Who tested the live site, and who makes the presentation and the video?

## AI tools

Two things must be kept apart: AI that **helped to build** DEADLOCK, and AI that **works inside** it.

### Used to build it

| Tool | What it did | Evidence |
|---|---|---|
| **Claude Code** (Anthropic) | **Extensive.** It wrote code, tests and documentation, on the team's instructions, throughout the project. It also read official pages and drafted the real rules, and prepared this page, the README and the screenshots | Every commit under a team identity names Claude as co-author. Its instructions are in [CLAUDE.md](CLAUDE.md). [RULE_RESEARCH.md](docs/RULE_RESEARCH.md) says that an AI assistant did the research |
| **ChatGPT** (OpenAI) | **To confirm:** whether it was used, by whom and for what, for example for ideas, planning or prompts | No trace in the repository |
| **GitHub Copilot** | **To confirm:** whether it was used, by whom and for what | No trace in the repository |

What stayed with people: AI may prepare a rule, but only a person can mark it as verified. The program enforces the evidence, and a test lists the approved rules.

### Works inside the product

| Tool | What it does | What it may not do |
|---|---|---|
| **Google Gemini API** (`gemini-3.5-flash-lite`) | Reads a fictional description in a demonstration, and suggests which documents were lost, are held and are needed | State a rule, suggest a route, make or order a plan, or answer for the person |

Plans come from the deterministic engine: an AND/OR graph, NetworkX and OR-Tools CP-SAT. No AI takes part in planning. The app also works without a Gemini key. Limits and privacy: [extraction/README.md](backend/app/extraction/README.md).

Dependabot, which proposes updates of dependencies, is automation and not AI.
