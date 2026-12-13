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

### Milestone: Security Hardening

Sequenced security milestone (GitHub Milestone: **Security Hardening**, `#1`)
covering Repo & CI/CD, Dependencies & SAST, Container & Supply Chain, and
OWASP/MCP Runtime Hardening with an all-open-source, GitHub-native toolchain.
Rollout sequence: **Story 2 -> Story 3 -> Story 4 -> Story 5 -> Story 6**,
fixing baseline findings inside each story PR so new checks become blocking PR
gates (keeping OpenSSF Scorecard advisory/scheduled).

#### Story 2: Prevent Secret Leaks & Harden CI/CD Posture

- **Status:** Todo
- **Priority:** High
- **Tracking:** GitHub Issue #34 (Milestone: Security Hardening)
- **Story:** As the memory owner, I want automated secret scanning, GitHub Actions workflow security linting, and a repository security baseline so that accidental credential leaks or unsafe workflow changes are blocked before merge.
- **Key constraints to refine during Specification:**
  - Add Gitleaks PR and full-repository secret scanning in CI as a blocking PR gate with SARIF upload to the GitHub Security tab.
  - Add `zizmor` CI linting for `.github/workflows/` as a blocking PR gate and fix baseline findings (such as `persist-credentials: false`).
  - Add a scheduled / `main`-branch OpenSSF Scorecard workflow uploading SARIF to the Security tab (advisory, non-blocking).
  - Add root `SECURITY.md` with responsible disclosure policy and document one-time GitHub repository UI toggles (branch rulesets, Push Protection, Dependabot alerts).
- **Primary learning resources:** GitHub Docs (Security Hardening for GitHub Actions), OpenSSF Scorecard Checks (`scorecard.dev`), OWASP Secrets Management Cheat Sheet.

#### Story 3: Audit & Minimize Python Dependencies

- **Status:** Todo
- **Priority:** High
- **Tracking:** GitHub Issue #35 (Milestone: Security Hardening)
- **Story:** As the memory owner, I want unused runtime dependencies removed and automated vulnerability auditing and update PRs enabled so that the server's dependency attack surface stays minimal and patched.
- **Key constraints to refine during Specification:**
  - Prune verified unused runtime dependencies from `pyproject.toml` (`auth0-server-python`, `flask[async]`, `markupsafe`, `pydantic-settings`), declare direct `pydantic` explicitly, and regenerate `uv.lock`.
  - Add `pip-audit` as a dev dependency and blocking PR gate in CI, updating `AgileSpec/project/definition-of-done.md` with the local verification command.
  - Add `.github/dependabot.yml` covering `uv` (Python), `github-actions`, and `docker` ecosystems with grouped weekly updates.
- **Primary learning resources:** OWASP Software Supply Chain / Third-Party Component Management Cheat Sheet, OSV & PyPA Advisory Database (`osv.dev`).

#### Story 4: Add Static Application Security Testing (SAST)

- **Status:** Todo
- **Priority:** High
- **Tracking:** GitHub Issue #36 (Milestone: Security Hardening)
- **Story:** As the memory owner, I want fast local and CI Python security linting plus deep taint analysis so that unsafe coding patterns (command injection, unsafe YAML, weak crypto, path flaws) are caught automatically on every pull request.
- **Key constraints to refine during Specification:**
  - Configure Ruff security (`flake8-bandit` / `S`) rules in `pyproject.toml` (with justified per-file test ignores such as `S101`), add it as a blocking PR gate, and update `AgileSpec/project/definition-of-done.md`.
  - Add a GitHub CodeQL workflow for Python (`security-extended` suite on PR, push to `main`, and weekly schedule) publishing to the GitHub Security tab.
  - Resolve or explicitly justify any baseline findings in `src/personal_memory/` and `scripts/`.
- **Primary learning resources:** OWASP ASVS (V1 & V5), OWASP Code Review Guide & Input Validation Cheat Sheet, Ruff `S` rules & CodeQL Python docs.

#### Story 5: Improve Docker & Container Supply-Chain Security

- **Status:** Todo
- **Priority:** High
- **Tracking:** GitHub Issue #37 (Milestone: Security Hardening)
- **Story:** As the memory owner, I want my container image, Dockerfile, Compose stack, and published GHCR artifacts hardened, scanned, and attested so that self-hosting runs with minimal privileges and verifiable supply-chain provenance.
- **Key constraints to refine during Specification:**
  - Pin `Dockerfile` base images (`uv`, `python:3.12-slim`) to immutable SHA256 digests.
  - Harden default `compose.yaml` for `personal-memory` (`cap_drop: [ALL]`, `security_opt: [no-new-privileges:true]`, `read_only: true` with `tmpfs: [/tmp]`) and verify writes/Git commits in `/workspace` in the container smoke test.
  - Move Watchtower out of default `compose.yaml` into an opt-in override (`compose.watchtower.yaml`), pinned to a version + SHA256 digest, and document the `/var/run/docker.sock` host-root tradeoff alongside verified manual updates (`gh attestation verify`) in `docs/self-hosting-docker.md`.
  - Add Trivy blocking PR gates (`trivy config` on `Dockerfile`/`compose.yaml` and `trivy image` on `linux/amd64` smoke image failing on `HIGH,CRITICAL`) with SARIF uploads to the Security tab.
  - Add GitHub Artifact Attestations (`actions/attest-build-provenance`) to `publish-image` in `.github/workflows/ci.yml` for verifiable SLSA Build Provenance on GHCR images.
- **Primary learning resources:** CIS Docker Benchmark (Sections 4 & 5), OWASP Docker Security Cheat Sheet, SLSA Build Provenance (`slsa.dev`), Aqua Trivy docs.

#### Story 6: OWASP & MCP Threat Model and Runtime Hardening

- **Status:** Todo
- **Priority:** High
- **Tracking:** GitHub Issue #38 (Milestone: Security Hardening)
- **Story:** As the memory owner, I want a concrete OWASP and MCP threat model paired with targeted runtime security hardening and regression tests so that authentication, authorization, filesystem isolation, Git execution, and AI-agent trust boundaries are verified in code.
- **Key constraints to refine during Specification:**
  - Author `docs/security-threat-model.md` mapping `personal-memory` trust boundaries against OWASP ASVS, OWASP API Security Top 10, and OWASP MCP / Agentic Top 10.
  - Audit and harden concrete runtime edges in `workspace/`, `mcp/`, `server.py`, and `git.py` (symlink/path traversal containment, YAML safe loading and bounds, Auth0 JWKS timeout/cache/error-leakage behavior, HTTP/MCP input bounds, Git option-injection boundaries, and indirect prompt-injection risk mitigations).
  - Add behavioral security regression tests covering the identified threat scenarios while preserving the acyclic module boundaries enforced by `tests/test_architecture.py`.
- **Primary learning resources:** OWASP Threat Modeling Cheat Sheet, OWASP Top 10 for MCP / Agentic & LLM Applications (`genai.owasp.org`), OWASP API Security Top 10 & OAuth 2.0 Security BCP (RFC 9700).

## Out of Scope

- Multi-user tenancy or shared team workspaces.
- Semantic/embedding search or opaque ranking.
- Automatic or silent memory capture from raw chat transcripts.
- Replacing Git and Markdown files as the Canonical Memory Repository.
