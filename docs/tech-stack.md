# Tech Stack

| Area | Technology | Status |
| --- | --- | --- |
| Frontend framework | Next.js (React, TypeScript) | Implemented |
| Styling | Tailwind CSS | Implemented |
| UI components | shadcn/ui | Planned |
| Backend language | Python 3.12 (pinned with `uv python pin 3.12`) | Skeleton |
| Backend framework | FastAPI, Pydantic v2 | Skeleton |
| ORM and migrations | SQLAlchemy 2 (async) + asyncpg, Alembic | Skeleton |
| Database | PostgreSQL 16 | Skeleton |
| Cache, rate limits, queue broker | Redis 7 | Skeleton |
| Background jobs | Celery (Redis broker) | Skeleton |
| Search | Meilisearch | Planned (Phase 3) |
| File storage | S3 / Cloudflare R2 (MinIO locally) | Planned (Phase 3) |
| Backend packages | uv | Implemented |
| Backend quality | ruff, mypy (strict), pytest | Implemented |
| Containers | Docker, docker-compose | Written, not yet run |

## Hints in the repository

`.gitignore` ignores `.next/`, `node_modules/`, `*.tsbuildinfo` and `.env.vercel.example`, consistent with Next.js and possibly Vercel hosting.

## Open decisions

- Frontend package manager and Node version.
- Hosting and deployment target.

Record outcomes in [decisions.md](decisions.md).
