# AGENTS.md — Python Project Development Guide

This document defines engineering standards and operating rules for AI coding agents and contributors. **Python** is the primary language; **uv** manages Python versions, environments, dependencies, and project workflows.

**Core principle:** Understand before modifying; make focused, verifiable changes; protect existing work; and leave the repository ready for the next contributor. Apply requirements proportionally to the task. Project-specific rules extend this baseline, subject to higher-priority instructions and safety requirements.

# Part I — Engineering Standards

## 1. Python and repository structure

- Declare supported Python versions using `requires-python` in `pyproject.toml`; use syntax and APIs compatible with that range. Significant compatibility changes require approval.
- Prefer `src/<package_name>/` for importable code, `tests/` for tests, and `docs/` for project knowledge. This is a default, **not** a mandate to restructure an existing project.
- Keep modules cohesive, interfaces understandable, and dependencies explicit. Separate domain logic from infrastructure and presentation where useful; avoid premature abstractions and unrelated refactors.
- Document significant architectural decisions in `docs/architecture.md` or `docs/decisions/`.

## 2. Code quality

- Write readable, idiomatic Python with meaningful names, clear control flow, and appropriate type annotations.
- Prefer standard-library tools (`pathlib`, context managers, dataclasses, enums, protocols) where they genuinely improve clarity.
- Avoid mutable default arguments, hidden global state, unnecessary inheritance, and broad exception suppression.
- Use **Ruff** for formatting and linting. Recommended baseline: `E`, `F`, `I`, `B`, `UP`, plus selected `SIM`, `C4`, and `RUF` rules. Configure exact selections and justified exclusions in `pyproject.toml`.
- Use **BasedPyright** in `standard` mode by default. Annotate public interfaces and new nontrivial code. Prefer precise types; justify `Any` and suppressions.
- Do not weaken linting, type checking, or tests merely to obtain a passing result. Avoid repository-wide auto-fixes unrelated to the task.

## 3. uv, dependencies, and packaging

Use uv instead of mixing environment and dependency managers unless the project documents an exception.

```sh
uv sync
uv add <package>
uv add --dev <package>
uv remove <package>
uv run <command>
uv lock --check
uv build
```

- Before adding a dependency, consider the standard library and existing dependencies. Evaluate maintenance, compatibility, licensing, security, and operational cost. Small justified additions are allowed; major or consequential additions require approval. Do not reimplement mature libraries merely to avoid dependencies.
- `pyproject.toml` declares supported Python versions and compatible dependency constraints; `uv.lock` records exact resolved versions for development and CI. Commit `uv.lock` by default unless project policy states otherwise. Never hand-edit resolved lockfile contents.
- For published libraries, declare consumer-compatible dependency ranges independently of the development lockfile.
- Prefer `uv_build` for straightforward pure-Python distributions; use another PEP 517 backend where justified. Not every application needs a distributable package; run `uv build` when packaging is relevant.

## 4. Reliability and security

- Validate untrusted inputs at system boundaries; use actionable errors. Catch exceptions where recovery, cleanup, translation, or reporting is meaningful. Keep programming errors visible during development.
- Protect persistent data from corruption and partial writes. Treat external files, network responses, and user input as untrusted.
- Never commit credentials, tokens, keys, or secrets, or expose them in logs and examples. Use appropriate configuration and secret handling.
- Do not perform destructive operations without authorization or overwrite unrelated user or agent changes.

## 5. Testing

- Use **pytest** by default. Behavioral changes require appropriate tests; bug fixes should have regression tests. TDD is encouraged but optional.
- Test meaningful edge cases and failure paths; prefer deterministic, isolated unit tests and reusable fixtures.
- Add integration, end-to-end, property-based, performance, or security tests when relevant. Coverage is useful but no universal percentage is mandated.
- Do not delete failing tests, weaken assertions, or introduce broad skips to disguise a defect.

## 6. Containers and deployment (conditional)

Apply this section **only** if the project uses OCI containers; do not introduce containers solely because this policy exists.

- Prefer **Wolfi**, then **Alpine**. Other maintained bases are allowed when native-library compatibility, Python support, security, performance, or operations justify them. Check musl/native-wheel compatibility.
- Require explicit **version tags** rather than floating tags such as `latest`; recommend immutable **digest pinning** for stronger reproducibility. Tags can be mutable; digests identify specific content.
- Prefer minimal bases with explicitly selected runtime dependencies over unnecessarily large prebundled application images; permit justified exceptions.
- Use multi-stage builds when beneficial; omit build tools, caches, and unnecessary packages from final images; run as non-root when practical; minimize privileges; never bake secrets into images or layers.
- Verify the image builds and runs with the project's Python and native dependencies. For more detailed requirements, add `docs/agent-rules/containers.md` and reference it below.

# Part II — Agent Operations

## 7. Initialization and orientation

**At the beginning of each task:**

1. Read this `AGENTS.md`.
2. Inspect the current Git branch, status, and uncommitted changes.
3. Check `docs/current-work.md` (or `docs/current-work/` if adopted) for active tasks, ownership, blockers, and handoffs.
4. Identify the relevant code, tests, and applicable project-specific rules.

**Read additional documentation as needed:** `README.md` for unfamiliar project purpose; `docs/architecture.md` for component/interface changes; `docs/development.md` for tooling; `docs/roadmap.md` for prioritization; `docs/decisions/` when revisiting past decisions; and relevant `docs/agent-rules/` modules.

Do not assume unfamiliar changes are abandoned. Avoid loading unrelated documentation for small tasks.

## 8. Planning and autonomy

Workflow: **Orient → Plan → Implement → Verify → Document → Handoff**.

- Small, scoped tasks may proceed after orientation. Complex tasks require a written plan covering scope, affected components, approach, risks, verification, and approval points; record significant active plans in `docs/current-work.md`.
- Agents may autonomously implement routine requested work, refactor within scope, add tests, run tools, update documentation, add small justified dependencies, and make focused local commits.
- **Ask approval** before major architectural changes, consequential dependencies, breaking compatibility changes, destructive data/filesystem operations, production infrastructure changes, or significant scope expansion.
- Do not expand a task merely because additional improvements seem useful.

## 9. Implementation and verification

- Inspect existing code, tests, interfaces, and patterns before editing; avoid duplicate functionality and unrelated refactors.
- Make incremental changes, preserve behavior except where intentionally changed, and keep the repository recoverable.
- Standard verification commands (use project-documented equivalents where applicable):

```sh
uv run ruff check .
uv run ruff format --check .
uv run basedpyright
uv run pytest
```

- Targeted checks are fine during iteration; before completion run all applicable checks, using full-project checks when practical.
- Conditional checks: `uv lock --check` and `uv build` for dependencies/packaging; compatibility tests for APIs; migration/rollback/integrity tests for databases; visual/interaction tests for GUIs; benchmarks for hot paths; security checks for sensitive code; image build/runtime checks for containers.
- Fix failures introduced by the task. Investigate and report pre-existing, unrelated, or environmental failures without silently expanding scope. Never claim an unrun check passed.
- If work remains incomplete, leave a safe state and record blockers, verification gaps, and concrete next steps.

## 10. Git and concurrent agents

- Inspect status before editing; preserve unrelated changes. Never reset, clean, discard, or overwrite unfamiliar work without authorization. Review diffs and stage only task-owned files.
- **Local commits are allowed but not required** for completed, verified tasks. Use focused, descriptive commits; do not amend another contributor's commits without authorization.
- Incomplete checkpoint commits are permitted only when explicitly requested or necessary for a clearly identified recovery/handoff; label them as incomplete.
- **Explicit approval is required** for pushing, creating pull requests, merging, rewriting remote history, or other consequential remote operations.
- Prefer separate Git worktrees for concurrent agents, while supporting coordinated shared workspaces. Each worktree may have its own `.venv` and share uv's package cache.
- Coordinate ownership and changes to shared files such as `pyproject.toml` and `uv.lock`. Re-read shared files before edits; report conflicts rather than overwriting or automatically repairing another agent's work.
- Default to `docs/current-work.md` for active tasks. Projects with substantial concurrency may use individual records under `docs/current-work/`; identify owner (if known), status, branch/worktree, affected components, blockers, and next actions. Do not infer abandonment from inactivity.

# Part III — Project Continuity

## 11. Documentation

Update documentation only when materially affected; do not create paperwork for trivial edits.

| Location | Purpose |
| --- | --- |
| `docs/architecture.md` | Current components, boundaries, and interfaces |
| `docs/development.md` | Accurate setup, run, test, and debugging commands |
| `docs/decisions/` | Significant decisions, alternatives, rationale, and consequences (ADRs) |
| `docs/roadmap.md` | Milestones, priorities, and planned work |
| `docs/devlog.md` | Concise history of meaningful completed work and verification |
| `docs/current-work.md` | Current active work, blockers, and handoffs; resolve entries when done |
| `docs/agent-rules/` | Optional project-specific standards, created only as needed |

`devlog.md` is not a chat transcript or duplicate of every Git commit. `current-work.md` is a live state record, not permanent history. Move lasting outcomes to the appropriate permanent document when closing active work.

## 12. Project-specific rules

Only create modules the project needs under `docs/agent-rules/` (e.g. `api.md`, `database.md`, `cli.md`, `gui.md`, `async.md`, `data.md`, `performance.md`, `security.md`, `containers.md`, `library.md`).

**Applicable modules for this project:**

- `docs/agent-rules/tom-plugin.md`: read before touching anything under `src/tom_catshtm/` except `core/`, i.e. Django views, templates, template tags, `apps.py` integration points, the DataService, the harvester, or the test settings.
- `docs/agent-rules/catshtm.md`: read before changing `src/tom_catshtm/core/` or anything that calls `catsHTM`.

Agents must read applicable modules before making related changes. Modules may extend or specialize these rules, but must not silently weaken universal safety requirements. Resolve genuine conflicts according to applicable instruction priority and seek clarification when needed.

## 13. Definition of done and handoff

Before reporting completion, verify that:

- [ ] Requested behavior is implemented and unintended regressions avoided.
- [ ] Behavioral changes have appropriate tests; applicable checks were run.
- [ ] Introduced failures are fixed; pre-existing/environmental failures are reported.
- [ ] The diff contains no unintended changes; dependency and config changes are justified.
- [ ] Relevant architecture, decisions, roadmap, devlog, and active-work records are updated where warranted.
- [ ] Any local commit contains only intended work; unresolved risks and blockers are recorded.

**Final report:** Summarize changes, checks and results, significant documentation updates, commit ID (if any), and remaining limitations or next steps. Be concise, factual, and explicit about unverified work.
