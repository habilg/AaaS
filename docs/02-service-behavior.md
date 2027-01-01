# Agent service (`agent-service`): behavior

Status: draft, waiting for approval. No code for this step exists yet.

- **Job:** a program sends a task to the agent over HTTP, goes on with its own work, and collects the answer later.
- **App:** run, records; runs on one computer, tested on Windows first.
- **Kind:** known feature (asynchronous job API)
- **Risk:** High (stores results, and every run costs money)
- **Sources:** catalog `background-task`; `hello_agent/agent.py` from step 1 (run by the owner on the real API)

## Behavior

| # | When | The service does | From |
|---|---|---|---|
| B1 | `POST /tasks` with `{"task": "..."}` | saves the task, answers at once with `202`, an `id` and `queued` | catalog 1 |
| B2 | a worker is free | runs the oldest queued task; the state becomes `running` | default |
| B3 | `GET /tasks/{id}` | returns the state, and after the end the answer, steps, tokens and cost | catalog 1, 3 |
| B4 | more tasks than workers | the extra tasks stay `queued`, in order | question 2 |
| B5 | the service restarts after a task ended | the result can still be read | new |

## States

| State | What the caller sees | Leaves with | To |
|---|---|---|---|
| `queued` | accepted, not started | a worker is free | `running` |
| `queued` | accepted, not started | the service restarts | `failed` |
| `running` | in progress | the agent finishes normally | `succeeded` |
| `running` | in progress | an error, the step limit or a cut-off reply | `failed` |
| `running` | in progress | the service restarts | `failed` |
| `succeeded` | answer and cost | final | |
| `failed` | reason, and the cost if known | final; the caller may send the task again | |

## Combinations

| # | Together with | Result | Trap |
|---|---|---|---|
| C1 | the caller disconnects while the task runs | the task goes on; the result waits under its id | |
| C2 | the service stops while a task runs | at the next start the task is `failed` with reason `interrupted`; it never restarts by itself | T23 |
| C3 | two workers look for work together | each task is run by one worker only | T3 |

Seen and left out: two copies of the service on one database (one process only in this step).

## Failures

| # | What fails | The caller sees and can do | Still safe |
|---|---|---|---|
| F1 | empty task, or more than 4,000 characters | `422` with the reason; nothing is saved or spent | all other tasks |
| F2 | unknown id | `404` | |
| F3 | Claude API error (no credit, no network, wrong key) | `failed` with the kind of error; can send again | the service and other tasks |
| F4 | 20 tasks are already unfinished | `503`, try again later; nothing is saved or spent | accepted tasks |

## Out of scope

- API keys for callers, spending limits per caller: step 3. Until then the service listens only on `127.0.0.1`.
- Protection against the same request sent twice: step 3. Until then a repeated `POST` makes a second task and costs again.
- Running on a server: step 4.

## Questions

1. Should unfinished tasks start again after a restart? Recommended: no, mark them `failed`, because an automatic restart can pay twice for the same work.
2. How many tasks run at the same time? Recommended: 2, because it shows real concurrency and stays cheap.
3. Is cancel needed in this step? Recommended: no, because a task has at most 6 model calls and usually ends in seconds.

## Acceptance

- [ ] B1: the `POST` answers before the agent has finished (test)
- [ ] B2, B3: the same task later shows `succeeded` with answer and cost (test, and by hand on the real API)
- [ ] B4, C3: three tasks with two workers: one waits, and each runs once (test)
- [ ] B5: finish a task, restart, read it again (test)
- [ ] C2: stop during a task, restart: `failed`, `interrupted`, and no new model call (test)
- [ ] F1 to F4: each returns the code above, and F1 and F4 save nothing (test)
