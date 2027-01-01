# Agent service (`agent-service`): behavior

Status: approved by the owner on 2027-01-01 and built. The three answers can be revisited, see "Decisions".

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
| `running` | in progress | the service crashes and starts again | `failed` |
| `running` | in progress | the service is stopped with Ctrl+C | the task may finish first, because it is already being paid for |
| `succeeded` | answer and cost | final | |
| `failed` | reason, and the cost if known | final; the caller may send the task again | |

## Combinations

| # | Together with | Result | Trap |
|---|---|---|---|
| C1 | the caller disconnects while the task runs | the task goes on; the result waits under its id | |
| C2 | the service crashes while a task runs | at the next start the task is `failed` with reason `interrupted`; it never restarts by itself | T23 |
| C3 | two workers look for work together | each task is run by one worker only | T3 |
| C4 | a second copy of the service starts on the same database | it refuses to start, so it cannot mark the first copy's tasks as `interrupted` | T5 |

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

## Decisions

The owner agreed to these on 2027-01-01 in order to move on, without being sure of their later effect.
`docs/02-service-basics.md` shows that effect and where each one lives in the code.

1. Unfinished tasks do not start again after a restart; they become `failed`.
2. Two tasks run at the same time.
3. There is no cancel in this step.

## Acceptance

- [x] B1: the `POST` answers before the agent has finished (test)
- [x] B2, B3: the same task later shows `succeeded` with answer and cost (test; still to do by hand on the real API)
- [x] B4, C3: three tasks with two workers: one waits, and each runs once (test)
- [x] B5: finish a task, restart, read it again (test)
- [x] C2: stop during a task, restart: `failed`, `interrupted`, and no new model call (test)
- [x] C4: start the service twice: the second one stops with a message (test)
- [x] F1 to F4: each returns the code above, and F1 and F4 save nothing (test)
