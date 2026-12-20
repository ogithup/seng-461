"""Load test for the AI Website Agent API (backend/main.py).

Two kinds of simulated users:

* ``ReaderUser`` - the frontend polling a project: tasks, logs, files, preview.
* ``BuilderUser`` - someone creating a project and sending chat requests.

Run against a local server (see loadtest/README.md):

    locust -f loadtest/locustfile.py --host http://127.0.0.1:8000

The submission rate limiter (API_RATE_LIMIT_PER_MINUTE, default 30/min shared by
every caller in v1) is reported as a failure named "rate_limited". Start the server
with API_RATE_LIMIT_PER_MINUTE=0 to measure raw throughput instead.
"""
import random
import uuid

from locust import HttpUser, between, events, task

# Project ids created during the run, shared so readers have something to poll.
_PROJECT_IDS = []


def _remember(project_id):
    if project_id not in _PROJECT_IDS:
        _PROJECT_IDS.append(project_id)


@events.test_start.add_listener
def _seed_projects(environment, **_kwargs):
    _PROJECT_IDS.clear()


def _check(response, *expected):
    """Mark the response failed unless its status is expected; name the error code."""
    if response.status_code in expected:
        response.success()
        return True
    try:
        code = response.json().get("error", {}).get("code") or response.status_code
    except ValueError:
        code = response.status_code
    response.failure("%s (HTTP %s)" % (code, response.status_code))
    return False


class _ApiUser(HttpUser):
    abstract = True

    def create_project(self):
        name = "load-%s" % uuid.uuid4().hex[:8]
        with self.client.post(
            "/api/projects", json={"name": name}, name="POST /api/projects", catch_response=True
        ) as response:
            if _check(response, 201):
                project_id = response.json()["id"]
                _remember(project_id)
                return project_id
        return None

    def pick_project(self):
        if not _PROJECT_IDS:
            with self.client.get("/api/projects", name="GET /api/projects", catch_response=True) as r:
                if _check(r, 200):
                    for project in r.json():
                        _remember(project["id"])
        return random.choice(_PROJECT_IDS) if _PROJECT_IDS else None


class ReaderUser(_ApiUser):
    """Polls like the frontend does while a project is open."""

    weight = 4
    wait_time = between(0.5, 2)

    def on_start(self):
        self.project_id = self.pick_project() or self.create_project()

    def _get(self, path, name, **params):
        if self.project_id is None:
            self.project_id = self.pick_project()
            if self.project_id is None:
                return None
        params.setdefault("project_id", self.project_id)
        with self.client.get(path, params=params, name=name, catch_response=True) as r:
            _check(r, 200)
            return r

    @task(1)
    def health(self):
        with self.client.get("/api/health", name="GET /api/health", catch_response=True) as r:
            _check(r, 200)

    @task(2)
    def list_projects(self):
        with self.client.get("/api/projects", name="GET /api/projects", catch_response=True) as r:
            _check(r, 200)

    @task(2)
    def get_project(self):
        if self.project_id is None:
            return
        with self.client.get(
            "/api/projects/%d" % self.project_id, name="GET /api/projects/{id}", catch_response=True
        ) as r:
            _check(r, 200)

    @task(5)
    def task_state(self):  # not `tasks`: that name is Locust's task list
        self._get("/api/tasks", "GET /api/tasks")

    @task(5)
    def logs(self):
        self._get("/api/logs", "GET /api/logs", limit=100)

    @task(2)
    def files(self):
        self._get("/api/files", "GET /api/files")

    @task(1)
    def preview(self):
        r = self._get("/api/preview", "GET /api/preview")
        if r is not None and r.ok and r.json().get("url"):
            with self.client.get(
                r.json()["url"], name="GET /api/preview/{id}/", catch_response=True
            ) as page:
                _check(page, 200)


class BuilderUser(_ApiUser):
    """Creates a project and asks the agent to build it."""

    weight = 1
    wait_time = between(2, 5)

    def on_start(self):
        self.project_id = self.create_project()

    @task(4)
    def chat(self):
        if self.project_id is None:
            self.project_id = self.create_project()
            return
        body = {"project_id": self.project_id, "message": "Build a simple landing page"}
        with self.client.post(
            "/api/chat",
            json=body,
            headers={"Idempotency-Key": uuid.uuid4().hex},
            name="POST /api/chat",
            catch_response=True,
        ) as r:
            if r.status_code == 409:
                # A command is waiting for approval; clear it the way a human would.
                r.success()
                self.reject_pending()
            else:
                _check(r, 200)

    @task(1)
    def new_project(self):
        project_id = self.create_project()
        if project_id is not None:
            self.project_id = project_id

    def reject_pending(self):
        with self.client.get(
            "/api/tasks", params={"project_id": self.project_id}, name="GET /api/tasks",
            catch_response=True,
        ) as r:
            if not _check(r, 200):
                return
            pending = r.json().get("pending_action")
        if pending:
            with self.client.post(
                "/api/actions/%d/reject" % pending["id"],
                name="POST /api/actions/{id}/reject",
                catch_response=True,
            ) as r:
                _check(r, 200)
