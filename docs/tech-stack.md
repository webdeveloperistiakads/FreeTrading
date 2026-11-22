# Tech Stack

Languages, frameworks and tooling. The repository has **no manifests** (`package.json`, `composer.json`), so nothing is installed or version-pinned. Everything below is **Planned**, taken from the owner's instructions.

| Area | Technology | Status |
| --- | --- | --- |
| Frontend framework | Next.js (React, TypeScript expected) | Planned |
| Styling | Tailwind CSS | Planned |
| UI components | shadcn/ui | Planned |
| Backend framework | Laravel (PHP) | Planned |
| Database | PostgreSQL | Planned |

## Hints in the repository

`.gitignore` ignores `.next/`, `node_modules/`, `*.tsbuildinfo` and `.env.vercel.example`. This is consistent with Next.js and npm, and possibly Vercel hosting, but it is only a hint. It does not confirm a package manager or host.

## Open decisions

- Package managers (npm, pnpm, yarn, or others) and the Node.js and PHP versions.
- Whether TypeScript strict mode, ESLint and Prettier (frontend) and Pint or PHPStan (backend) are used.
- Test frameworks (see [folder.md](folder.md) for test locations).
- Hosting and deployment target.

Record outcomes in [decisions.md](decisions.md). Add version requirements only after a manifest specifies them. Add commands only after they exist.
