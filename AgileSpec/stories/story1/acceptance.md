# Story 1: Remove Memory Pages via MCP — Acceptance

## Story

As the memory owner, I want to remove an obsolete or unwanted Memory Page through the MCP server so stale pages can be deleted safely without leaving the Canonical Memory Repository inconsistent.

## Normal Flows

- **Propose (`propose_delete`):** Given an authenticated token with `memory:write` and an existing Memory Page (`page_id`, top-level or nested under `memory/`), returns `proposal_id`, `page_id`, current SHA-256 `version_token`, and exact unified diff (`--- a/memory/<page_id>` -> `+++ /dev/null`) without changing disk or Git.
- **Apply (`apply_update`):** Given Explicit Approval (`proposal_id`) with `memory:write`, enforces the Conflict Gate, unlinks only the target file (leaving empty parent directories intact), records one target-only Git commit (`memory: delete <page_id>`) while preserving unrelated staged files, preserves prior content in Memory History, and returns `{page_id, previous_version_token, version_token: null}`.
- **Post-delete:** Removed pages no longer appear in `search_memory`/`read_memory`. Deleting the last page leaves a valid empty `memory/` directory. Deleted top-level slugs can be recreated via `propose_create`.
- **Referenced pages:** Deleting a page listed in another page's `related_pages` succeeds strictly target-only without blocking or editing other pages.

## Edge Cases

- **Auth:** Unauthenticated calls or tokens without `memory:write` are refused before opening the workspace.
- **Invalid target:** Missing, empty, non-`.md`, traversal (`../`), absolute, or symlink/junction `page_id` values fail without touching disk.
- **Conflict Gate:** `apply_update` refuses if the page was modified, already removed, or replaced by a symlink/junction after proposal.
- **Proposal lifecycle:** Replay, expiration, cross-principal use, using `proposal_id` as `request_id`, and forged/foreign `MemoryWorkspace` approvals are refused.
- **Git safety & rollback:** Untracked or dirty (staged/unstaged) target files are refused before unlinking. If Git commit fails after unlinking, the file is atomically restored on disk, the Git index stays clean, an error is returned, and retrying `apply_update(proposal_id)` succeeds.

## Acceptance Criteria

1. `propose_delete` is exposed on the MCP server and CLI launcher with non-destructive write annotations and `memory:write` enforcement.
2. `propose_delete` returns an exact deletion diff and `version_token` without modifying disk, and rejects invalid/missing targets.
3. `apply_update` deletes only the approved top-level or nested target, leaves empty parent directories and referencing pages untouched, commits `memory: delete <page_id>` target-only, and returns `version_token: null`.
4. Conflict Gate, proposal isolation/replay, dirty/untracked Git checks, and rollback-on-Git-failure all hold.
5. `uv run --no-sync pytest` (including `tests/test_architecture.py`) and `uv run --no-sync mypy` pass.
