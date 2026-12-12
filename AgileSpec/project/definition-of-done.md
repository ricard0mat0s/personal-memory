# Definition of Done

Every user story implemented in this repository must satisfy all criteria below
before it is considered complete.

## 1. Specification & Tracking

- Story specifications exist in `AgileSpec/stories/story<N>/`:
  - `acceptance.md` (normal flows, edge cases, and verifiable acceptance criteria)
  - `design.md` (technical design aligned with `AgileSpec/project/architecture.md` and `AgileSpec/project/domain.md`)
- The owner has approved the story specification before implementation begins.
- A GitHub Issue has been created for the story implementation, referencing `AgileSpec/stories/story<N>/`.

## 2. Implementation & Architecture

- Work is implemented on a dedicated branch from `main` (e.g., `feat/<issue>-<slug>`, `fix/<issue>-<slug>`, or `chore/<issue>-<slug>`).
- Changes preserve the module boundaries and acyclic dependency direction defined in `AgileSpec/project/architecture.md` (enforced by `tests/test_architecture.py`).
- Naming, tool contracts, and invariants follow `AgileSpec/project/domain.md` (Bounded Retrieval, Explicit Approval, Conflict Gate, target-only Git commits).
- Commits are focused and reference the GitHub Issue.

## 3. Automated Verification

- Full local test suite passes: `uv run --no-sync pytest` (including new behavioral tests covering normal and edge cases from `acceptance.md`).
- Static type checking passes: `uv run --no-sync mypy`.
- All Pull Request CI checks pass:
  - Tests on Ubuntu and Windows (Python 3.12)
  - Typecheck on Ubuntu (Python 3.12)
  - Container smoke test (`linux/amd64`)
- If an acceptance criterion requires live Auth0 or cross-client verification, that evidence is explicitly reported or marked incomplete rather than inferred from synthetic tests.

## 4. Pull Request & Review

- A Pull Request is opened against `main` linking and closing the GitHub Issue (`Closes #<issue>`).
- The PR description maps each acceptance criterion from `acceptance.md` to its verification evidence and notes key decisions or tradeoffs.
- The owner reviews and approves the Pull Request before merge.

## 5. Consolidation

- Any new architectural patterns, module changes, tool contracts, or domain terms introduced by the story are consolidated back into `AgileSpec/project/` (`architecture.md`, `domain.md`, `backlog.md`) and `README.md` (when public behavior changes).
- The story's status in `AgileSpec/project/backlog.md` is updated to `Done`.
