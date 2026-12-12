# Project Backlog

## Vision

Personal Memory provides a private, single-user, Git-backed Markdown memory
workspace that supported AI clients can search, read, and explicitly update
through an authenticated MCP server. It keeps durable knowledge in
human-readable files under version control rather than relying on transient
provider-owned memory.

## Delivered Baseline (v0)

These capabilities are already implemented in the repository and form the
baseline for future AgileSpec stories:

| ID | Story | Status |
| :--- | :--- | :--- |
| Baseline-1 | Deterministic scoped search (`search_memory`) and bounded reading (`read_memory`) within Retrieval Caps (at most 3 pages and ~1,500 words) | Done |
| Baseline-2 | Two-phase page creation (`propose_create` + `apply_update`) with frontmatter validation, Explicit Approval, Conflict Gate, and target-only Git commits | Done |
| Baseline-3 | Two-phase page modification (`propose_update` + `apply_update`) with exact unified diffs, Conflict Gate, and atomic replacement | Done |
| Baseline-4 | Permitted Memory Scopes and frontmatter guidance exposed in MCP tools and domain errors | Done |
| Baseline-5 | Auth0 OAuth user login via Dynamic Client Registration (PKCE), exact allowed-subject enforcement, and per-tool scopes (`memory:read`, `memory:write`) | Done |
| Baseline-6 | Multi-arch container publishing to GHCR and Docker Compose + Watchtower self-hosting | Done |

## Backlog

### Story 1: Remove Memory Pages via MCP

- **Status:** Todo
- **Priority:** High
- **Story:** As the memory owner, I want to remove an obsolete or unwanted Memory Page through the MCP server so that stale pages can be deleted safely without leaving the Canonical Memory Repository inconsistent.
- **Key constraints to refine during Specification:**
  - Must require `memory:write` and follow the two-phase write flow (proposal + Explicit Approval before deletion).
  - Must enforce the Conflict Gate against the target page's current version before removing the file.
  - Must record the removal as a target-only Git commit so Memory History preserves prior versions.
  - Must define exact MCP tool contract, error cases (missing page, stale version, invalid path), and whether `apply_update` executes deletion proposals.

## Out of Scope

- Multi-user tenancy or shared team workspaces.
- Semantic/embedding search or opaque ranking.
- Automatic or silent memory capture from raw chat transcripts.
- Replacing Git and Markdown files as the Canonical Memory Repository.
