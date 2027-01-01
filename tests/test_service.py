"""Service tests with a fake model: no API key, no cost. Names refer to the behavior sheet."""

import threading
import time
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from service.app import MAX_UNFINISHED, create_app
from service.store import TaskStore
from tests.test_agent import reply, text


class FakeModel:
    """Answers every task, but only once the gate is open."""

    def __init__(self, error=None):
        self.gate = threading.Event()
        self.error = error
        self.seen = []
        self.messages = SimpleNamespace(create=self.create)

    def create(self, **request):
        task = request["messages"][0]["content"]
        self.seen.append(task)
        assert self.gate.wait(5)
        if self.error:
            raise self.error
        return reply("end_turn", text(f"done: {task}"))


@pytest.fixture
def db(tmp_path):
    return str(tmp_path / "tasks.db")


@pytest.fixture
def model():
    model = FakeModel()
    yield model
    model.gate.set()


def post(http, task):
    return http.post("/tasks", json={"task": task})


def wait_for(http, task_id, *statuses):
    deadline = time.time() + 5
    while time.time() < deadline:
        task = http.get(f"/tasks/{task_id}").json()
        if task["status"] in statuses:
            return task
        time.sleep(0.01)
    raise AssertionError(f"still {task['status']}")


def test_b1_b3_c1_answers_at_once_and_delivers_later(db, model):
    with TestClient(create_app(lambda: model, db)) as http:
        response = post(http, "hello")
        assert response.status_code == 202
        task_id = response.json()["id"]
        assert wait_for(http, task_id, "running")["answer"] is None

        model.gate.set()
        task = wait_for(http, task_id, "succeeded")
        assert (task["answer"], task["steps"]) == ("done: hello", 1)
        assert task["cost_usd"] == pytest.approx(0.000015)


def test_b4_c3_third_task_waits_and_each_runs_once(db, model):
    with TestClient(create_app(lambda: model, db)) as http:
        ids = [post(http, name).json()["id"] for name in ("a", "b", "c")]
        wait_for(http, ids[0], "running")
        wait_for(http, ids[1], "running")
        assert http.get(f"/tasks/{ids[2]}").json()["status"] == "queued"

        model.gate.set()
        for task_id in ids:
            wait_for(http, task_id, "succeeded")
    assert sorted(model.seen) == ["a", "b", "c"]
    assert model.seen[2] == "c"


def test_b5_result_survives_a_restart(db, model):
    model.gate.set()
    with TestClient(create_app(lambda: model, db)) as http:
        task_id = post(http, "hello").json()["id"]
        wait_for(http, task_id, "succeeded")
    with TestClient(create_app(lambda: model, db)) as http:
        assert http.get(f"/tasks/{task_id}").json()["answer"] == "done: hello"


def test_c2_unfinished_tasks_fail_after_a_restart_and_never_run_again(db, model):
    store = TaskStore(db)
    running, queued = store.add("x", 20)["id"], store.add("y", 20)["id"]
    store.mark_running(running)
    store.close()  # the service is gone

    with TestClient(create_app(lambda: model, db)) as http:
        for task_id in (running, queued):
            task = http.get(f"/tasks/{task_id}").json()
            assert (task["status"], task["error"]) == ("failed", "interrupted")
    assert model.seen == []


def test_second_service_on_the_same_file_is_refused(db, model):
    with TestClient(create_app(lambda: model, db)):
        with pytest.raises(RuntimeError, match="already using"):
            TaskStore(db)


@pytest.mark.parametrize("task", ["", "   ", "x" * 4001])
def test_f1_bad_input_is_refused_and_costs_nothing(db, model, task):
    with TestClient(create_app(lambda: model, db)) as http:
        assert post(http, task).status_code == 422
    assert model.seen == []


def test_f2_unknown_id(db, model):
    with TestClient(create_app(lambda: model, db)) as http:
        assert http.get("/tasks/nope").status_code == 404


def test_f3_model_error_fails_one_task_only(db, model):
    model.gate.set()
    model.error = ConnectionError("no network")
    with TestClient(create_app(lambda: model, db)) as http:
        task = wait_for(http, post(http, "a").json()["id"], "failed")
        assert task["error"] == "ConnectionError: no network"
        model.error = None
        wait_for(http, post(http, "b").json()["id"], "succeeded")


def test_f4_full_queue_is_refused(db, model):
    with TestClient(create_app(lambda: model, db)) as http:
        ids = [post(http, str(n)).json()["id"] for n in range(MAX_UNFINISHED)]
        assert post(http, "one too many").status_code == 503
        model.gate.set()
        for task_id in ids:
            wait_for(http, task_id, "succeeded")
        assert post(http, "now there is room").status_code == 202
    assert "one too many" not in model.seen
