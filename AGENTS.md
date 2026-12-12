# Project Agent Instructions

This project works as my own memory in a private, Git-backed filesystem that
supported AI clients can search, read, and explicitly update through an
authenticated MCP server.

## Development Workflow (AgileSpec)

This repository follows the **AgileSpec** workflow (`mtov/AgileSpec`), with
GitHub Issues and Pull Requests tracking story execution:

1. **Project Specs (`AgileSpec/project/`)**: Maintain global project context in
   `backlog.md`, `definition-of-done.md`, `architecture.md`, and `domain.md`.
   Read these before designing or implementing any change.
2. **Specification (`AgileSpec/stories/story<N>/`)**: Select a user story from
   `AgileSpec/project/backlog.md` and author `acceptance.md` and `design.md`
   aligned with the Project Specs. Obtain owner approval before implementation.
3. **GitHub Issue & Branch**: Once a story spec is approved, create a GitHub
   Issue for its implementation (referencing `AgileSpec/stories/story<N>/`) and
   start a dedicated branch from `main` (`feat/<issue>-<slug>`,
   `fix/<issue>-<slug>`, or `chore/<issue>-<slug>`).
4. **Implementation & Verification**: Implement the story with behavioral tests
   covering `acceptance.md`, preserving the module boundaries in
   `AgileSpec/project/architecture.md` and domain vocabulary in
   `AgileSpec/project/domain.md`. Verify locally with `uv run --no-sync pytest`
   and `uv run --no-sync mypy` per `AgileSpec/project/definition-of-done.md`.
5. **Pull Request & Review**: Open a Pull Request against `main` with
   `Closes #<issue>`, mapping acceptance criteria to verification evidence.
   Stop after presenting the PR and wait for owner review/merge.
6. **Consolidation**: Fold any lasting architectural, domain, or public
   behavior changes from the story back into `AgileSpec/project/` (and
   `README.md` when applicable) and mark the story `Done` in
   `AgileSpec/project/backlog.md`.

Explain important decisions and tradeoffs briefly. Wait for owner instruction
before starting the next story. Releases are outside this workflow.

## Documentation Map

- Public behavior, installation, and local verification commands: `README.md`.
- Project backlog and story status: `AgileSpec/project/backlog.md`.
- Definition of Done: `AgileSpec/project/definition-of-done.md`.
- Architecture and module boundaries: `AgileSpec/project/architecture.md`.
- Domain vocabulary: `AgileSpec/project/domain.md`.
- User story specifications: `AgileSpec/stories/`.
- Architectural Decision Records: `docs/adr/`.
- Connecting ChatGPT and Codex (Auth0 tenant, tunnel, browser login): `docs/connect-memory-clients.md`.
- Self-hosting with Docker Compose, GHCR, and Watchtower: `docs/self-hosting-docker.md`.
- Optional Auth0 M2M smoke test with Postman: `docs/auth0-postman.md`.
