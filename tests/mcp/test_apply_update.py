from hashlib import sha256
import subprocess
from pathlib import Path

import pytest
from mcp.types import TextContent

from personal_memory.git import GitRecordingError, GitUpdateRecorder, UpdateOperation

from .support import (
    DIRECTION_MARKDOWN,
    authenticated_client,
    connected_client,
    create_test_server,
    write_memory_page,
)


class RecordingUpdateRecorder:
    def __init__(self) -> None:
        self.prepared_page_ids: list[str] = []
        self.prepared_operations: list[tuple[str, UpdateOperation]] = []
        self.recorded_updates: list[tuple[str, str | None]] = []
        self.recorded_operations: list[tuple[str, str | None, UpdateOperation]] = []

    def prepare(
        self,
        page_id: str,
        *,
        operation: UpdateOperation = "update",
    ) -> None:
        self.prepared_page_ids.append(page_id)
        self.prepared_operations.append((page_id, operation))

    def record(
        self,
        page_id: str,
        version_token: str | None,
        *,
        operation: UpdateOperation = "update",
    ) -> None:
        self.recorded_updates.append((page_id, version_token))
        self.recorded_operations.append((page_id, version_token, operation))


class FailOnceUpdateRecorder(RecordingUpdateRecorder):
    def __init__(self) -> None:
        super().__init__()
        self._should_fail = True

    def record(
        self,
        page_id: str,
        version_token: str | None,
        *,
        operation: UpdateOperation = "update",
    ) -> None:
        if self._should_fail:
            self._should_fail = False
            raise GitRecordingError("Synthetic Git failure.")
        super().record(page_id, version_token, operation=operation)


def initialize_repository(workspace_root: Path) -> None:
    subprocess.run(
        ["git", "init", "--quiet"],
        cwd=workspace_root,
        check=True,
    )
    subprocess.run(
        ["git", "config", "user.name", "Personal Memory test"],
        cwd=workspace_root,
        check=True,
    )
    subprocess.run(
        ["git", "config", "user.email", "test@example.com"],
        cwd=workspace_root,
        check=True,
    )
    subprocess.run(
        ["git", "add", "memory/direction.md"],
        cwd=workspace_root,
        check=True,
    )
    subprocess.run(
        ["git", "commit", "--quiet", "-m", "memory: baseline"],
        cwd=workspace_root,
        check=True,
    )


@pytest.mark.anyio
async def test_authenticated_application_approves_applies_and_records_one_commit(
    tmp_path: Path,
) -> None:
    write_memory_page(tmp_path)
    initialize_repository(tmp_path)
    replacement = DIRECTION_MARKDOWN.replace("small", "focused")
    (tmp_path / "operator-notes.md").write_text("Keep this staged.\n", encoding="utf-8")
    subprocess.run(
        ["git", "add", "operator-notes.md"],
        cwd=tmp_path,
        check=True,
    )
    server = create_test_server(tmp_path)

    async with authenticated_client(server) as client:
        proposal = await client.call_tool(
            "propose_update",
            {"page_id": "direction.md", "markdown": replacement},
        )
        assert proposal.structured_content is not None

        result = await client.call_tool(
            "apply_update",
            {"proposal_id": proposal.structured_content["proposal_id"]},
        )

    assert not result.is_error
    assert result.structured_content is not None
    assert result.structured_content["page_id"] == "direction.md"
    assert result.structured_content["previous_version_token"]
    assert result.structured_content["version_token"]
    assert (tmp_path / "memory" / "direction.md").read_text(encoding="utf-8") == replacement

    changed_files = subprocess.run(
        ["git", "diff-tree", "--no-commit-id", "--name-only", "-r", "HEAD"],
        cwd=tmp_path,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.splitlines()
    assert changed_files == ["memory/direction.md"]
    subject = subprocess.run(
        ["git", "log", "-1", "--format=%s"],
        cwd=tmp_path,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()
    assert subject == "memory: update direction.md"
    staged_files = subprocess.run(
        ["git", "diff", "--cached", "--name-only"],
        cwd=tmp_path,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.splitlines()
    assert staged_files == ["operator-notes.md"]



@pytest.mark.anyio
async def test_application_uses_the_injected_recording_adapter(
    tmp_path: Path,
) -> None:
    write_memory_page(tmp_path)
    recorder = RecordingUpdateRecorder()
    replacement = DIRECTION_MARKDOWN.replace("small", "focused")
    server = create_test_server(tmp_path, update_recorder=recorder)

    async with authenticated_client(server) as client:
        proposal = await client.call_tool(
            "propose_update",
            {"page_id": "direction.md", "markdown": replacement},
        )
        assert proposal.structured_content is not None
        result = await client.call_tool(
            "apply_update",
            {"proposal_id": proposal.structured_content["proposal_id"]},
        )

    assert not result.is_error
    assert result.structured_content is not None
    assert recorder.prepared_page_ids == ["direction.md"]
    assert recorder.recorded_updates == [
        ("direction.md", result.structured_content["version_token"])
    ]
    assert (tmp_path / "memory" / "direction.md").read_text(encoding="utf-8") == replacement


@pytest.mark.anyio
async def test_application_rolls_back_and_keeps_the_proposal_for_a_recording_retry(
    tmp_path: Path,
) -> None:
    write_memory_page(tmp_path)
    recorder = FailOnceUpdateRecorder()
    replacement = DIRECTION_MARKDOWN.replace("small", "focused")
    server = create_test_server(tmp_path, update_recorder=recorder)
    target = tmp_path / "memory" / "direction.md"

    async with authenticated_client(server) as client:
        proposal = await client.call_tool(
            "propose_update",
            {"page_id": "direction.md", "markdown": replacement},
        )
        assert proposal.structured_content is not None
        proposal_id = proposal.structured_content["proposal_id"]
        failed = await client.call_tool("apply_update", {"proposal_id": proposal_id})
        retried = await client.call_tool("apply_update", {"proposal_id": proposal_id})

    assert failed.is_error
    assert failed.structured_content is None
    assert len(failed.content) == 1
    assert isinstance(failed.content[0], TextContent)
    assert "Current Memory was restored" in failed.content[0].text
    assert not retried.is_error
    assert target.read_text(encoding="utf-8") == replacement
    assert recorder.prepared_page_ids == ["direction.md", "direction.md"]
    assert len(recorder.recorded_updates) == 1


@pytest.mark.anyio
async def test_application_refuses_an_already_applied_proposal_without_a_second_commit(
    tmp_path: Path,
) -> None:
    write_memory_page(tmp_path)
    initialize_repository(tmp_path)
    server = create_test_server(tmp_path)

    async with authenticated_client(server) as client:
        proposal = await client.call_tool(
            "propose_update",
            {
                "page_id": "direction.md",
                "markdown": DIRECTION_MARKDOWN.replace("small", "focused"),
            },
        )
        assert proposal.structured_content is not None
        proposal_id = proposal.structured_content["proposal_id"]
        first = await client.call_tool("apply_update", {"proposal_id": proposal_id})
        second = await client.call_tool("apply_update", {"proposal_id": proposal_id})

    assert not first.is_error
    assert second.is_error
    assert second.structured_content is None
    assert len(second.content) == 1
    assert isinstance(second.content[0], TextContent)
    assert second.content[0].text.endswith("Proposed Update is unavailable.")
    count = subprocess.run(
        ["git", "rev-list", "--count", "HEAD"],
        cwd=tmp_path,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()
    assert count == "2"


@pytest.mark.anyio
async def test_application_refuses_a_proposal_owned_by_another_principal(
    tmp_path: Path,
) -> None:
    write_memory_page(tmp_path)
    initialize_repository(tmp_path)
    target = tmp_path / "memory" / "direction.md"
    server = create_test_server(tmp_path)
    app = server.streamable_http_app()

    async with server.session_manager.run():
        async with connected_client(app, "valid-test-token") as owner:
            proposal = await owner.call_tool(
                "propose_update",
                {
                    "page_id": "direction.md",
                    "markdown": DIRECTION_MARKDOWN.replace("small", "focused"),
                },
            )
        assert proposal.structured_content is not None
        async with connected_client(app, "other-user-test-token") as other_principal:
            result = await other_principal.call_tool(
                "apply_update",
                {"proposal_id": proposal.structured_content["proposal_id"]},
            )

    assert result.is_error
    assert result.structured_content is None
    assert len(result.content) == 1
    assert isinstance(result.content[0], TextContent)
    assert result.content[0].text.endswith("Proposed Update is unavailable.")
    assert target.read_text(encoding="utf-8") == DIRECTION_MARKDOWN
    count = subprocess.run(
        ["git", "rev-list", "--count", "HEAD"],
        cwd=tmp_path,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()
    assert count == "1"


@pytest.mark.anyio
async def test_application_refuses_a_dirty_proposal_target_before_writing(
    tmp_path: Path,
) -> None:
    write_memory_page(tmp_path)
    initialize_repository(tmp_path)
    replacement = DIRECTION_MARKDOWN.replace("small", "focused")
    server = create_test_server(tmp_path)

    async with authenticated_client(server) as client:
        proposal = await client.call_tool(
            "propose_update",
            {"page_id": "direction.md", "markdown": replacement},
        )
        assert proposal.structured_content is not None
        target = tmp_path / "memory" / "direction.md"
        target.write_text(
            DIRECTION_MARKDOWN.replace("small", "locally changed"), encoding="utf-8"
        )
        result = await client.call_tool(
            "apply_update",
            {"proposal_id": proposal.structured_content["proposal_id"]},
        )

    assert result.is_error
    assert result.structured_content is None
    assert target.read_text(encoding="utf-8") == DIRECTION_MARKDOWN.replace(
        "small", "locally changed"
    )


def test_git_recorder_creates_a_single_target_only_commit_and_preserves_staged_changes(
    tmp_path: Path,
) -> None:
    write_memory_page(tmp_path)
    initialize_repository(tmp_path)
    (tmp_path / "operator-notes.md").write_text("Keep this staged.\n", encoding="utf-8")
    subprocess.run(["git", "add", "operator-notes.md"], cwd=tmp_path, check=True)
    recorder = GitUpdateRecorder(tmp_path)

    recorder.prepare("new-topic.md", operation="create")
    new_target = tmp_path / "memory" / "new-topic.md"
    new_target.write_bytes(DIRECTION_MARKDOWN.encode("utf-8"))
    version_token = sha256(DIRECTION_MARKDOWN.encode("utf-8")).hexdigest()
    recorder.record("new-topic.md", version_token, operation="create")

    changed_files = subprocess.run(
        ["git", "diff-tree", "--no-commit-id", "--name-only", "-r", "HEAD"],
        cwd=tmp_path,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.splitlines()
    assert changed_files == ["memory/new-topic.md"]
    subject = subprocess.run(
        ["git", "log", "-1", "--format=%s"],
        cwd=tmp_path,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()
    assert subject == "memory: create new-topic.md"
    staged_files = subprocess.run(
        ["git", "diff", "--cached", "--name-only"],
        cwd=tmp_path,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.splitlines()
    assert staged_files == ["operator-notes.md"]



def test_git_recorder_refuses_tracked_staged_existing_or_ignored_create_targets(
    tmp_path: Path,
) -> None:
    write_memory_page(tmp_path)
    initialize_repository(tmp_path)
    recorder = GitUpdateRecorder(tmp_path)

    # Already tracked and on disk
    with pytest.raises(GitRecordingError):
        recorder.prepare("direction.md", operation="create")

    # Tracked in index even if missing from working tree
    (tmp_path / "memory" / "direction.md").unlink()
    with pytest.raises(GitRecordingError):
        recorder.prepare("direction.md", operation="create")
    subprocess.run(
        ["git", "checkout", "--", "memory/direction.md"],
        cwd=tmp_path,
        check=True,
    )

    # Untracked but already present on disk
    untracked = tmp_path / "memory" / "on-disk.md"
    untracked.write_text(DIRECTION_MARKDOWN, encoding="utf-8")
    with pytest.raises(GitRecordingError):
        recorder.prepare("on-disk.md", operation="create")
    untracked.unlink()

    # Staged in index
    staged = tmp_path / "memory" / "staged.md"
    staged.write_text(DIRECTION_MARKDOWN, encoding="utf-8")
    subprocess.run(["git", "add", "memory/staged.md"], cwd=tmp_path, check=True)
    staged.unlink()
    with pytest.raises(GitRecordingError):
        recorder.prepare("staged.md", operation="create")
    subprocess.run(
        ["git", "rm", "--cached", "--quiet", "memory/staged.md"],
        cwd=tmp_path,
        check=True,
    )

    # Ignored by .gitignore
    (tmp_path / ".gitignore").write_text("memory/ignored.md\n", encoding="utf-8")
    with pytest.raises(GitRecordingError):
        recorder.prepare("ignored.md", operation="create")


def test_git_recorder_unstages_created_target_when_commit_fails(
    tmp_path: Path,
) -> None:
    write_memory_page(tmp_path)
    initialize_repository(tmp_path)
    recorder = GitUpdateRecorder(tmp_path)
    recorder.prepare("new-topic.md", operation="create")
    new_target = tmp_path / "memory" / "new-topic.md"
    new_target.write_bytes(DIRECTION_MARKDOWN.encode("utf-8"))
    version_token = sha256(DIRECTION_MARKDOWN.encode("utf-8")).hexdigest()

    hook = tmp_path / ".git" / "hooks" / "pre-commit"
    hook.write_text("#!/bin/sh\nexit 1\n", encoding="utf-8", newline="\n")
    hook.chmod(0o755)

    with pytest.raises(
        GitRecordingError,
        match="Approved update could not be recorded in Git",
    ):
        recorder.record("new-topic.md", version_token, operation="create")

    staged_files = subprocess.run(
        ["git", "diff", "--cached", "--name-only"],
        cwd=tmp_path,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.splitlines()
    assert staged_files == []


@pytest.mark.anyio
async def test_authenticated_application_creates_and_records_one_new_page_commit(
    tmp_path: Path,
) -> None:
    write_memory_page(tmp_path)
    initialize_repository(tmp_path)
    new_markdown = DIRECTION_MARKDOWN.replace(
        "Project direction", "New project direction"
    )
    (tmp_path / "operator-notes.md").write_text("Keep this staged.\n", encoding="utf-8")
    subprocess.run(
        ["git", "add", "operator-notes.md"],
        cwd=tmp_path,
        check=True,
    )
    server = create_test_server(tmp_path)

    async with authenticated_client(server) as client:
        proposal = await client.call_tool(
            "propose_create",
            {"page_id": "new-topic.md", "markdown": new_markdown},
        )
        assert proposal.structured_content is not None
        assert proposal.structured_content["version_token"] is None

        result = await client.call_tool(
            "apply_update",
            {"proposal_id": proposal.structured_content["proposal_id"]},
        )

    assert not result.is_error
    assert result.structured_content is not None
    assert result.structured_content["page_id"] == "new-topic.md"
    assert result.structured_content["previous_version_token"] is None
    assert result.structured_content["version_token"] == sha256(
        new_markdown.encode("utf-8")
    ).hexdigest()
    assert (tmp_path / "memory" / "new-topic.md").read_text(
        encoding="utf-8"
    ) == new_markdown

    changed_files = subprocess.run(
        ["git", "diff-tree", "--no-commit-id", "--name-only", "-r", "HEAD"],
        cwd=tmp_path,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.splitlines()
    assert changed_files == ["memory/new-topic.md"]
    subject = subprocess.run(
        ["git", "log", "-1", "--format=%s"],
        cwd=tmp_path,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()
    assert subject == "memory: create new-topic.md"
    staged_files = subprocess.run(
        ["git", "diff", "--cached", "--name-only"],
        cwd=tmp_path,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.splitlines()
    assert staged_files == ["operator-notes.md"]



@pytest.mark.anyio
async def test_authenticated_application_deletes_and_records_one_target_only_commit(
    tmp_path: Path,
) -> None:
    write_memory_page(tmp_path)
    nested_dir = tmp_path / "memory" / "projects"
    nested_dir.mkdir()
    nested_markdown = DIRECTION_MARKDOWN.replace(
        "Project direction", "Obsolete legacy project"
    )
    nested_path = nested_dir / "legacy.md"
    nested_path.write_text(nested_markdown, encoding="utf-8")
    referencing_markdown = DIRECTION_MARKDOWN.replace(
        "related_pages: []", "related_pages:\n  - projects/legacy.md"
    )
    (tmp_path / "memory" / "direction.md").write_text(
        referencing_markdown, encoding="utf-8"
    )
    initialize_repository(tmp_path)
    subprocess.run(
        ["git", "add", "memory/projects/legacy.md"],
        cwd=tmp_path,
        check=True,
    )
    subprocess.run(
        ["git", "commit", "--quiet", "-m", "memory: add legacy"],
        cwd=tmp_path,
        check=True,
    )
    (tmp_path / "operator-notes.md").write_text("Keep this staged.\n", encoding="utf-8")
    subprocess.run(["git", "add", "operator-notes.md"], cwd=tmp_path, check=True)
    server = create_test_server(tmp_path)

    async with authenticated_client(server) as client:
        proposal = await client.call_tool(
            "propose_delete",
            {"page_id": "projects/legacy.md"},
        )
        assert proposal.structured_content is not None

        result = await client.call_tool(
            "apply_update",
            {"proposal_id": proposal.structured_content["proposal_id"]},
        )
        search_obsolete = await client.call_tool(
            "search_memory", {"query": "Obsolete"}
        )
        search_referencing = await client.call_tool(
            "search_memory", {"query": "direction"}
        )

    assert not result.is_error
    assert result.structured_content == {
        "page_id": "projects/legacy.md",
        "previous_version_token": sha256(nested_markdown.encode("utf-8")).hexdigest(),
        "version_token": None,
    }
    assert not nested_path.exists()
    assert nested_dir.is_dir()
    assert (tmp_path / "memory" / "direction.md").read_text(
        encoding="utf-8"
    ) == referencing_markdown
    assert not search_obsolete.is_error
    assert search_obsolete.structured_content is not None
    assert search_obsolete.structured_content["results"] == []
    assert not search_referencing.is_error
    assert search_referencing.structured_content is not None
    assert [
        entry["page_id"] for entry in search_referencing.structured_content["results"]
    ] == ["direction.md"]

    changed_files = subprocess.run(
        ["git", "diff-tree", "--no-commit-id", "--name-status", "-r", "HEAD"],
        cwd=tmp_path,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.splitlines()
    assert changed_files == ["D\tmemory/projects/legacy.md"]
    subject = subprocess.run(
        ["git", "log", "-1", "--format=%s"],
        cwd=tmp_path,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()
    assert subject == "memory: delete projects/legacy.md"
    prior_content = subprocess.run(
        ["git", "show", "HEAD~1:memory/projects/legacy.md"],
        cwd=tmp_path,
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    assert prior_content == nested_markdown
    staged_files = subprocess.run(
        ["git", "diff", "--cached", "--name-only"],
        cwd=tmp_path,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.splitlines()
    assert staged_files == ["operator-notes.md"]


@pytest.mark.anyio
async def test_authenticated_deletion_rolls_back_and_retries_after_recording_failure(
    tmp_path: Path,
) -> None:
    write_memory_page(tmp_path)
    recorder = FailOnceUpdateRecorder()
    server = create_test_server(tmp_path, update_recorder=recorder)
    target = tmp_path / "memory" / "direction.md"

    async with authenticated_client(server) as client:
        proposal = await client.call_tool("propose_delete", {"page_id": "direction.md"})
        assert proposal.structured_content is not None
        proposal_id = proposal.structured_content["proposal_id"]

        failed = await client.call_tool("apply_update", {"proposal_id": proposal_id})
        assert target.read_text(encoding="utf-8") == DIRECTION_MARKDOWN

        retried = await client.call_tool("apply_update", {"proposal_id": proposal_id})

    assert failed.is_error
    assert failed.structured_content is None
    assert len(failed.content) == 1
    assert isinstance(failed.content[0], TextContent)
    assert "Current Memory was restored" in failed.content[0].text
    assert not retried.is_error
    assert retried.structured_content is not None
    assert retried.structured_content["version_token"] is None
    assert not target.exists()
    assert recorder.prepared_operations == [
        ("direction.md", "delete"),
        ("direction.md", "delete"),
    ]
    assert recorder.recorded_operations == [("direction.md", None, "delete")]


@pytest.mark.anyio
async def test_authenticated_deletion_refuses_replay_and_other_principal(
    tmp_path: Path,
) -> None:
    write_memory_page(tmp_path)
    initialize_repository(tmp_path)
    target = tmp_path / "memory" / "direction.md"
    server = create_test_server(tmp_path)
    app = server.streamable_http_app()

    async with server.session_manager.run():
        async with connected_client(app, "valid-test-token") as owner:
            proposal = await owner.call_tool(
                "propose_delete", {"page_id": "direction.md"}
            )
        assert proposal.structured_content is not None
        proposal_id = proposal.structured_content["proposal_id"]

        async with connected_client(app, "other-user-test-token") as other_principal:
            cross_principal = await other_principal.call_tool(
                "apply_update", {"proposal_id": proposal_id}
            )
        assert target.read_text(encoding="utf-8") == DIRECTION_MARKDOWN

        async with connected_client(app, "valid-test-token") as owner:
            applied = await owner.call_tool(
                "apply_update", {"proposal_id": proposal_id}
            )
            replayed = await owner.call_tool(
                "apply_update", {"proposal_id": proposal_id}
            )

    assert cross_principal.is_error
    assert isinstance(cross_principal.content[0], TextContent)
    assert cross_principal.content[0].text.endswith("Proposed Update is unavailable.")
    assert not applied.is_error
    assert not target.exists()
    assert replayed.is_error
    assert isinstance(replayed.content[0], TextContent)
    assert replayed.content[0].text.endswith("Proposed Update is unavailable.")
    count = subprocess.run(
        ["git", "rev-list", "--count", "HEAD"],
        cwd=tmp_path,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()
    assert count == "2"


@pytest.mark.anyio
async def test_authenticated_deletion_refuses_stale_or_dirty_target_without_removing(
    tmp_path: Path,
) -> None:
    write_memory_page(tmp_path)
    initialize_repository(tmp_path)
    target = tmp_path / "memory" / "direction.md"
    server = create_test_server(tmp_path)

    async with authenticated_client(server) as client:
        proposal = await client.call_tool("propose_delete", {"page_id": "direction.md"})
        assert proposal.structured_content is not None
        changed = DIRECTION_MARKDOWN.replace("small", "modified")
        target.write_text(changed, encoding="utf-8")

        result = await client.call_tool(
            "apply_update",
            {"proposal_id": proposal.structured_content["proposal_id"]},
        )

    assert result.is_error
    assert result.structured_content is None
    assert target.read_text(encoding="utf-8") == changed


def test_git_recorder_refuses_dirty_untracked_and_present_delete_targets(
    tmp_path: Path,
) -> None:
    write_memory_page(tmp_path)
    initialize_repository(tmp_path)
    recorder = GitUpdateRecorder(tmp_path)

    # Untracked target
    untracked = tmp_path / "memory" / "untracked.md"
    untracked.write_text(DIRECTION_MARKDOWN, encoding="utf-8")
    with pytest.raises(GitRecordingError):
        recorder.prepare("untracked.md", operation="delete")
    untracked.unlink()

    # Dirty working tree target
    target = tmp_path / "memory" / "direction.md"
    target.write_text(DIRECTION_MARKDOWN.replace("small", "dirty"), encoding="utf-8")
    with pytest.raises(GitRecordingError, match="uncommitted changes"):
        recorder.prepare("direction.md", operation="delete")
    subprocess.run(
        ["git", "checkout", "--", "memory/direction.md"],
        cwd=tmp_path,
        check=True,
    )

    # Still exists on disk when record(operation="delete") is called
    with pytest.raises(GitRecordingError, match="still exists"):
        recorder.record("direction.md", None, operation="delete")

    # Rejects non-None version_token for delete
    target.unlink()
    with pytest.raises(GitRecordingError, match="post-delete version"):
        recorder.record("direction.md", "unexpected-hash", operation="delete")


def test_git_recorder_leaves_index_clean_when_delete_commit_hook_fails(
    tmp_path: Path,
) -> None:
    write_memory_page(tmp_path)
    initialize_repository(tmp_path)
    (tmp_path / "operator-notes.md").write_text("Keep this staged.\n", encoding="utf-8")
    subprocess.run(["git", "add", "operator-notes.md"], cwd=tmp_path, check=True)
    recorder = GitUpdateRecorder(tmp_path)
    recorder.prepare("direction.md", operation="delete")
    (tmp_path / "memory" / "direction.md").unlink()

    hook = tmp_path / ".git" / "hooks" / "pre-commit"
    hook.write_text("#!/bin/sh\nexit 1\n", encoding="utf-8", newline="\n")
    hook.chmod(0o755)

    with pytest.raises(
        GitRecordingError,
        match="Approved update could not be recorded in Git",
    ):
        recorder.record("direction.md", None, operation="delete")

    staged_files = subprocess.run(
        ["git", "diff", "--cached", "--name-only"],
        cwd=tmp_path,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.splitlines()
    assert staged_files == ["operator-notes.md"]
