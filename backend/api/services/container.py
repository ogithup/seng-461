"""Wires the services together.

`build_services()` with no arguments gives Bejan's `Orchestrator` with Rana's `WebsiteGenerator`,
SQLite storage at `Settings.database_path` (env DATABASE_PATH) and the bounded
`WorkspaceExecutor` (file writes only; no shell). To integrate a real
module, pass it in:

    build_services(storage=Storage(...), agent=Orchestrator(...), executor=Executor(...))

Each argument must satisfy the matching port in `ports.py`.
"""
from dataclasses import dataclass
from datetime import datetime
from typing import Callable, Optional

from backend.agent import Orchestrator
from backend.api.config import Settings
from backend.api.services.actions import ActionService
from backend.api.services.approvals import ApprovalGate
from backend.api.services.chat import ChatService
from backend.api.services.guards import IdempotencyStore, RateLimiter
from backend.api.services.executor import WorkspaceExecutor
from backend.api.services.ports import AgentPort, ExecutorPort, StoragePort
from backend.api.services.projects import ProjectService
from backend.api.services.runner import TaskRunner
from backend.api.services.tasks import TaskService
from backend.api.services.workspace import WorkspaceService
from backend.generator import WebsiteGenerator
from backend.integration import load_object
from backend.storage.sqlite_storage import SQLiteStorage


def _default_agent(settings: Settings) -> AgentPort:
    if settings.agent_impl:
        return load_object(settings.agent_impl)()
    generator = (load_object(settings.generator_impl) if settings.generator_impl else WebsiteGenerator)()
    return Orchestrator(generator, interpreter=_interpreter(settings))


def _interpreter(settings: Settings):
    """None keeps the orchestrator's offline interpreter."""
    if not settings.llm_provider:
        return None
    if settings.llm_provider == "claude":
        from backend.agent.claude_provider import build_claude_interpreter

        # Leave the planning budget (provider_timeout_seconds) room to finish a retry.
        return build_claude_interpreter(timeout_seconds=max(10, settings.provider_timeout_seconds - 5))
    if settings.llm_provider != "gemini":
        raise ValueError("LLM_PROVIDER must be empty, 'gemini' or 'claude', got %r" % settings.llm_provider)
    from backend.agent.gemini_provider import build_gemini_interpreter

    # Gemini rejects network deadlines under 10 seconds.
    return build_gemini_interpreter(
        timeout_ms=max(10, settings.provider_timeout_seconds) * 1000
    )


@dataclass
class Services:
    settings: Settings
    workspace: WorkspaceService
    projects: ProjectService
    tasks: TaskService
    chat: ChatService
    actions: ActionService
    idempotency: IdempotencyStore
    limiter: RateLimiter


def build_services(
    settings: Optional[Settings] = None,
    storage: Optional[StoragePort] = None,
    agent: Optional[AgentPort] = None,
    executor: Optional[ExecutorPort] = None,
    clock: Optional[Callable[[], datetime]] = None,
) -> Services:
    settings = settings or Settings.from_env()
    storage = storage or SQLiteStorage(settings.database_path)
    agent = agent or _default_agent(settings)

    workspace = WorkspaceService(
        settings.workspace_root, settings.max_file_bytes, settings.max_listed_files
    )
    executor = executor or WorkspaceExecutor(
        workspace, settings.max_file_bytes, settings.max_listed_files
    )
    projects = ProjectService(storage, workspace)
    gate = ApprovalGate(storage, settings, clock)
    runner = TaskRunner(storage, agent, executor, workspace, gate, settings)
    tasks = TaskService(storage, projects, gate, settings)
    return Services(
        settings=settings,
        workspace=workspace,
        projects=projects,
        tasks=tasks,
        chat=ChatService(storage, agent, projects, gate, runner, tasks, settings),
        actions=ActionService(storage, gate, runner, tasks),
        idempotency=IdempotencyStore(storage=storage),
        limiter=RateLimiter(settings.rate_limit_per_minute),
    )
