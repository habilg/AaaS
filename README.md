# AaaS: Agent as a Service, from hello world

A learning project that grows a tiny AI agent into an online service.

| Step | Topic | Status |
|---|---|---|
| 1 | [A small agent on your computer](docs/01-agent-basics.md) | Done |
| 2 | [Turn the agent into an API service](docs/02-service-basics.md) | Code ready |
| 3 | Make the service safe and reliable | Planned |
| 4 | Run it on a server | Planned |

## Setup

Python 3.10 or newer is required. In the repository folder, on Windows PowerShell:

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
```

On macOS or Linux, use `.venv/bin/python` in place of `.venv\Scripts\python`.

## Test without spending money

```powershell
.venv\Scripts\python -m pytest
```

## Run the agent

This calls the Claude API and uses API credit. Provide credentials in one of two ways:

- `ant auth login` ([install the CLI](https://platform.claude.com/docs/en/cli-sdks-libraries/cli/quickstart))
- or an API key, for the current PowerShell window: `$env:ANTHROPIC_API_KEY = "your-key"`

Never commit a key or paste it into a chat.

```powershell
.venv\Scripts\python -m hello_agent "What time is it in Tehran, and what is 23 * 47?"
```

## Run the service

Provide credentials as above, then start the service and leave the window open. Ctrl+C stops it.

```powershell
.venv\Scripts\python -m service
```

Open <http://127.0.0.1:8000/docs> to send tasks from the browser.
