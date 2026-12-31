# Documentation

Where to find what. New here? Start with the [project README](../README.md), then the [demo guide](DEMO_GUIDE.md).

## For judges

| Question | Document |
|---|---|
| What does it do, and how do I try it? | [Demo guide](DEMO_GUIDE.md), [live site](https://deadlock-lac-six.vercel.app/) |
| How does it work? | [Architecture](ARCHITECTURE.md), with diagrams |
| Which algorithms? | [Planning engine](../backend/app/engine/README.md): reachability, deadlocks, CP-SAT model, objectives |
| Where do the real rules come from? | [Rule research](RULE_RESEARCH.md), with official sources, contradictions and open questions |
| What can it not do? | [Limits](../README.md#limits-you-should-know), [limits of the engine](../backend/app/engine/README.md#limits) |
| Is it safe and private? | [Security](../SECURITY.md), [Privacy](PRIVACY.md) |
| Who built it, and with which AI tools? | [Contributions](../CONTRIBUTIONS.md) |
| What is being submitted? | [Submission](SUBMISSION.md) |

## Algorithms and design

- [Architecture](ARCHITECTURE.md): parts, data flow, trust boundaries, and the tests that hold them
- [Planning engine](../backend/app/engine/README.md): how it decides, the model, objectives, limits
- [Scheduling](SCHEDULING_PROPOSAL.md): results on the same day, with proof and measurements
- [Performance](PERFORMANCE.md): measured times, and how large a problem may be
- [API](../backend/app/api/README.md), [saved cases](../backend/app/db/README.md), [AI extraction](../backend/app/extraction/README.md)

## Rules and sources

- [Rule research](RULE_RESEARCH.md): what was found, what is missing, what to ask each office
- [Rule format](../rules/README.md): the YAML files, and how a person verifies a rule
- [Approval packet](APPROVAL_PACKET.md): the short version for the person who decides
- [Verification packet](VERIFICATION_PACKET.md): rules that await review
- [Open rules](OPEN_RULES.md): all others, with their open questions

## Run and deploy

- [Local setup](LOCAL_SETUP.md): Windows, step by step, with all test commands
- [Free hosting](FREE_DEPLOYMENT.md): Vercel, Render and Neon. **The live site runs this way**
- [One Linux server](DEPLOYMENT.md) and its [handover](HANDOVER.md): the other way, not in use
- [Automatic checks and releases](CI.md)

## Using it

- [User guide](USER_GUIDE.md): from the checklist to the printed plan

## Project

- [Development plan](../DEVELOPMENT_PLAN.md): phases, decisions and what is open
- [Third-party notices](THIRD_PARTY.md)
- [CLAUDE.md](../CLAUDE.md): the instructions that Claude Code worked with
