# Third-party notices

What DEADLOCK is built with. Licences were read from the installed packages and `package-lock.json` on 31 December 2026. The exact versions are in [requirements.lock](../backend/requirements.lock) and [package-lock.json](../frontend/package-lock.json). This is an overview, not legal advice.

No source code or binary of a dependency is stored in this repository. The components in `frontend/components/ui` follow the patterns of shadcn/ui.

## Main components

| Component | Use | Licence |
|---|---|---|
| [Next.js](https://nextjs.org), [React](https://react.dev) | Website | MIT |
| [Tailwind CSS](https://tailwindcss.com), [shadcn/ui](https://ui.shadcn.com), [Base UI](https://base-ui.com) | Design | MIT |
| [React Flow](https://reactflow.dev) (`@xyflow/react`) | Dependency graph. Its name stays visible in the graph | MIT |
| [Lucide](https://lucide.dev) | Icons | ISC |
| [FastAPI](https://fastapi.tiangolo.com), [Pydantic](https://pydantic.dev), [SQLAlchemy](https://www.sqlalchemy.org), [Alembic](https://alembic.sqlalchemy.org) | Backend | MIT |
| [OR-Tools](https://developers.google.com/optimization) | CP-SAT solver | Apache 2.0 |
| [NetworkX](https://networkx.org) | Loops in the graph | BSD 3-Clause |
| [Google Gen AI SDK](https://github.com/googleapis/python-genai) | Gemini | Apache 2.0 |
| [psycopg](https://www.psycopg.org) | PostgreSQL driver | LGPL 3.0 |
| [PostgreSQL](https://www.postgresql.org) | Database | PostgreSQL Licence |

## Licences that ask for more

- **LGPL 3.0:** `psycopg`, and `libvips` inside `sharp`, an optional part of Next.js. Both are used unchanged, as separate packages.
- **MPL 2.0:** `certifi`, and `lightningcss` and `axe-core` during development. Used unchanged.
- **CC BY 4.0:** [caniuse-lite](https://github.com/browserslist/caniuse-lite), data of [caniuse.com](https://caniuse.com), used while building the website.

All others have permissive licences such as MIT, ISC, BSD and Apache 2.0.

## Typefaces

[Atkinson Hyperlegible Next and Mono](https://www.brailleinstitute.org/freefont/) by the Braille Institute, under the SIL Open Font License 1.1. Next.js fetches them while building, and the site serves them itself.

## Own material

The logo and the pictures in [images/](images) were made for this project. The pictures show the live site with fictional data. Quotes in [rules/](../rules) come from the official pages named beside them and belong to their publishers. They are there as evidence for each rule.

## Services

Vercel, Render, Neon, Google Gemini and GitHub are used under their own terms.
