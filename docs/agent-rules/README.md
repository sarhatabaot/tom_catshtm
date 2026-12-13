# Optional agent rules

Create specialized rule files **only when needed**. Examples: `api.md`, `database.md`, `cli.md`, `gui.md`, `async.md`, `data.md`, `performance.md`, `security.md`, `containers.md`, `library.md`.

For every new module:

1. Define its scope and when it applies.
2. State actionable rules and any project-specific commands.
3. Reference its path and trigger condition in root `AGENTS.md` section 12.
4. Avoid duplicating or weakening the universal safety rules.
5. Remove or revise obsolete rules when the project changes.

Container rules, when needed, should reflect the default policy: **Wolfi preferred, Alpine secondary, explicit version tags required, digest pinning recommended, minimal explicitly assembled runtime dependencies preferred with justified exceptions.**
