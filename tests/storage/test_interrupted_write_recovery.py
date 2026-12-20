"""Controlled interruption recovery tests between disk file writes and storage recording."""
from __future__ import annotations

import copy
import sqlite3
from pathlib import Path
from typing import Optional

import pytest

from backend.agent import Orchestrator
from backend.api.config import Settings
from backend.api.schemas.enums import RunStatus, TaskStatus
from backend.api.services.container import build_services
from backend.generator import normalize_spec
from backend.storage.models import IdempotencyInProgressError
from backend.storage.sqlite_storage import ExecutionRecord, SQLiteStorage, TaskRecord
from tests.generator.specs import CAFE_SPEC


class SimulatedProcessCrash(BaseException):
    """Simulates an abrupt process termination (e.g. SIGKILL/power loss) mid-step."""


class CrashOnSaveExecutionStorage(SQLiteStorage):
    """Storage wrapper that crashes on the Nth ``save_execution`` call after verifying disk state."""

    def __init__(
        self,
        db_path: Path | str,
        *,
        crash_on_call: int,
        expected_disk_file: Path,
    ) -> None:
        super().__init__(db_path)
        self._crash_on_call = crash_on_call
        self._expected_disk_file = expected_disk_file
        self._save_calls = 0
        self.crashed_after_disk_write = False

    def save_execution(
        self,
        task_id: int,
        command: str,
        status: str,
        stdout: str = "",
        stderr: str = "",
        retry_count: int = 0,
        duration_ms: int = 0,
        reason: Optional[str] = None,
        project_id: Optional[int] = None,
    ) -> ExecutionRecord:
        self._save_calls += 1
        if self._save_calls == self._crash_on_call:
            assert self._expected_disk_file.is_file(), (
                "Expected %s to be written to disk before save_execution crash"
                % self._expected_disk_file
            )
            self.crashed_after_disk_write = True
            raise SimulatedProcessCrash("Simulated crash between disk write and save_execution")
        return super().save_execution(
            task_id,
            command,
            status,
            stdout=stdout,
            stderr=stderr,
            retry_count=retry_count,
            duration_ms=duration_ms,
            reason=reason,
            project_id=project_id,
        )


class CrashBeforeTaskSucceededStorage(SQLiteStorage):
    """Storage wrapper that crashes after execution/metadata commit, before marking task succeeded."""

    def __init__(self, db_path: Path | str, *, expected_disk_file: Path) -> None:
        super().__init__(db_path)
        self._expected_disk_file = expected_disk_file
        self.crashed_before_task_succeeded = False

    def update_task_status(self, task_id: int, status: str) -> TaskRecord:
        if status == "succeeded":
            assert self._expected_disk_file.is_file()
            execs = self.list_executions(self.get_task(task_id).project_id, task_id=task_id)
            assert len(execs) == 1 and execs[0].status == "succeeded"
            self.crashed_before_task_succeeded = True
            raise SimulatedProcessCrash(
                "Simulated crash after save_execution, before task status='succeeded'"
            )
        return super().update_task_status(task_id, status)


def _cafe_interpreter(message: str = "") -> dict:
    return copy.deepcopy(CAFE_SPEC)


def _settings(tmp_path: Path, name: str) -> Settings:
    return Settings(
        workspace_root=tmp_path / "workspaces",
        database_path=tmp_path / name,
        rate_limit_per_minute=0,
    )


def test_crash_between_file_write_and_save_execution_on_first_task_recovers_consistently(
    tmp_path,
):
    """Crash right after WorkspaceExecutor writes index.html to disk and before
    SQLiteStorage.save_execution records the result.

    Asserts intended recovery behavior on restart:
    - No task remains stuck in 'running' or falsely 'succeeded' ('failed', 'skipped', 'skipped').
    - No task or stored WebsiteSpec is lost; all tasks still resolve the identical spec.
    - No fabricated execution record exists.
    - Re-running run_pending after restart performs zero duplicate work.
    - A fresh chat retry completes cleanly and reconciles file_metadata and workspace files.
    """
    settings = _settings(tmp_path, "crash_first.db")
    expected_spec = normalize_spec(_cafe_interpreter())

    # Pre-create project 1 so we know its deterministic workspace directory path before crashing.
    bootstrap = SQLiteStorage(settings.database_path)
    project = bootstrap.create_project("Mavi Café")
    project_dir = settings.workspace_root / ("project_%d" % project.id)
    del bootstrap

    crashing_storage = CrashOnSaveExecutionStorage(
        settings.database_path,
        crash_on_call=1,
        expected_disk_file=project_dir / "index.html",
    )
    services1 = build_services(
        settings,
        storage=crashing_storage,
        agent=Orchestrator(interpreter=_cafe_interpreter),
    )

    with pytest.raises(SimulatedProcessCrash):
        services1.chat.handle(project.id, "Build Mavi Café")

    assert crashing_storage.crashed_after_disk_write is True
    assert (project_dir / "index.html").is_file()
    assert not (project_dir / "script.js").exists()
    assert not (project_dir / "style.css").exists()

    # Inspect raw pre-restart DB state without triggering recovery yet.
    raw_view = SQLiteStorage(settings.database_path, recover_on_init=False)
    pre_tasks = raw_view.list_tasks(project.id)
    assert [t.status for t in pre_tasks] == ["running", "pending", "pending"]
    assert raw_view.list_executions(project.id) == []
    assert raw_view.list_file_metadata(project.id) == []
    assert [raw_view.get_task_spec(t.id) for t in pre_tasks] == [expected_spec] * 3
    del raw_view

    # Simulate process restart: opening SQLiteStorage runs startup recovery automatically.
    restarted_storage = SQLiteStorage(settings.database_path)
    restarted_services = build_services(
        settings,
        storage=restarted_storage,
        agent=Orchestrator(interpreter=_cafe_interpreter),
    )

    recovered_tasks = restarted_storage.list_tasks(project.id)
    assert [t.status for t in recovered_tasks] == ["failed", "skipped", "skipped"]
    assert restarted_services.tasks.state(project.id).status == RunStatus.FAILED
    assert restarted_storage.list_executions(project.id) == []
    assert restarted_storage.list_file_metadata(project.id) == []
    assert [f.path for f in restarted_services.workspace.list_files(project.id)[0]] == ["index.html"]
    assert [restarted_storage.get_task_spec(t.id) for t in recovered_tasks] == [expected_spec] * 3

    # Running pending work after restart must perform zero duplicate executions or writes.
    with restarted_services.chat._runner.exclusive(project.id):
        restarted_services.chat._runner.run_pending(project.id)
    assert [t.status for t in restarted_storage.list_tasks(project.id)] == [
        "failed",
        "skipped",
        "skipped",
    ]
    assert restarted_storage.list_executions(project.id) == []

    # A clean follow-up request recovers the workspace cleanly and verifies all 3 files.
    retried = restarted_services.chat.handle(project.id, "Retry Mavi Café")
    assert retried.status == RunStatus.COMPLETED
    assert restarted_storage.verify_workspace_files(project.id, project_dir) == {
        "verified": ["index.html", "script.js", "style.css"],
        "missing": [],
        "mismatched": [],
    }


def test_crash_between_file_write_and_save_execution_on_second_task_preserves_first_task(
    tmp_path,
):
    """Task 1 completes and persists normally; Task 2 writes script.js to disk and crashes
    before save_execution. On restart, Task 1 stays 'succeeded' with verified metadata,
    Task 2 recovers to 'failed', Task 3 recovers to 'skipped', and no duplicate work runs.
    """
    settings = _settings(tmp_path, "crash_second.db")
    expected_spec = normalize_spec(_cafe_interpreter())

    bootstrap = SQLiteStorage(settings.database_path)
    project = bootstrap.create_project("Mavi Café")
    project_dir = settings.workspace_root / ("project_%d" % project.id)
    del bootstrap

    crashing_storage = CrashOnSaveExecutionStorage(
        settings.database_path,
        crash_on_call=2,
        expected_disk_file=project_dir / "script.js",
    )
    services1 = build_services(
        settings,
        storage=crashing_storage,
        agent=Orchestrator(interpreter=_cafe_interpreter),
    )

    with pytest.raises(SimulatedProcessCrash):
        services1.chat.handle(project.id, "Build Mavi Café")

    assert crashing_storage.crashed_after_disk_write is True
    assert (project_dir / "index.html").is_file()
    assert (project_dir / "script.js").is_file()
    assert not (project_dir / "style.css").exists()

    restarted_storage = SQLiteStorage(settings.database_path)
    restarted_services = build_services(
        settings,
        storage=restarted_storage,
        agent=Orchestrator(interpreter=_cafe_interpreter),
    )

    recovered_tasks = restarted_storage.list_tasks(project.id)
    assert [t.status for t in recovered_tasks] == ["succeeded", "failed", "skipped"]
    assert restarted_services.tasks.state(project.id).status == RunStatus.FAILED

    # Only Task 1's execution and file_metadata were recorded; Task 1 remains verified.
    execs = restarted_storage.list_executions(project.id)
    assert len(execs) == 1
    assert execs[0].task_id == recovered_tasks[0].id
    assert execs[0].command == "write_file index.html"
    assert restarted_storage.verify_workspace_files(project.id, project_dir) == {
        "verified": ["index.html"],
        "missing": [],
        "mismatched": [],
    }
    assert [restarted_storage.get_task_spec(t.id) for t in recovered_tasks] == [expected_spec] * 3

    # Re-running run_pending after restart does not re-execute Task 1 or Task 2.
    with restarted_services.chat._runner.exclusive(project.id):
        restarted_services.chat._runner.run_pending(project.id)
    assert len(restarted_storage.list_executions(project.id)) == 1
    assert [t.status for t in restarted_storage.list_tasks(project.id)] == [
        "succeeded",
        "failed",
        "skipped",
    ]


def test_crash_after_save_execution_before_task_marked_succeeded_avoids_inconsistent_state(
    tmp_path,
):
    """Crash after save_execution and save_file_metadata commit, right before Task 1 is
    marked 'succeeded'. On restart, Task 1 recovers from 'running' to 'failed' (never
    stuck 'running' or falsely 'succeeded' mid-generation), Tasks 2-3 become 'skipped',
    and Execution #1 + file_metadata remain intact without duplicate re-execution.
    """
    settings = _settings(tmp_path, "crash_after_exec.db")

    bootstrap = SQLiteStorage(settings.database_path)
    project = bootstrap.create_project("Mavi Café")
    project_dir = settings.workspace_root / ("project_%d" % project.id)
    del bootstrap

    crashing_storage = CrashBeforeTaskSucceededStorage(
        settings.database_path,
        expected_disk_file=project_dir / "index.html",
    )
    services1 = build_services(
        settings,
        storage=crashing_storage,
        agent=Orchestrator(interpreter=_cafe_interpreter),
    )

    with pytest.raises(SimulatedProcessCrash):
        services1.chat.handle(project.id, "Build Mavi Café")

    assert crashing_storage.crashed_before_task_succeeded is True

    restarted_storage = SQLiteStorage(settings.database_path)
    restarted_services = build_services(
        settings,
        storage=restarted_storage,
        agent=Orchestrator(interpreter=_cafe_interpreter),
    )

    recovered_tasks = restarted_storage.list_tasks(project.id)
    assert [t.status for t in recovered_tasks] == ["failed", "skipped", "skipped"]
    assert restarted_services.tasks.state(project.id).status == RunStatus.FAILED

    execs = restarted_storage.list_executions(project.id)
    assert len(execs) == 1
    assert execs[0].status == "succeeded"
    assert execs[0].command == "write_file index.html"
    assert restarted_storage.verify_workspace_files(project.id, project_dir) == {
        "verified": ["index.html"],
        "missing": [],
        "mismatched": [],
    }

    with restarted_services.chat._runner.exclusive(project.id):
        restarted_services.chat._runner.run_pending(project.id)
    assert len(restarted_storage.list_executions(project.id)) == 1
    assert [t.status for t in restarted_storage.list_tasks(project.id)] == [
        "failed",
        "skipped",
        "skipped",
    ]


def test_crash_between_file_write_and_save_execution_clears_inflight_idempotency_key_for_retry(
    tmp_path,
):
    """An ungraceful crash between file write and save_execution while an Idempotency-Key
    is in flight (status_code IS NULL) cleans up the orphan key on restart so the client
    can retry instead of staying blocked with IdempotencyInProgressError.
    """
    settings = _settings(tmp_path, "crash_idemp.db")

    bootstrap = SQLiteStorage(settings.database_path)
    project = bootstrap.create_project("Mavi Café")
    project_dir = settings.workspace_root / ("project_%d" % project.id)
    del bootstrap

    crashing_storage = CrashOnSaveExecutionStorage(
        settings.database_path,
        crash_on_call=1,
        expected_disk_file=project_dir / "index.html",
    )
    assert crashing_storage.idempotency_begin("local", "chat", "key-crash", "fp1") is None

    services1 = build_services(
        settings,
        storage=crashing_storage,
        agent=Orchestrator(interpreter=_cafe_interpreter),
    )
    with pytest.raises(SimulatedProcessCrash):
        services1.chat.handle(project.id, "Build Mavi Café")

    raw_view = SQLiteStorage(settings.database_path, recover_on_init=False)
    with pytest.raises(IdempotencyInProgressError):
        raw_view.idempotency_begin("local", "chat", "key-crash", "fp1")
    del raw_view

    # Startup recovery clears the orphaned in-flight idempotency key and interrupted tasks.
    reopened = SQLiteStorage(settings.database_path)
    with sqlite3.connect(settings.database_path) as conn:
        assert conn.execute("SELECT count(*) FROM idempotency_keys").fetchone()[0] == 0
    assert reopened.idempotency_begin("local", "chat", "key-crash", "fp1") is None
    assert [t.status for t in reopened.list_tasks(project.id)] == [
        "failed",
        "skipped",
        "skipped",
    ]

    restarted_services = build_services(
        settings,
        storage=reopened,
        agent=Orchestrator(interpreter=_cafe_interpreter),
    )
    retried = restarted_services.chat.handle(project.id, "Build Mavi Café")
    assert retried.status == RunStatus.COMPLETED
    assert [t.status for t in retried.tasks] == [
        TaskStatus.FAILED,
        TaskStatus.SKIPPED,
        TaskStatus.SKIPPED,
        TaskStatus.SUCCEEDED,
        TaskStatus.SUCCEEDED,
        TaskStatus.SUCCEEDED,
    ]
    assert reopened.verify_workspace_files(project.id, project_dir) == {
        "verified": ["index.html", "script.js", "style.css"],
        "missing": [],
        "mismatched": [],
    }
