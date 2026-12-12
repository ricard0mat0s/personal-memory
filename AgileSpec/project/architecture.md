# Architecture

## Technology Stack & Constraints

- **Language & Runtime:** Python 3.12+ managed with `uv` (`uv.lock` pinned).
- **Core Libraries:** `mcp>=2.0,<3.0` (Streamable HTTP MCP server), `PyYAML` (frontmatter parsing), `PyJWT[crypto]` + `auth0-server-python` (Auth0 RS256 JWT verification & MCP OAuth metadata), `pydantic-settings` (configuration).
- **Persistence:** Local filesystem Markdown files with YAML frontmatter under `<workspace>/memory/`, versioned in Git.
- **Verification:** `pytest` (unit, behavioral, and architecture boundary tests), `mypy` (strict source typechecking).
- **Deployment:** Multi-arch Docker image (`linux/amd64`, `linux/arm64`) published to GHCR, self-hosted via Docker Compose and Watchtower.

## Module Boundaries and Dependency Direction

`personal_memory` is organized around deep modules with thin public interfaces
and a strictly acyclic dependency direction:

```text
server.py  ──▶  mcp/  ──▶  workspace/   (offline, self-contained core)
                 └───▶  git.py          (isolated Git recording seam)
```

- **`workspace/`** (`MemoryWorkspace`, domain value types, domain errors):
  owns Markdown parsing and frontmatter validation, Deterministic Search
  (query validation, scope filtering, lexical ranking, excerpts, and Retrieval
  Request caps), unified-diff proposals, Conflict Gate checks, and atomic
  page creation and replacement. Its internal modules stay private; none
  becomes a caller-facing interface.
- **`git.py`** (`UpdateRecorder`, `GitUpdateRecorder`, `GitRecordingError`):
  isolates Git worktree verification and target-only commits behind a narrow
  seam with both a real Git adapter and test doubles.
- **`mcp/`** (`create_mcp_server()`): the Authorized Connector protocol
  adapter. It owns JSON-safe tool schemas, bounded TTL and principal-isolated
  registries for Retrieval Requests and Proposed Updates, per-tool scope
  authorization (`memory:read` / `memory:write`), and tool registration. It
  calls `MemoryWorkspace` directly without an intermediate pass-through layer.
- **`server.py`** (`main()`, `JwtTokenVerifier`): the composition root for
  CLI/environment configuration, Auth0 RS256 token verification, and HTTP
  transport startup.

The local filesystem remains a local-substitutable dependency: the workspace
root is supplied when constructing `MemoryWorkspace`, and tests use temporary
directories. Do not add a repository port or fake repository while the
Canonical Memory Repository is the sole persistence model.

Architectural Decision Records remain in `docs/adr/`:
- [ADR-0001: MCP OAuth user login via Auth0 DCR](../../docs/adr/0001-mcp-oauth-user-login-via-auth0-dcr.md)
- [ADR-0002: Deep module architecture](../../docs/adr/0002-deep-module-architecture.md)

## Runtime Flows

Domain terms below follow [domain.md](domain.md).

### System Overview

```mermaid
flowchart LR
    User["User"] --> Client["Memory Client (AI Agent)"]
    Auth0["Auth0"] -- "Issue token" --> Client
    Client -- "Streamable HTTP" --> Connector["Authorized Connector"]
    Connector --> Ops["search / read / propose / apply"]
    Ops --> Workspace["MemoryWorkspace"]
    Workspace -- "read and write operations" --> Files["Markdown files"]
    Connector -- "commit" --> Git["GitUpdateRecorder"]
    Git --> Files
```

### Two-Phase Write Flow

Reads (`search_memory`, `read_memory`) require `memory:read` and run within a
bounded Retrieval Request (at most 3 pages and ~1,500 words). Writes require
`memory:write` and are always two-phase so no Memory Page changes without
Explicit Approval and a Conflict Gate check:

```mermaid
sequenceDiagram
    participant U as User
    participant C as Memory Client
    participant S as Authorized Connector (mcp/)
    participant W as MemoryWorkspace
    participant G as GitUpdateRecorder

    C->>S: propose_create / propose_update (memory:write)
    S->>W: validate frontmatter & build unified diff
    S-->>C: proposal_id + diff (TTL & principal-bound)
    C->>U: present exact Proposed Update
    U->>C: Explicit Approval
    C->>S: apply_update(proposal_id)
    S->>W: Conflict Gate check + atomic file write
    S->>G: commit target page only
    S-->>C: applied update (page_id, version_token)
```

## Code Shape

```text
src/personal_memory/
  __init__.py         # Public offline core re-exports
  workspace/
    __init__.py       # MemoryWorkspace interface and orchestration
    _errors.py        # Domain error hierarchy
    _markdown.py      # Private page parsing and frontmatter validation
    _retrieval.py     # Query validation, filtering, deterministic ranking, caps
    _proposals.py     # Private diff, approval matching, and atomic replacement
  mcp/
    __init__.py       # create_mcp_server() entrypoint
    _schemas.py       # Pydantic structured tool responses
    _state.py         # Bounded TTL, principal-isolated state registries
    _authz.py         # Tool-level scope checks and resource scope metadata
    _tools.py         # Tool handlers, annotations, and registration
  git.py              # UpdateRecorder seam and GitUpdateRecorder
  server.py           # CLI, Auth0 JwtTokenVerifier, and HTTP launcher
tests/
  test_workspace.py   # Observable behavior at the MemoryWorkspace seam
  test_architecture.py# Enforces acyclic module boundaries
  mcp/                # Synthetic MCP, authorization, Git, and launcher tests
```

This shape preserves **depth**: each public interface stays small while the
complexity that creates **leverage** and **locality** remains behind it.
