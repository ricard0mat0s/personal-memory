# User Story Specifications

Each user story selected from `AgileSpec/project/backlog.md` gets its own folder
under `AgileSpec/stories/story<N>/` containing:

- `acceptance.md` — functional requirements, normal flows, edge cases, and verifiable acceptance criteria.
- `design.md` — technical design, API/tool contracts, and testing plan aligned with `AgileSpec/project/architecture.md` and `AgileSpec/project/domain.md`.

Once the owner approves a story's specification, create a GitHub Issue for its
implementation, implement it on a dedicated branch, open a Pull Request closing
that issue, and consolidate any lasting project-level changes back into
`AgileSpec/project/`.
