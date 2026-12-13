# Story 1: Remove Memory Pages via MCP — Design

Follows the module boundaries in [architecture.md](../../project/architecture.md) (`server.py -> mcp/ -> workspace/ + git.py`) and vocabulary in [domain.md](../../project/domain.md).

## Decisions

1. **Tools & commit:** Add `propose_delete(page_id)` (non-destructive hint, `memory:write`), execute via existing `apply_update(proposal_id)` (`destructive_hint=True`), and commit as `memory: delete <page_id>`.
2. **Result shape:** Widen `version_token` on `AppliedUpdate` and `AuthenticatedAppliedResult` to `str | None`; return `previous_version_token=<sha256>` and `version_token=None` on delete.
3. **Target-only policy:** Allow deleting pages referenced in other pages' `related_pages` (no blocking, no cross-file edits) and leave empty parent directories intact.
4. **Operation tracking:** Replace `version_token is None` / `create: bool` inference with an explicit `UpdateOperation = Literal["create", "update", "delete"]` across `MemoryWorkspace`, `PendingProposal`, and `UpdateRecorder` while keeping `ProposedUpdate` / `ExplicitApproval` public fields unchanged.

## MCP Contract

| Tool | Scope | Annotations | Input -> Output |
| :--- | :--- | :--- | :--- |
| `propose_delete` | `memory:write` | `read_only=False, destructive=False` | `page_id: str` -> `AuthenticatedProposalResult(proposal_id, page_id, version_token, diff)` |
| `apply_update` | `memory:write` | `read_only=False, destructive=True` | `proposal_id: str` -> `AuthenticatedAppliedResult(page_id, previous_version_token, version_token: str \| None)` |

## Module Changes

- **`workspace/_proposals.py`:** Widen `AppliedUpdate.version_token: str | None`. Add `propose_deletion(page)` (unified diff to `/dev/null`) and `delete_atomically(target, expected_markdown, memory_root)` (containment/link check, content re-check, Windows `PermissionError` retry).
- **`workspace/__init__.py`:** Store `(proposal, operation, markdown | None)` in `_pending_updates`. Add `propose_delete(page_id)` (validates existing page via `_load_pages()`). Dispatch `_apply_update` by operation; `_apply_deletion` runs Conflict Gate, `delete_atomically`, and rolls back via `create_atomically` if `after_application` fails.
- **`git.py`:** Export `UpdateOperation`. Update `UpdateRecorder` / `GitUpdateRecorder` to take `operation: UpdateOperation = "update"` and `version_token: str | None`. Delete `prepare` reuses tracked + clean checks; delete `record` verifies file absence and runs `git commit --only -m "memory: delete <page_id>" -- <target>` (preserves unrelated staged files; leaves index clean on failure).
- **`mcp/` (`_schemas.py`, `_state.py`, `_tools.py`):** Widen `AuthenticatedAppliedResult.version_token`. Store `operation` on `PendingProposal`. Register `propose_delete` in `AVAILABLE_TOOLS` and pass `pending.operation` in `apply_update`.
- **`server.py`:** Drop the duplicated hardcoded `exposed_tools` set so the launcher defaults to `AVAILABLE_TOOLS`.

## Verification & Consolidation

- **Tests:** Add deletion coverage in `tests/test_workspace.py` and `tests/mcp/` (`test_propose_update.py`, `test_apply_update.py`, `test_authorization.py`, `test_tool_annotations.py`, `test_tool_metadata.py`, `test_server_process.py`), plus `uv run --no-sync pytest` and `uv run --no-sync mypy`.
- **Post-merge consolidation:** Update `AgileSpec/project/architecture.md`, `domain.md` (include deletion in Explicit Update), `backlog.md` (Story 1 -> `Done`), and `README.md`.
