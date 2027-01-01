# Step 2: From agent to service

## Concepts

**Service.** A program that stays on and answers requests from other programs.

**Endpoint.** One address of the service with one job. Ours are `POST /tasks` (hand in
a task) and `GET /tasks/{id}` (ask about it).

**Asynchronous job.** The agent is slow, so `POST` does not wait for the answer. It
returns an id at once, and the caller uses the id to ask later. A lost connection no
longer loses an answer that was already paid for.

**Queue and workers.** Accepted tasks wait in a queue. Two workers (threads) take the
oldest task each and run the agent from step 1, which did not have to change.

**State.** Every task is `queued`, `running`, `succeeded` or `failed`. The state is in an
SQLite file, `tasks.db`, because memory is empty after a restart.

**HTTP status codes.** `202` accepted but not finished, `404` unknown id, `422` bad input,
`503` too busy. They describe the request. Whether the agent succeeded is in `status`.

## Code map

| File | Role |
|---|---|
| `service/app.py` | The two endpoints, the workers, start and stop |
| `service/store.py` | Reading and writing tasks in SQLite |
| `service/__main__.py` | Starts the web server on this computer only |
| `tests/test_service.py` | Tests with a fake model, free to run |

The full list of behaviors is in [02-service-behavior.md](02-service-behavior.md).

## Three decisions and their effect

| Decision | Where | Effect now | When to change it |
|---|---|---|---|
| Unfinished tasks fail after a restart | `fail_unfinished()` in `store.py` | You never pay twice by surprise, but the caller must send the task again | When tasks are long or callers expect them to survive; then save each agent step and continue from there |
| Two tasks at a time | `WORKERS` in `app.py` | The third task waits. A higher number is faster for many users, but spends faster and can reach the API rate limit | When tasks often wait in the queue |
| No cancel | there is no cancel endpoint | A wrong task runs to its end, at most 6 model calls | When one task becomes long or expensive |

All three can be changed later without changing the two endpoints.

## Pitfalls

| Pitfall | Protection |
|---|---|
| The caller disconnects | The task runs in a worker, not in the request |
| The service crashes in the middle | At the next start the task is `failed` with `interrupted` |
| The queue grows without limit | At most 20 unfinished tasks, then `503` |
| One task raises an error | `work()` saves the error, and the service goes on |
| Strangers use your credit | Only this computer can connect, until step 3 adds keys |
| The same request is sent twice | Not solved yet: it runs and costs twice. Step 3 |

## Exercises

1. Send three tasks quickly and read all three. Which one is `queued`?
2. Set `WORKERS = 1` and repeat.
3. Send a task, close the PowerShell window at once, start the service again and read the task.
