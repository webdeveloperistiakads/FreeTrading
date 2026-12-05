# Language Conventions

Conventions for documentation, comments, identifiers and user-facing text. Programming language versions are in [tech-stack.md](tech-stack.md).

## Proposed

- **Documentation and code comments:** English, concise, using the terminology in [project.md](project.md).
- **Identifiers:** English. Follow each framework's norms: Python PEP 8 (snake_case functions and modules, PascalCase classes); database tables and columns in snake_case; TypeScript PascalCase components and camelCase functions.
- **Terms:** use "company" for a tenant and keep module names consistent with [project.md](project.md) (for example employees, departments, designations).

## Open decisions

- **User-facing languages:** the repository has no evidence of the product's UI language or whether more than one is needed.
- **Translation storage, locale selection and fallback:** not decided; they depend on the previous point.
- **Date, time, number and currency formats, and the time zone for stored timestamps:** not decided. The product is trading-related by name, so currency handling may matter. Confirm in [decisions.md](decisions.md).
