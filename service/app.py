"""The HTTP service: accept a task now, run it in the background, return it later."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from typing import Annotated

import anthropic
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, StringConstraints

from hello_agent.agent import run_agent
from service.store import TaskStore

WORKERS = 2  # tasks that run at the same time; the others wait in the queue
MAX_UNFINISHED = 20  # queued + running; more are refused, so spending stays bounded


class NewTask(BaseModel):
    task: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4000)]


class Task(BaseModel):
    id: str
    task: str
    status: str  # queued, running, succeeded or failed
    answer: str | None
    error: str | None
    steps: int | None
    input_tokens: int | None
    output_tokens: int | None
    cost_usd: float | None


def create_app(make_client=anthropic.Anthropic, db_path: str = "tasks.db") -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        # Code before "yield" runs at startup, code after it at shutdown.
        app.state.store = TaskStore(db_path)
        try:
            app.state.store.fail_unfinished()
            app.state.client = make_client()
            app.state.workers = ThreadPoolExecutor(max_workers=WORKERS)
            yield
            # Running tasks may finish (they are already paid for); queued ones are dropped.
            app.state.workers.shutdown(wait=True, cancel_futures=True)
        finally:
            app.state.store.close()

    app = FastAPI(title="Agent as a Service", lifespan=lifespan)

    def work(task_id: str, task: str) -> None:
        """Runs in a worker thread, long after the POST was answered."""
        store = app.state.store
        try:
            store.mark_running(task_id)
            result = run_agent(
                app.state.client, task, log=lambda line: print(f"{task_id[:8]} {line}")
            )
            store.save_result(task_id, result)
        except Exception as error:  # one failed task must not stop the service
            store.save_error(task_id, f"{type(error).__name__}: {error}")

    @app.post("/tasks", status_code=202)
    def create_task(new: NewTask) -> Task:
        saved = app.state.store.add(new.task, MAX_UNFINISHED)
        if saved is None:
            raise HTTPException(503, "Too many unfinished tasks. Try again later.")
        app.state.workers.submit(work, saved["id"], new.task)
        return Task(**saved)

    @app.get("/tasks/{task_id}")
    def read_task(task_id: str) -> Task:
        saved = app.state.store.get(task_id)
        if saved is None:
            raise HTTPException(404, "No task with this id.")
        return Task(**saved)

    return app
