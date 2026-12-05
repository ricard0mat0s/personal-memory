# Personal Memory

## Introduction

Personal Memory provides a private, Git-backed memory workspace that AI
clients can read and update through a controlled interface. It solves the
problem of keeping durable, shared context in files instead of relying only on
an AI provider's transient memory.

The project is built with Python 3.12+, Markdown files with YAML frontmatter,
and a local filesystem-backed `MemoryWorkspace`. An authenticated MCP server
exposes the workspace over Streamable HTTP. Auth0 access tokens protect the
server, and Git records approved memory updates.

## Quick start

Install Python 3.12 or later and [uv](https://docs.astral.sh/uv/), then install
the locked dependencies:

```bash
uv sync --locked
```

For local development, run the tests and type checker:

```bash
uv run --no-sync pytest
uv run --no-sync mypy
```

To run the authenticated MCP server, copy the example environment file,
configure the Auth0 issuer, audience, and allowed subject, then provide a
workspace containing a `memory/` directory:

```bash
cp .env.example .env
uv run personal-memory-server /path/to/workspace
```

The server exposes `search_memory`, `read_memory`, `propose_create`,
`propose_update`, and `apply_update`. Read operations require `memory:read`;
create and update operations require `memory:write`. See
[Connect ChatGPT and Codex](docs/connect-memory-clients.md)
for client and tunnel setup. For an offline example that does not require
Auth0 or a running server, see
`scripts/smoke_authenticated_retrieval.py`.

### Docker Quick Start

To self-host the published container image
(`ghcr.io/ricard0mat0s/personal-memory:latest`) with automatic Watchtower
updates:

```bash
cp .env.example .env
mkdir -p workspace/memory && git -C workspace init && sudo chown -R 1000:1000 workspace
docker compose up -d
```

See [Self-hosting with Docker Compose and Watchtower](docs/self-hosting-docker.md)
for `.env` settings, UID `1000` Git workspace setup, host HTTPS proxy/tunnel
configuration, Watchtower behavior, and `:sha-<shortsha>` rollbacks.

## MCP Tools

All tool calls require an authenticated Auth0 bearer token with the matching
scope:

| Tool | Scope | Role |
| :--- | :--- | :--- |
| `search_memory` | `memory:read` | Deterministic scoped search; starts or reuses a bounded `Retrieval Request` |
| `read_memory` | `memory:read` | Reads a `Memory Page` within the request's page and word caps |
| `propose_create` | `memory:write` | Validates a new `Memory Page` and returns a short-lived `Proposed Update` |
| `propose_update` | `memory:write` | Builds an exact unified diff tied to the target page's current version |
| `apply_update` | `memory:write` | Enforces the `Conflict Gate`, writes atomically, and commits via Git |

## Architecture

The project has three main layers:

- **Memory workspace:** `MemoryWorkspace` loads and validates Markdown pages
  under `<workspace>/memory`, performs deterministic scoped retrieval, enforces
  request word/page budgets, and creates or applies exact creation and update
  proposals.
- **MCP adapter:** `personal_memory.mcp` translates authenticated MCP tool
  calls into workspace operations. It keeps retrieval requests and update
  proposals bounded, short-lived, and tied to the authenticated principal.
- **Server and recording boundary:** `personal_memory.server` validates Auth0
  JWTs and runs the Streamable HTTP transport. Approved updates are atomically
  applied and recorded as Git commits for the target page only.

Parsing, validation, ranking, budgeting, and diff generation remain private
workspace implementation details. The architecture, module boundaries, and
runtime flows are described in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Documentation

- **Domain vocabulary:** [docs/CONTEXT.md](docs/CONTEXT.md)
- **Architecture & runtime flows:** [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)
- **Architectural decisions (ADRs):**
  - [ADR-0001: MCP OAuth user login via Auth0 DCR](docs/adr/0001-mcp-oauth-user-login-via-auth0-dcr.md)
  - [ADR-0002: Deep module architecture](docs/adr/0002-deep-module-architecture.md)
- **Connecting ChatGPT and Codex:** [docs/connect-memory-clients.md](docs/connect-memory-clients.md)
- **Self-hosting with Docker Compose and Watchtower:** [docs/self-hosting-docker.md](docs/self-hosting-docker.md)
